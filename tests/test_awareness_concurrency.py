"""PostgreSQL: a cached attendee editor waits for closing, then sees immutability."""
import os
from queue import Queue
import threading
import time
import unittest
from uuid import uuid4

import test_auth_bootstrap as bootstrap
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.extensions import db
from app.models import AuditLog, Person
from app.services import audit
from app.services.errors import ValidationError
from test_awareness import ADMIN, RESULT, VALID, service
from test_equipment_concurrency import _worker_backend

URI = os.environ.get('TEST_POSTGRES_URI')


@unittest.skipUnless(URI or os.environ.get('CI'), 'TEST_POSTGRES_URI is not set')
class AwarenessConcurrency(unittest.TestCase):
    def test_close_serializes_cached_attendee_edit_and_refreshes_state(self):
        self.assertTrue(URI, 'CI must provide TEST_POSTGRES_URI')
        schema = 'awareness_race_' + uuid4().hex
        base = create_engine(URI, connect_args={'connect_timeout': 5}, pool_timeout=5)
        self.addCleanup(base.dispose)
        with base.begin() as connection:
            connection.execute(CreateSchema(schema))
        def cleanup():
            with base.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '3s'"))
                connection.execute(DropSchema(schema, cascade=True))
        self.addCleanup(cleanup)
        engine = base.execution_options(schema_translate_map={None: schema})
        with engine.begin() as connection:
            db.metadata.create_all(connection)
            connection.execute(Person.__table__.insert().values(id=1, nombre='Attendee'))
        with Session(engine) as session:
            service().create(session, ADMIN, VALID | {'evidence': 'Minutes', 'results': {'1': RESULT}})
            session.commit()
        backend, outcome = Queue(), Queue()
        ready, proceed, done = threading.Event(), threading.Event(), threading.Event()
        def worker():
            try:
                with Session(engine) as session:
                    remove = audit.install_audit_guard(session)
                    try:
                        cached = service().get(session, ADMIN, 1)
                        self.assertEqual([1], cached.attendee_ids)
                        ready.set()
                        self.assertTrue(proceed.wait(5))
                        session.execute(text("SET LOCAL statement_timeout = '10s'"))
                        session.execute(text("SET LOCAL lock_timeout = '8s'"))
                        backend.put(session.scalar(text('SELECT pg_backend_pid()')))
                        service().update(session, ADMIN, 1, {'results': {'1': RESULT | {'method': 'cuestionario'}}})
                        session.commit()
                        outcome.put('accepted')
                    except ValidationError as exc:
                        session.rollback()
                        outcome.put(exc.message)
                    finally:
                        remove()
            except BaseException as exc:
                backend.put(exc)
                outcome.put(exc)
            finally:
                done.set()
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        self.assertTrue(ready.wait(5))
        with Session(engine) as holder:
            service().close(holder, ADMIN, 1)
            holder_pid = holder.scalar(text('SELECT pg_backend_pid()'))
            proceed.set()
            try:
                waiting = _worker_backend(backend)
                blockers, deadline = [], time.monotonic() + 5
                with base.connect() as observer:
                    while time.monotonic() < deadline:
                        blockers = observer.scalar(text('SELECT pg_blocking_pids(:pid)'), {'pid': waiting})
                        if holder_pid in blockers or done.is_set():
                            break
                        done.wait(0.02)
                self.assertIn(holder_pid, blockers)
                holder.commit()
            finally:
                holder.rollback()
                thread.join(timeout=12)
        self.assertFalse(thread.is_alive())
        self.assertEqual(service().IMMUTABLE, outcome.get(timeout=1))
        with Session(engine) as session:
            found = service().get(session, ADMIN, 1)
            self.assertEqual('cerrada', found.state.name)
            self.assertEqual({'1': RESULT}, service().details(found)['results'])
            self.assertEqual([], found.objectives_snapshot)
            self.assertEqual(1, len(list(session.scalars(select(AuditLog).where(
                AuditLog.entity_type == 'awareness_sessions', AuditLog.action == 'update')))))
