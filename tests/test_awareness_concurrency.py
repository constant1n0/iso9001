"""PostgreSQL: a cached attendee editor waits for closing, then sees immutability."""
import os
from queue import Queue
import threading
import time
import unittest
from uuid import uuid4

import test_auth_bootstrap as bootstrap
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.extensions import db
from app.models import AuditLog, Person, RolResponsabilidad, awareness_roles, cambio_roles
from app.services import audit, qms_changes
from app.services import roles_responsibilities as rr
from app.services.errors import Conflict, ValidationError
from test_awareness import ADMIN, RESULT, VALID, service
from test_equipment_concurrency import _worker_backend
from test_qms_changes import CHANGE, TODAY as CHANGE_DAY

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


@unittest.skipUnless(URI or os.environ.get('CI'), 'TEST_POSTGRES_URI is not set')
class RoleCitationConcurrency(unittest.TestCase):
    """A role delete and a new citation of that role, by an awareness session or a QMS
    change, never end in a raw foreign-key error."""

    def setUp(self):
        self.assertTrue(URI, 'CI must provide TEST_POSTGRES_URI')
        schema = 'awareness_role_race_' + uuid4().hex
        base = create_engine(URI, connect_args={'connect_timeout': 5}, pool_timeout=5)
        self.addCleanup(base.dispose)
        with base.begin() as connection:
            connection.execute(CreateSchema(schema))

        def cleanup():
            with base.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '3s'"))
                connection.execute(DropSchema(schema, cascade=True))
        self.addCleanup(cleanup)
        self.base = base
        self.engine = base.execution_options(schema_translate_map={None: schema})
        with self.engine.begin() as connection:
            db.metadata.create_all(connection)
            connection.execute(Person.__table__.insert().values(id=1, nombre='Attendee'))
            connection.execute(RolResponsabilidad.__table__.insert().values(id_rol=1, rol='Calidad'))
        with Session(self.engine) as session:
            service().create(session, ADMIN, VALID)
            qms_changes.changes.create(session, ADMIN, CHANGE | {'responsable_id': 1},
                                       today=CHANGE_DAY)
            session.commit()

    def race(self, holder_write, worker_write):
        """``holder_write`` runs uncommitted; ``worker_write`` must block on it; then it commits.

        Returns what the worker raised (or ``None``).
        """
        backend, outcome = Queue(), Queue()
        done = threading.Event()

        def worker():
            try:
                with Session(self.engine) as session:
                    remove = audit.install_audit_guard(session)
                    try:
                        session.execute(text("SET LOCAL statement_timeout = '10s'"))
                        session.execute(text("SET LOCAL lock_timeout = '8s'"))
                        backend.put(session.scalar(text('SELECT pg_backend_pid()')))
                        worker_write(session)
                        session.commit()
                        outcome.put(None)
                    except (ValidationError, Conflict) as exc:
                        session.rollback()
                        outcome.put(exc)
                    finally:
                        remove()
            except BaseException as exc:
                backend.put(exc)
                outcome.put(exc)
            finally:
                done.set()

        thread = threading.Thread(target=worker, daemon=True)
        with Session(self.engine) as holder:
            remove = audit.install_audit_guard(holder)
            try:
                holder_write(holder)
                holder_pid = holder.scalar(text('SELECT pg_backend_pid()'))
                thread.start()
                waiting = _worker_backend(backend)
                blockers, deadline = [], time.monotonic() + 5
                with self.base.connect() as observer:
                    while time.monotonic() < deadline:
                        blockers = observer.scalar(text('SELECT pg_blocking_pids(:pid)'),
                                                   {'pid': waiting})
                        if holder_pid in blockers or done.is_set():
                            break
                        done.wait(0.02)
                self.assertIn(holder_pid, blockers)
                holder.commit()
            finally:
                remove()
                holder.rollback()
                thread.join(timeout=12)
        self.assertFalse(thread.is_alive())
        return outcome.get(timeout=1)

    def stored(self, links=awareness_roles):
        with Session(self.engine) as session:
            return tuple(session.scalar(select(func.count()).select_from(table))
                         for table in (RolResponsabilidad.__table__, links))

    @staticmethod
    def cite_in_change(session):
        qms_changes.changes.update(session, ADMIN, 1, {'roles': [1]}, today=CHANGE_DAY)

    def test_a_delete_that_commits_first_leaves_the_citation_refused_clearly(self):
        failure = self.race(lambda s: rr.delete(s, ADMIN, 1),
                            lambda s: service().update(s, ADMIN, 1, {'role_ids': [1]}))
        self.assertIsInstance(failure, ValidationError, failure)
        self.assertEqual('El campo «role_ids» no corresponde a ningún rol.', failure.message)
        self.assertEqual((0, 0), self.stored())  # the role is gone, nothing was cited

    def test_a_citation_that_commits_first_leaves_the_delete_refused(self):
        failure = self.race(lambda s: service().update(s, ADMIN, 1, {'role_ids': [1]}),
                            lambda s: rr.delete(s, ADMIN, 1))
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(rr.CITED_AS_EVIDENCE, failure.message)
        self.assertEqual((1, 1), self.stored())  # the role stays with its citation

    def test_a_delete_that_commits_first_leaves_a_change_citation_refused_clearly(self):
        failure = self.race(lambda s: rr.delete(s, ADMIN, 1), self.cite_in_change)
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(qms_changes.WRITE_CONFLICT, failure.message)
        self.assertEqual((0, 0), self.stored(cambio_roles))  # the role is gone, nothing cited

    def test_a_change_citation_that_commits_first_leaves_the_delete_refused(self):
        failure = self.race(self.cite_in_change, lambda s: rr.delete(s, ADMIN, 1))
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(rr.CITED_AS_EVIDENCE, failure.message)
        self.assertEqual((1, 1), self.stored(cambio_roles))  # the role stays with its citation
