import copy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from test_api import EVENTS, auth


class CacheRepository:
    def __init__(self):
        self.reads = 0
        self.revision = 1

    def rows(self, org, *args):
        self.reads += 1
        return [{**EVENTS[0]['data'], 'revision': self.revision}]

    def aggregate(self, org, *args):
        return {'total': 1}

    def ingest(self, events):
        return {'accepted_events': len(events), 'duplicate_events': 0}

    def ping(self):
        pass


@pytest.fixture
def setup(auth, monkeypatch):
    monkeypatch.delenv('INTEGRATION_CREDENTIALS', raising=False)
    repo = CacheRepository()
    return TestClient(create_app(repo)), repo, auth


@pytest.mark.parametrize('method,path,body,status', [
    ('GET', '/v1/operations', None, 200),
    ('GET', '/v1/metrics', None, 200),
    ('POST', '/v1/events', EVENTS[:1], 200),
    ('GET', '/v1/operations?offset=-1', None, 422),
    ('POST', '/v1/events', [{}], 422),
    ('GET', '/v1/missing', None, 404),
    ('GET', '/v1', None, 404),
])
def test_v1_success_and_controlled_errors_are_not_stored(setup, method, path, body, status):
    client, _, headers = setup
    response = client.request(method, path, headers=headers, json=body)
    assert response.status_code == status
    assert response.headers.get('cache-control') == 'no-store'


@pytest.mark.parametrize('path', ['/v1/operations', '/v1/metrics', '/v1/events'])
@pytest.mark.parametrize('status', [401, 403])
def test_access_denials_are_not_stored(setup, path, status):
    client, _, headers = setup
    request_headers = {} if status == 401 else {**headers, 'X-Organization-ID': str(uuid4())}
    response = client.request('POST' if path.endswith('events') else 'GET', path,
                              headers=request_headers, json=copy.deepcopy(EVENTS[:1]))
    assert response.status_code == status
    assert response.headers.get('cache-control') == 'no-store'


def test_later_reads_reach_the_repository_and_health_policy_is_unchanged(setup):
    client, repo, headers = setup
    first = client.get('/v1/operations', headers=headers)
    repo.revision = 2
    second = client.get('/v1/operations', headers=headers)
    assert [first.json()[0]['revision'], second.json()[0]['revision']] == [1, 2]
    assert first.headers.get('cache-control') == second.headers.get('cache-control') == 'no-store'
    assert repo.reads == 2
    assert client.get('/health').headers.get('cache-control') is None
    assert client.get('/ready').headers.get('cache-control') == 'no-store'
    assert client.get('/v10/missing').headers.get('cache-control') is None
