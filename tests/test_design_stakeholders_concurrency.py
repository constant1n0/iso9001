"""PostgreSQL: a party delete and a new citation of that party by a design project (A19).

A new citation locks the party row with a key-share lock read afresh and the party delete
locks it ``FOR UPDATE`` before its checks, so in both orders the loser is refused with a
clear message and never meets a raw foreign-key error.
"""
import os
import threading
import time
import unittest
from queue import Queue
from uuid import uuid4

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from test_design import PROJECT, actor
from test_equipment_concurrency import _worker_backend

from app.extensions import db
from app.models import DesignProject, ParteInteresada, Person, RoleEnum, design_stakeholders
from app.services import audit, design, stakeholders
from app.services.errors import Conflict, ValidationError

URI = os.environ.get('TEST_POSTGRES_URI')
WHO = actor()
MCP = actor(RoleEnum.AUDITOR, channel='mcp', scopes=frozenset({'read', 'write'}))
UNKNOWN = 'El campo «stakeholder_ids» no corresponde a ninguna parte interesada.'


@unittest.skipUnless(URI or os.environ.get('CI'), 'TEST_POSTGRES_URI is not set')
class PartyCitationConcurrency(unittest.TestCase):
    """A party delete and a new citation of it never end in a raw foreign-key error."""

    def setUp(self):
        self.assertTrue(URI, 'CI must provide TEST_POSTGRES_URI')
        schema = 'design_party_race_' + uuid4().hex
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
            connection.execute(Person.__table__.insert().values(id=1, nombre='Owner'))
            connection.execute(ParteInteresada.__table__.insert().values(
                id_interesado=1, nombre='Clientes'))
        with Session(self.engine) as session:
            design.projects.create(session, WHO, PROJECT)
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

    def stored(self):
        """The parties and the citations stored."""
        with Session(self.engine) as session:
            return tuple(session.scalar(select(func.count()).select_from(table))
                         for table in (ParteInteresada.__table__, design_stakeholders))

    @staticmethod
    def cite(session):
        design.projects.update(session, WHO, 1, {'stakeholder_ids': [1]})

    @staticmethod
    def delete(session):
        stakeholders.delete(session, WHO, 1)

    def test_a_delete_that_commits_first_leaves_the_citation_refused_clearly(self):
        failure = self.race(self.delete, self.cite)
        self.assertIsInstance(failure, ValidationError, failure)
        self.assertEqual(UNKNOWN, failure.message)
        self.assertEqual((0, 0), self.stored())  # the party is gone, nothing was cited

    def test_a_delete_that_commits_first_leaves_a_new_project_citing_it_refused_clearly(self):
        failure = self.race(self.delete, lambda s: design.projects.create(
            s, WHO, PROJECT | {'title': 'Other', 'stakeholder_ids': [1]}))
        self.assertIsInstance(failure, ValidationError, failure)
        self.assertEqual(UNKNOWN, failure.message)
        self.assertEqual((0, 0), self.stored())

    def test_a_citation_that_commits_first_leaves_the_delete_refused(self):
        failure = self.race(self.cite, self.delete)
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(stakeholders.CITED_BY_DESIGN, failure.message)
        self.assertEqual((1, 1), self.stored())  # the party stays with its citation


@unittest.skipUnless(URI or os.environ.get('CI'), 'TEST_POSTGRES_URI is not set')
class PartyCitationRaces(unittest.TestCase):
    """Regression probes: project 1 cites party 1 and party 2 is uncited.

    A separate class, so that the fixtures of ``PartyCitationConcurrency`` stay as they are.
    """

    race = PartyCitationConcurrency.race
    stored = PartyCitationConcurrency.stored
    delete = staticmethod(lambda session, party_id: stakeholders.delete(session, WHO, party_id))

    def setUp(self):
        PartyCitationConcurrency.setUp(self)
        with self.engine.begin() as connection:
            connection.execute(ParteInteresada.__table__.insert().values(
                id_interesado=2, nombre='Proveedores'))
        with Session(self.engine) as session:
            design.projects.update(session, WHO, 1, {'stakeholder_ids': [1]})
            session.commit()

    def cited(self):
        with Session(self.engine) as session:
            return session.get(DesignProject, 1).stakeholder_ids

    def test_a_delete_that_commits_first_refuses_a_citation_added_next_to_an_existing_one(self):
        failure = self.race(lambda s: self.delete(s, 2), lambda s: design.projects.update(
            s, MCP, 1, {'stakeholder_ids': [1, 2]}))
        self.assertIsInstance(failure, ValidationError, failure)
        self.assertEqual(UNKNOWN, failure.message)
        self.assertEqual(([1], (1, 1)), (self.cited(), self.stored()))

    def test_an_update_that_adds_a_party_and_commits_first_refuses_its_delete(self):
        failure = self.race(
            lambda s: design.projects.update(s, WHO, 1, {'stakeholder_ids': [1, 2]}),
            lambda s: self.delete(s, 2))
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(stakeholders.CITED_BY_DESIGN, failure.message)
        self.assertEqual(([1, 2], (2, 2)), (self.cited(), self.stored()))

    def test_a_create_that_cites_a_party_and_commits_first_refuses_its_delete(self):
        failure = self.race(lambda s: design.projects.create(
            s, WHO, PROJECT | {'title': 'Other', 'stakeholder_ids': [2]}),
            lambda s: self.delete(s, 2))
        self.assertIsInstance(failure, Conflict, failure)
        self.assertEqual(stakeholders.CITED_BY_DESIGN, failure.message)
        self.assertEqual((2, 2), self.stored())

    def test_a_delete_during_an_uncommitted_removal_still_sees_the_committed_citation(self):
        # Not ``race``: removing a link row takes no lock on the party row, so the delete does
        # not block on the holder and the helper's blocking assertion cannot hold. The delete
        # sees the committed link and is refused at once.
        with Session(self.engine) as holder:
            design.projects.update(holder, WHO, 1, {'stakeholder_ids': []})
            with Session(self.engine) as worker:
                worker.execute(text("SET LOCAL lock_timeout = '5s'"))
                with self.assertRaises(Conflict) as caught:
                    self.delete(worker, 1)
                worker.rollback()
            holder.commit()
        self.assertEqual(stakeholders.CITED_BY_DESIGN, caught.exception.message)
        self.assertEqual((2, 0), self.stored())


if __name__ == '__main__':
    unittest.main()
