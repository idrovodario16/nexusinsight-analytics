"""Restore drill using disposable databases and the CI PostgreSQL container only."""
import copy
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from sqlalchemy.engine import make_url

from app.database_security import verify_database_isolation
from app.domain import Event
from app.repository import PostgresRepository
from test_api import EVENTS


@pytest.mark.skipif(os.environ.get('RUN_BACKUP_RESTORE') != '1', reason='Disposable PostgreSQL container required')
def test_backup_restores_events_revisions_and_tenant_isolation(tmp_path):
    container = os.environ['PG_CONTAINER']
    admin_url = make_url(os.environ['DATABASE_URL'])
    source_name = 'restore_source_' + uuid4().hex
    target_name = 'restore_target_' + uuid4().hex
    created = []
    repositories = []
    api = Path(__file__).resolve().parents[1]

    def url(name):
        return admin_url.set(database=name).render_as_string(hide_password=False)

    def migrate(name):
        subprocess.run([sys.executable, str(api / 'migrate.py')],
                       env={**os.environ, 'DATABASE_URL': url(name)}, check=True, timeout=60)

    def pg(command, name, **kwargs):
        # Credentials remain inside the disposable service; no URLs in process arguments.
        subprocess.run(['docker', 'exec', '-i', container, command,
                        '--username=' + admin_url.username, '--dbname=' + name, *kwargs.pop('args', [])],
                       check=True, timeout=60, **kwargs)

    with psycopg.connect(admin_url.set(drivername='postgresql').render_as_string(hide_password=False), autocommit=True) as admin:
        try:
            for name in (source_name, target_name):
                admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
                created.append(name)
            migrate(source_name)
            source = PostgresRepository(url(source_name))
            repositories.append(source)
            orgs = [str(uuid4()), str(uuid4())]
            payload = copy.deepcopy(EVENTS[0])
            payload['data']['id'] = str(uuid4())
            event_ids = [str(uuid4()) for _ in range(3)]
            latest = []
            for org, amount in zip(orgs, (100, 900)):
                payload['organization_id'] = payload['data']['organization_id'] = org
                payload['data']['amount_cents'] = amount
                for event_id, revision in zip(event_ids, (1, 3, 2)):
                    payload['event_id'] = event_id
                    payload['data']['revision'] = revision
                    event = Event.model_validate(copy.deepcopy(payload))
                    assert source.ingest([event])['accepted_events'] == 1
                    if revision == 3:
                        latest.append(event)

            # Compare all persisted rows, including inbox payloads and migration ledger.
            def snapshot(name):
                with psycopg.connect(url(name).replace('postgresql+psycopg://', 'postgresql://')) as conn:
                    return {table: conn.execute(sql.SQL('SELECT * FROM {} ORDER BY 1,2').format(
                        sql.Identifier(table))).fetchall()
                        for table in ('inbox', 'operation_facts', 'schema_migrations')}

            expected = snapshot(source_name)
            archive = tmp_path / 'insight.dump'
            started = monotonic()
            with archive.open('wb') as output:
                pg('pg_dump', source_name, args=['--format=custom'], stdout=output)
            assert archive.stat().st_size > 0
            with archive.open('rb') as backup:
                pg('pg_restore', target_name, args=['--exit-on-error', '--no-owner', '--no-acl'], stdin=backup)
            assert snapshot(target_name) == expected
            migrate(target_name)  # Restored ledger must prevent replaying non-idempotent DDL.
            assert snapshot(target_name) == expected
            with psycopg.connect(url(target_name).replace('postgresql+psycopg://', 'postgresql://')) as conn:
                conn.execute((api / 'runtime-role.sql').read_text())
            restricted_url = make_url(url(target_name)).update_query_dict({'options': '-c role=nexus_insight_runtime'})
            restored = PostgresRepository(restricted_url)
            repositories.append(restored)
            verify_database_isolation(restored.engine)
            for org, amount, event in zip(orgs, (100, 900), latest):
                rows = restored.rows(org)
                assert len(rows) == 1 and rows[0].revision == 3 and rows[0].amount_cents == amount
                assert str(rows[0].organization_id) == org
                assert restored.ingest([event]) == {'accepted_events': 0, 'duplicate_events': 1}
            assert restored.rows(str(uuid4())) == []
            from sqlalchemy import text
            with restored.engine.connect() as conn:
                assert conn.execute(text('SELECT * FROM operation_facts')).all() == []
                assert conn.execute(text('SELECT * FROM inbox')).all() == []
            print(f'Restore drill: 6 inbox events, 2 facts; elapsed={monotonic() - started:.3f}s')
        finally:
            for repo in repositories:
                repo.engine.dispose()
            # Only names successfully created by this invocation can be dropped.
            for name in reversed(created):
                admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))
