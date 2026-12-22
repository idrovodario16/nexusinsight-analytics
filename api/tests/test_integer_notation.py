import copy
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.domain import Event
from app.main import create_app
from test_api import EVENTS, SpyRepository, auth
from test_event_storage_limits import store


@pytest.mark.parametrize('field,notation,expected', [
    ('amount_cents', '0.0', 0),
    ('amount_cents', '1000.0', 1000),
    ('amount_cents', '1e3', 1000),
    ('revision', '1.0', 1),
    ('revision', '2e0', 2),
])
def test_integral_json_notation_is_accepted_and_normalized(auth, field, notation, expected):
    payload = copy.deepcopy(EVENTS[0])
    payload['data'][field] = '__JSON_NUMBER__'
    wire = json.dumps([payload]).replace('"__JSON_NUMBER__"', notation)
    repo = SpyRepository()
    response = TestClient(create_app(repo)).post('/v1/events', headers={**auth, 'Content-Type': 'application/json'}, content=wire)
    assert response.status_code == 200
    assert response.json()['accepted_events'] == 1
    assert repo.calls == 1
    value = getattr(Event.model_validate(json.loads(wire)[0]).data, field)
    assert type(value) is int and value == expected


@pytest.mark.parametrize('field', ['amount_cents', 'revision'])
@pytest.mark.parametrize('value', [True, False, '1', '1.0', None, 1.5, -1.0])
def test_invalid_numbers_reject_the_entire_batch_before_ingestion(auth, field, value):
    invalid = copy.deepcopy(EVENTS[0])
    invalid['data'][field] = value
    repo = SpyRepository()
    response = TestClient(create_app(repo)).post('/v1/events', headers=auth, json=[EVENTS[0], invalid])
    assert response.status_code == 422
    assert response.headers['cache-control'] == 'no-store'
    assert repo.calls == 0
    assert any(error['loc'] == ['body', 1, 'data', field] for error in response.json()['detail'])


@pytest.mark.parametrize('field,value', [('amount_cents', 1000000001.0), ('revision', 0.0)])
def test_integral_notation_does_not_relax_existing_bounds(auth, field, value):
    payload = copy.deepcopy(EVENTS[0])
    payload['data'][field] = value
    repo = SpyRepository()
    assert TestClient(create_app(repo)).post('/v1/events', headers=auth, json=[payload]).status_code == 422
    assert repo.calls == 0


def test_integer_contract_remains_unchanged_in_openapi(auth):
    documented = json.loads(Path(__file__).resolve().parents[2].joinpath('docs/openapi.json').read_text())
    actual = create_app(SpyRepository()).openapi()
    for spec in (actual, documented):
        fields = spec['components']['schemas']['Operation']['properties']
        assert fields['amount_cents']['type'] == fields['revision']['type'] == 'integer'
        assert fields['amount_cents']['minimum'] == 0
        assert fields['amount_cents']['maximum'] == 1000000000
        assert fields['revision']['minimum'] == 1


def test_postgres_equivalent_notation_retry_revision_and_atomic_validation(store):
    client, repo, headers, original, snapshot = store
    before = snapshot()
    equivalent = copy.deepcopy(original)
    equivalent['data'].update(amount_cents=100.0, revision=1.0)
    response = client.post('/v1/events', headers=headers, json=[equivalent])
    assert response.status_code == 200
    assert response.json()['duplicate_events'] == 1
    assert snapshot() == before

    newer = copy.deepcopy(original)
    newer['event_id'] = str(uuid4())
    newer['data'].update(amount_cents=1000.0, revision=2.0)
    assert client.post('/v1/events', headers=headers, json=[newer]).json()['accepted_events'] == 1
    rows = repo.rows(headers['X-Organization-ID'])
    assert len(rows) == 1 and rows[0].revision == 2 and rows[0].amount_cents == 1000
    assert type(rows[0].revision) is type(rows[0].amount_cents) is int
    after = snapshot()
    other = lambda data: [row for row in data['operation_facts'] if str(row['organization_id']) != headers['X-Organization-ID']]
    assert other(after) == other(before)

    candidate = copy.deepcopy(newer)
    candidate['event_id'], candidate['data']['id'] = str(uuid4()), str(uuid4())
    invalid = copy.deepcopy(candidate)
    invalid['data']['revision'] = True
    assert client.post('/v1/events', headers=headers, json=[candidate, invalid]).status_code == 422
    assert snapshot() == after

    older = copy.deepcopy(original)
    older['event_id'] = str(uuid4())
    older['data'].update(amount_cents=50.0, revision=1.0)
    assert client.post('/v1/events', headers=headers, json=[older]).json()['accepted_events'] == 1
    assert snapshot()['operation_facts'] == after['operation_facts']
