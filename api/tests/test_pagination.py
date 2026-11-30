import json
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from test_api import auth

MAX_OFFSET=2**63-1


class PageRepository:
    def __init__(self):
        self.calls=[]

    def rows(self, org, sector, status, offset, limit):
        self.calls.append((org, sector, status, offset, limit))
        return []


@pytest.mark.parametrize('offset', [str(MAX_OFFSET+1), str(10**100)])
def test_offsets_beyond_postgres_range_are_rejected_before_querying(auth, offset):
    repo=PageRepository()
    response=TestClient(create_app(repo)).get('/v1/operations',headers=auth,params={'offset':offset})
    assert response.status_code==422
    assert repo.calls==[]
    assert any(error['loc']==['query','offset'] for error in response.json()['detail'])


@pytest.mark.parametrize('offset', [0, 1, MAX_OFFSET])
def test_supported_offsets_keep_exact_integer_values(auth, offset):
    repo=PageRepository()
    response=TestClient(create_app(repo)).get('/v1/operations',headers=auth,params={'offset':str(offset)})
    assert response.status_code==200 and response.json()==[]
    assert repo.calls[0][-2:]==(offset,100)


@pytest.mark.parametrize('params', [{'offset':'-1'},{'offset':'1.5'},{'limit':'0'},{'limit':'1001'}])
def test_existing_pagination_constraints_still_prevent_repository_calls(auth, params):
    repo=PageRepository()
    response=TestClient(create_app(repo)).get('/v1/operations',headers=auth,params=params)
    assert response.status_code==422
    assert repo.calls==[]


def test_openapi_offset_bound_matches_the_documented_contract(auth):
    actual=create_app(PageRepository()).openapi()
    documented=json.loads(Path(__file__).resolve().parents[2].joinpath('docs/openapi.json').read_text())
    for spec in (actual,documented):
        parameter=next(p for p in spec['paths']['/v1/operations']['get']['parameters'] if p['name']=='offset')
        assert parameter['schema']['minimum']==0
        assert parameter['schema']['maximum']==MAX_OFFSET


@pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='PostgreSQL required')
def test_postgres_pagination_at_its_upper_bound(auth):
    from sqlalchemy.engine import make_url
    from app.database_security import verify_database_isolation
    from app.repository import PostgresRepository
    url=make_url(os.environ['DATABASE_URL']).update_query_dict({'options':'-c role=nexus_insight_runtime'})
    repo=PostgresRepository(url)
    try:
        verify_database_isolation(repo.engine)
        client=TestClient(create_app(repo))
        response=client.get('/v1/operations',headers=auth,params={'offset':str(MAX_OFFSET)})
        assert response.status_code==200 and response.json()==[]
        assert client.get('/v1/operations',headers=auth,params={'offset':str(MAX_OFFSET+1)}).status_code==422
    finally:
        repo.engine.dispose()
