import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.database_security import verify_database_isolation
from app.main import create_app
from app.repository import EventIdentityConflict, PostgresRepository
from test_access import credential, SECOND
from test_api import EVENTS, KEY, auth


def test_conflict_is_a_sanitized_uncached_http_409_after_authorization(auth, monkeypatch):
    class ConflictingRepository:
        calls = 0

        def ingest(self, events):
            self.calls += 1
            raise EventIdentityConflict('fictional-private-payload')

    monkeypatch.delenv('INTEGRATION_CREDENTIALS', raising=False)
    repo = ConflictingRepository()
    client = TestClient(create_app(repo))
    assert client.post('/v1/events', json=EVENTS[:1]).status_code == 401
    assert client.post('/v1/events', headers={**auth, 'X-Organization-ID': str(uuid4())}, json=EVENTS[:1]).status_code == 403
    assert repo.calls == 0
    response = client.post('/v1/events', headers=auth, json=EVENTS[:1])
    assert response.status_code == 409
    assert response.json() == {'detail': 'Event identifier already used with different content'}
    assert response.headers['cache-control'] == 'no-store'
    assert repo.calls == 1
    assert '409' in client.get('/openapi.json').json()['paths']['/v1/events']['post']['responses']


@pytest.fixture
def store(monkeypatch):
    if os.environ.get('RUN_INTEGRATION') != '1':
        pytest.skip('PostgreSQL required')
    admin = create_engine(os.environ['DATABASE_URL'])
    url = make_url(os.environ['DATABASE_URL']).update_query_dict({'options': '-c role=nexus_insight_runtime'})
    repo = PostgresRepository(url)
    orgs = [str(uuid4()), str(uuid4())]
    monkeypatch.setenv('INTEGRATION_CREDENTIALS', json.dumps([
        credential(KEY, orgs[0], ['read', 'write']), credential(SECOND, orgs[1], ['read', 'write'])]))
    headers = [{'Authorization': 'Bearer ' + key, 'X-Organization-ID': org} for key, org in zip((KEY, SECOND), orgs)]
    payload = copy.deepcopy(EVENTS[0])
    payload['event_id'] = str(uuid4())
    payload['data']['id'] = str(uuid4())
    payload['organization_id'] = payload['data']['organization_id'] = orgs[0]
    payload['occurred_at'] = payload['data']['created_at'] = payload['data']['updated_at'] = '2026-12-01T12:00:00Z'
    payload['data'].update(revision=1, amount_cents=100, status='pending')

    def snapshot():
        with admin.connect() as conn:
            return {table: [dict(row) for row in conn.execute(text(
                'SELECT * FROM ' + table + ' WHERE organization_id IN (:a,:b) ORDER BY 1,2'),
                {'a': orgs[0], 'b': orgs[1]}).mappings()] for table in ('inbox', 'operation_facts')}

    try:
        verify_database_isolation(repo.engine)
        with TestClient(create_app(repo)) as client:
            yield client, repo, headers, payload, snapshot
    finally:
        with admin.begin() as conn:
            for org in orgs:
                conn.execute(text('DELETE FROM inbox WHERE organization_id=:org'), {'org': org})
                conn.execute(text('DELETE FROM operation_facts WHERE organization_id=:org'), {'org': org})
        repo.engine.dispose()
        admin.dispose()


@pytest.mark.parametrize('field,value', [
    ('title', 'Contenido diferente'), ('amount_cents', 250), ('revision', 2),
    ('status', 'completed'), ('id', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('occurred_at', '2026-12-09T15:00:00Z'),
])
def test_conflicting_replay_rolls_back_new_facts_and_revision_changes(store, field, value):
    client, _, headers, original, snapshot = store
    assert client.post('/v1/events', headers=headers[0], json=[original]).status_code == 200
    other = copy.deepcopy(original)
    other['organization_id'] = other['data']['organization_id'] = headers[1]['X-Organization-ID']
    other['data']['amount_cents'] = 900
    assert client.post('/v1/events', headers=headers[1], json=[other]).status_code == 200
    before = snapshot()
    new = copy.deepcopy(original)
    new['event_id'], new['data']['id'] = str(uuid4()), str(uuid4())
    advanced = copy.deepcopy(original)
    advanced['event_id'] = str(uuid4())
    advanced['data']['revision'] = 3
    conflict = copy.deepcopy(original)
    (conflict if field == 'occurred_at' else conflict['data'])[field] = value
    response = client.post('/v1/events', headers=headers[0], json=[new, advanced, conflict])
    assert response.status_code == 409
    assert snapshot() == before


def test_conflicts_inside_a_new_batch_leave_no_rows_and_release_the_transaction(store):
    client, _, headers, first, snapshot = store
    conflict = copy.deepcopy(first)
    conflict['data']['title'] = 'Otro contenido'
    before = snapshot()
    assert client.post('/v1/events', headers=headers[0], json=[first, conflict]).status_code == 409
    assert snapshot() == before
    response = client.post('/v1/events', headers=headers[0], json=[first, first])
    assert response.json() == {'accepted_events': 1, 'duplicate_events': 1}


def test_equivalent_replays_and_new_revision_ids_remain_compatible(store):
    client, repo, headers, original, snapshot = store
    assert client.post('/v1/events', headers=headers[0], json=[original]).status_code == 200
    before = snapshot()
    equivalent = copy.deepcopy(original)
    equivalent['event_id'] = equivalent['event_id'].upper()
    equivalent['organization_id'] = equivalent['organization_id'].upper()
    equivalent['data']['id'] = equivalent['data']['id'].upper()
    equivalent['data']['organization_id'] = equivalent['data']['organization_id'].upper()
    equivalent['data']['title'] = '  ' + equivalent['data']['title'] + '  '
    equivalent['schema_version'] = 1.0
    equivalent['occurred_at'] = equivalent['data']['created_at'] = equivalent['data']['updated_at'] = '2026-12-01T07:00:00-05:00'
    response = client.post('/v1/events', headers=headers[0], json=[dict(reversed(list(equivalent.items())))])
    assert response.json() == {'accepted_events': 0, 'duplicate_events': 1}
    assert snapshot() == before
    for revision, amount in [(3, 300), (2, 200)]:
        event = copy.deepcopy(original)
        event['event_id'] = str(uuid4())
        event['data'].update(revision=revision, amount_cents=amount)
        assert client.post('/v1/events', headers=headers[0], json=[event]).json()['accepted_events'] == 1
    assert client.post('/v1/events', headers=headers[0], json=[original]).json()['duplicate_events'] == 1
    rows = repo.rows(headers[0]['X-Organization-ID'])
    assert len(rows) == 1 and rows[0].revision == 3 and rows[0].amount_cents == 300


def test_concurrent_different_payloads_have_one_winner(store):
    client, repo, headers, original, snapshot = store
    def post(amount):
        event = copy.deepcopy(original)
        event['data']['amount_cents'] = amount
        return amount, client.post('/v1/events', headers=headers[0], json=[event])
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(post, (100, 200)))
    assert sorted(response.status_code for _, response in results) == [200, 409]
    winner = next(amount for amount, response in results if response.status_code == 200)
    rows = repo.rows(headers[0]['X-Organization-ID'])
    assert len(rows) == 1 and rows[0].amount_cents == winner
    assert len(snapshot()['inbox']) == 1
