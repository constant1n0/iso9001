"""Additive awareness migration and RESTRICT citations on SQLite and PostgreSQL."""
import importlib.util
from pathlib import Path
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

import test_awareness as fixtures
from test_awareness import ADMIN, RESULT
from test_nonconformity_service import ServiceBase
from app.extensions import db
from app.models import AwarenessAttendee, AwarenessSession, awareness_revisions, EstadoRevision
from app.services import document_revisions
from app.services.errors import Conflict


class AwarenessSchema(ServiceBase):
    create = fixtures.AwarenessService.create
    reject = fixtures.AwarenessService.reject

    def setUp(self):
        super().setUp()
        fixtures.seed_people()

    def test_additive_migration_restricts_and_preserves_existing_rows(self):
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/a8c0e2f4b6d9_add_awareness.py'
        spec = importlib.util.spec_from_file_location('awareness_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('f7b9c1d3e5a8', migration.down_revision)
        tables = [awareness_revisions, AwarenessAttendee.__table__, AwarenessSession.__table__]
        db.metadata.drop_all(db.engine, tables=tables)
        with db.engine.begin() as connection:
            legacy = sorted(inspect(connection).get_table_names())
            def existing():
                return [(name, connection.exec_driver_sql(f'SELECT * FROM "{name}"').all()) for name in legacy]
            before = existing()
            with patch.object(migration, 'op', Operations(MigrationContext.configure(connection))):
                migration.upgrade()
                self.assertEqual(before, existing())
                for table in tables:
                    for fk in inspect(connection).get_foreign_keys(table.name):
                        self.assertTrue(fk['name'])
                        self.assertEqual('SET NULL' if fk['referred_table'] == 'users' else 'RESTRICT',
                                         fk['options']['ondelete'])
                migration.downgrade()
                self.assertEqual(set(legacy), set(inspect(connection).get_table_names()))
                self.assertEqual(before, existing())
                migration.upgrade()

    def test_revision_discard_guard_and_existing_uncited_draft_behavior(self):
        from app.models import Document, DocumentCategory, DocumentRevision
        document = db.session.execute(Document.__table__.insert().values(
            code='P-1', title='Policy', category=DocumentCategory.POLITICA_CALIDAD)).inserted_primary_key[0]
        db.session.execute(DocumentRevision.__table__.insert().values(
            document_id=document, numero=1, content='Effective', estado=EstadoRevision.vigente))
        draft = db.session.execute(DocumentRevision.__table__.insert().values(
            document_id=document, numero=2, content='Draft')).inserted_primary_key[0]
        db.session.commit()
        row = self.create(revision_ids=[draft])
        before = len(self.audit_rows())
        with self.assertRaises(Conflict) as caught:
            document_revisions.discard_draft(db.session, ADMIN, draft)
        self.assertEqual('No se puede descartar una revisión citada en una sesión de sensibilización.',
                         caught.exception.message)
        self.assertEqual(before, len(self.audit_rows()))
        from app.services import awareness
        awareness.update(db.session, ADMIN, row.id, {'revision_ids': []})
        db.session.commit()
        self.assertIsNone(document_revisions.discard_draft(db.session, ADMIN, draft))
        db.session.commit()
        self.assertIsNone(db.session.get(DocumentRevision, draft))

    def test_database_restricts_people_and_revisions_and_checks_fixed_domains(self):
        from app.models import Document, DocumentCategory, DocumentRevision
        db.session.execute(text('PRAGMA foreign_keys=ON'))
        document = db.session.execute(Document.__table__.insert().values(
            code='P-1', title='Policy', category=DocumentCategory.POLITICA_CALIDAD)).inserted_primary_key[0]
        revision = db.session.execute(DocumentRevision.__table__.insert().values(
            document_id=document, numero=1, content='Text')).inserted_primary_key[0]
        db.session.commit()
        self.create(attendee_ids=[2], revision_ids=[revision], results={'2': RESULT})
        statements = [text('DELETE FROM personas WHERE id=1'), text('DELETE FROM personas WHERE id=2'),
            text('DELETE FROM document_revisions WHERE id=:id').bindparams(id=revision),
            text("UPDATE awareness_attendees SET result='other'"),
            text("UPDATE awareness_attendees SET method='other'"),
            text("UPDATE awareness_attendees SET result='requiere_refuerzo', reinforcement_action=''"),
            text("UPDATE awareness_sessions SET state='cerrada'"),
            text('UPDATE awareness_sessions SET topic_a=false')]
        for statement in statements:
            with self.subTest(statement=str(statement)):
                with self.assertRaises(IntegrityError):
                    with db.session.begin_nested():
                        db.session.execute(statement)

    def test_close_defensively_refuses_an_empty_attendance_set(self):
        # A legacy/imported malformed draft is not allowed to become closed.
        from app.services import awareness
        row = self.create(evidence='Minutes')
        db.session.execute(AwarenessAttendee.__table__.delete().where(
            AwarenessAttendee.session_id == row.id))
        db.session.commit()
        self.reject(lambda: awareness.close(db.session, ADMIN, row.id), awareness.ATTENDEES_REQUIRED)
