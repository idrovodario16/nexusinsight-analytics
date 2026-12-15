import os
from typing import List, Literal, Optional
from uuid import UUID
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, SQLAlchemyError
from app.access import IntegrationAccess, AccessDenied
from app.domain import Event
from app.repository import EventIdentityConflict, PostgresRepository

Sector = Literal['logistics', 'retail', 'services']
Status = Literal['pending', 'in_progress', 'completed', 'cancelled']
MAX_OFFSET = 2**63 - 1

def create_app(repository=None):
    access = IntegrationAccess(os.environ)
    repo = repository or PostgresRepository(os.environ['DATABASE_URL'])
    app = FastAPI(title='NexusInsight API', version='0.1.0', description=
                  'Successful responses and handled errors under /v1 use Cache-Control: no-store. '
                  'Event ingestion returns 422 for numeric storage overflow.')
    app.add_middleware(CORSMiddleware, allow_origins=[os.environ.get('WEB_ORIGIN', 'http://localhost:5174')],
                       allow_methods=['GET', 'POST'], allow_headers=['Authorization', 'X-Organization-ID', 'Content-Type'])

    @app.middleware('http')
    async def prevent_integration_cache(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == '/v1' or request.url.path.startswith('/v1/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.exception_handler(DataError)
    async def event_storage_overflow(request: Request, error: DataError):
        if (request.method == 'POST' and request.url.path == '/v1/events'
                and getattr(error.orig, 'sqlstate', None) == '22003'):
            return JSONResponse({'detail': 'Event exceeds supported storage range'}, status_code=422)
        raise error

    def require(permission):
        def authorize(authorization: str = Header(default=''), x_organization_id: str = Header(default='')):
            try:
                return access.authorize(authorization, x_organization_id, permission)
            except AccessDenied as exc:
                raise HTTPException(exc.status, 'Invalid credential' if exc.status == 401 else 'Access denied') from None
        return authorize

    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': 'nexusinsight', 'version': '0.1.0'}

    @app.get('/ready', responses={503: {'description': 'Database unavailable'}})
    def readiness():
        try:
            repo.ping()
        except SQLAlchemyError:
            raise HTTPException(503, 'Database unavailable', headers={'Cache-Control': 'no-store'}) from None
        return JSONResponse(
            {'status': 'ready', 'service': 'nexusinsight', 'version': '0.1.0'},
            headers={'Cache-Control': 'no-store'})

    @app.post('/v1/events', responses={409: {'description': 'Event identifier reused with different content; batch rolled back'}})
    def ingest(events: List[Event], org: UUID = Depends(require('write'))):
        if len(events) > 1000:
            raise HTTPException(422, 'Batch limit: 1000 events')
        if any(e.organization_id != org for e in events):
            raise HTTPException(403, 'Cross-organization event rejected')
        try:
            return repo.ingest(events)
        except EventIdentityConflict:
            raise HTTPException(409, 'Event identifier already used with different content') from None

    @app.get('/v1/operations')
    def operations(sector: Optional[Sector] = None, status: Optional[Status] = None,
                   offset: int = Query(0, ge=0, le=MAX_OFFSET), limit: int = Query(100, ge=1, le=1000), org: UUID = Depends(require('read'))):
        return repo.rows(org, sector, status, offset, limit)

    @app.get('/v1/metrics')
    def aggregate(sector: Optional[Sector] = None, status: Optional[Status] = None, org: UUID = Depends(require('read'))):
        return repo.aggregate(org, sector, status)

    return app
