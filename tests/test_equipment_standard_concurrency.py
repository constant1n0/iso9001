"""Real PostgreSQL contention between standard citations and retirement (T2).

Private schemas, real service writes and independent threads/sessions follow the
existing equipment concurrency tests. Backend blocking relationships prove waits;
barriers coordinate readiness, and timeouts bound failures rather than prove locks.
"""
from __future__ import annotations

import os
import threading
import time
import unittest
from queue import Queue
from uuid import uuid4

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.extensions import db
from app.models import AuditLog
from app.services import audit, equipment
from app.services.errors import ValidationError
from test_equipment_concurrency import ADMIN, DAY, PASS, _worker_backend

URI = os.environ.get('TEST_POSTGRES_URI')
RETIRED = 'El equipo patrón está retirado.'


@unittest.skipUnless(URI or os.environ.get('CI'), 'TEST_POSTGRES_URI is not set')
class EquipmentStandardContentionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(URI, 'CI must provide TEST_POSTGRES_URI')
        self.schema = 'equipment_standard_race_' + uuid4().hex
        self.base_engine = create_engine(URI, connect_args={'connect_timeout': 5}, pool_timeout=5)
        self.addCleanup(self.base_engine.dispose)
        with self.base_engine.begin() as connection:
            connection.execute(CreateSchema(self.schema))
        self.addCleanup(self._drop_schema)
        self.engine = self.base_engine.execution_options(schema_translate_map={None: self.schema})
        with self.engine.begin() as connection:
            db.metadata.create_all(connection)
        with Session(self.engine) as session:
            remove = audit.install_audit_guard(session)
            try:
                self.ids = []
                for code in ('EQ-1', 'EQ-2'):
                    item = equipment.equipment.create(session, ADMIN, dict(codigo=code, nombre=code))
                    self.ids.append(item.id)
                    equipment.checks.create(session, ADMIN,
                        PASS | dict(equipo_id=item.id, fecha=DAY), today=DAY)
                session.commit()
            finally:
                remove()
        self.assertEqual([1, 2], self.ids)

    def _drop_schema(self) -> None:
        with self.base_engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '3s'"))
            connection.execute(DropSchema(self.schema, cascade=True))

    def _cite(self, session, checked_id=1, standard_id=2):
        row = equipment.checks.create(session, ADMIN,
            PASS | dict(equipo_id=checked_id, patron_id=standard_id, fecha=DAY), today=DAY)
        return 'created', row.id

    def _retire(self, session):
        row = equipment.equipment.update(session, ADMIN, 2, {'retirado': True})
        return 'retired', row.id

    def _worker(self, operation, *, barrier=None):
        backend, outcome = Queue(), Queue()
        finished = threading.Event()

        def run():
            try:
                with Session(self.engine) as session:
                    remove = audit.install_audit_guard(session)
                    try:
                        connection = session.connection()
                        connection.execute(text("SET LOCAL statement_timeout = '10s'"))
                        connection.execute(text("SET LOCAL lock_timeout = '8s'"))
                        # Keep stale identities alive: validation must refresh after waiting.
                        cached = equipment.equipment.list_(session, ADMIN)
                        self.assertEqual([False, False], [row.retirado for row in cached])
                        backend.put(connection.scalar(text('SELECT pg_backend_pid()')))
                        if barrier is not None:
                            barrier.wait(timeout=5)
                        result = operation(session)
                        session.commit()
                    except ValidationError as exc:
                        session.rollback()
                        result = ('rejected', exc.message)
                    finally:
                        remove()
            except BaseException as exc:
                backend.put(exc)  # Also wakes the parent on startup failures.
                result = exc
            finally:
                outcome.put(result)  # Report only after session/guard cleanup.
                finished.set()

        return threading.Thread(target=run, daemon=True), backend, outcome, finished

    def _assert_waiting(self, observer, holder_pid, waiting_pid, finished, outcome):
        deadline = time.monotonic() + 5
        blockers = []
        while time.monotonic() < deadline:
            # A queued tuple-lock waiter can name the earlier waiter rather than
            # the transaction holding the row. Follow that real blocking chain.
            blockers = list(observer.scalars(text('''
                WITH RECURSIVE blockers(pid) AS (
                    SELECT unnest(pg_blocking_pids(:pid))
                    UNION
                    SELECT unnest(pg_blocking_pids(pid)) FROM blockers
                )
                SELECT pid FROM blockers
            '''), {'pid': waiting_pid}))
            if holder_pid in blockers or finished.is_set():
                break
            finished.wait(0.02)
        if finished.is_set():
            result = outcome.get(timeout=1)
            if isinstance(result, BaseException):
                raise result
            self.fail(f'Worker completed without the required wait: {result!r}')
        self.assertIn(holder_pid, blockers, 'Worker never waited for the holding transaction')
        self.assertFalse(finished.is_set())

    def _result(self, worker, outcome):
        self.assertFalse(worker.is_alive(), 'Worker did not finish')
        result = outcome.get(timeout=1)
        if isinstance(result, BaseException):
            raise result
        return result

    def _retirement_race(self, *, citation_first):
        operation = self._retire if citation_first else self._cite
        worker, backend, outcome, finished = self._worker(operation)
        with Session(self.engine) as first:
            remove = audit.install_audit_guard(first)
            try:
                initial = self._cite(first) if citation_first else self._retire(first)
                holder_pid = first.scalar(text('SELECT pg_backend_pid()'))
                worker.start()
                waiting_pid = _worker_backend(backend)
                with self.base_engine.connect() as observer:
                    self._assert_waiting(observer, holder_pid, waiting_pid, finished, outcome)
                # Uncommitted retirement/citation and audit rows remain invisible.
                with Session(self.engine) as reader:
                    self.assertFalse(equipment.equipment.get(reader, ADMIN, 2).retirado)
                    history, total = equipment.checks.list_page(reader, ADMIN)
                    self.assertEqual(2, total)
                    self.assertTrue(all(row.patron_id is None for row in history))
                    self.assertEqual(4, len(list(reader.scalars(select(AuditLog)))))
                first.commit()
            finally:
                first.rollback()  # Release locks even if the wait assertion fails.
                if worker.ident is not None:
                    worker.join(timeout=12)
                remove()
        result = self._result(worker, outcome)
        self.assertEqual(('retired', 2) if citation_first else ('rejected', RETIRED), result)
        with Session(self.engine) as reader:
            self.assertTrue(equipment.equipment.get(reader, ADMIN, 2).retirado)
            history, total = equipment.checks.list_page(reader, ADMIN)
            self.assertEqual(3 if citation_first else 2, total)
            citations = equipment.checks.list_(reader, ADMIN, patron_id=2)
            self.assertEqual(1 if citation_first else 0, len(citations))
            if citation_first:
                stored = equipment.checks.get(reader, ADMIN, initial[1])
                self.assertEqual((1, 2), (stored.equipo_id, stored.patron_id))
                self.assertEqual([stored.id], [row.id for row in citations])
            else:
                self.assertTrue(all(row.patron_id is None for row in history))
            rows = list(reader.scalars(select(AuditLog).order_by(AuditLog.id)))
            self.assertEqual(6 if citation_first else 5, len(rows))
            self.assertEqual({'create', 'update'}, {row.action for row in rows})
            self.assertEqual({'cli'}, {row.channel for row in rows})

    def test_retirement_wins_citation_waits_then_rejects_without_a_write(self):
        self._retirement_race(citation_first=False)

    def test_citation_wins_retirement_waits_then_preserves_committed_citation(self):
        self._retirement_race(citation_first=True)

    def test_crossed_citations_complete_without_deadlock(self):
        barrier = threading.Barrier(3)
        workers = [self._worker(lambda session: self._cite(session, 1, 2), barrier=barrier),
                   self._worker(lambda session: self._cite(session, 2, 1), barrier=barrier)]
        with Session(self.engine) as gate:
            remove = audit.install_audit_guard(gate)
            try:
                # A public no-op holds row 1 without writing. Both real writes start
                # together behind it; reversed lock order would deadlock on release.
                equipment.equipment.update(gate, ADMIN, 1, {'nombre': 'EQ-1'})
                holder_pid = gate.scalar(text('SELECT pg_backend_pid()'))
                for worker, _, _, _ in workers:
                    worker.start()
                waiting_pids = [_worker_backend(backend) for _, backend, _, _ in workers]
                barrier.wait(timeout=5)
                with self.base_engine.connect() as observer:
                    for waiting_pid, (_, _, outcome, finished) in zip(waiting_pids, workers):
                        self._assert_waiting(observer, holder_pid, waiting_pid, finished, outcome)
                with Session(self.engine) as reader:
                    self.assertEqual(2, equipment.checks.list_page(reader, ADMIN)[1])
                    self.assertEqual(4, len(list(reader.scalars(select(AuditLog)))))
                gate.commit()
            finally:
                barrier.abort()
                gate.rollback()
                for worker, _, _, _ in workers:
                    if worker.ident is not None:
                        worker.join(timeout=12)
                remove()
        results = [self._result(worker, outcome) for worker, _, outcome, _ in workers]
        self.assertEqual(['created', 'created'], [result[0] for result in results])
        self.assertNotEqual(results[0][1], results[1][1])
        with Session(self.engine) as reader:
            self.assertEqual(4, equipment.checks.list_page(reader, ADMIN)[1])
            for result, (checked_id, standard_id) in zip(results, ((1, 2), (2, 1))):
                stored = equipment.checks.get(reader, ADMIN, result[1])
                self.assertEqual((checked_id, standard_id), (stored.equipo_id, stored.patron_id))
                self.assertFalse(equipment.equipment.get(reader, ADMIN, standard_id).retirado)
            rows = list(reader.scalars(select(AuditLog).order_by(AuditLog.id)))
            self.assertEqual(6, len(rows))
            self.assertEqual({'create'}, {row.action for row in rows})
            self.assertEqual({'cli'}, {row.channel for row in rows})
