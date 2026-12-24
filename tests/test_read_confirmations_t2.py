"""T2 public contracts: immutable document readings and live revision status."""
from datetime import date
import importlib.util
from pathlib import Path
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.extensions import db
from app.models import Document, DocumentRevision, EstadoRevision, RoleEnum
from app.services import documents, document_revisions, people
from app.services.actor import Actor
from mcp_support import McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes

FORM = dict(persona_id='1', tipo='documento', document_revision_id='1',
            fecha_confirmacion='2020-01-01', notas='Read ethics')
PAYLOAD = FORM | {'persona_id': 1, 'document_revision_id': 1}
IMMUTABLE = 'Las confirmaciones de documento no se modifican ni se eliminan; registra una nueva.'
IN_FORCE = 'Solo se puede confirmar la revisión vigente de un documento en uso.'
DUPLICATE = 'La persona ya ha confirmado esta revisión.'


class ReadingScreens(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.seed_with(people, {'nombre': 'Reader'})
        self.seed_with(people, {'nombre': 'Approver'})
        self.seed_with(documents, {'title': 'Ethics', 'code': 'ETH-1', 'category': 'OTRO',
            'owner_id': 1, 'author_id': 1, 'content': 'Be fair', 'change_summary': 'Initial'})
        self.login(RoleEnum.ADMINISTRADOR)
        self.publish(1)

    def publish(self, revision):
        with self.app.app_context():
            actor = Actor(None, 'fixture', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")
            document_revisions.submit(db.session, actor, revision)
            document_revisions.approve(db.session, actor, revision, approver_id=2, today=date(2020, 1, 1))
            document_revisions.publish(db.session, actor, revision, today=date(2020, 1, 1))
            db.session.commit()

    def state(self):
        with self.app.app_context():
            return hashes()

    def create(self):
        response = self.client.post('/confirmaciones/nueva', data=FORM)
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.endswith('/confirmaciones/1'))

    def flag(self):
        response = self.client.post('/documents/1/confirmacion/activar')
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.endswith('/documents/1'))

    def test_flag_defaults_admin_only_audited_any_category_and_noop(self):
        self.assertIs(False, getattr(self.fetch(Document, 1), 'requires_read_confirmation', None))
        before = self.state()
        for role in (RoleEnum.AUDITOR, RoleEnum.OPERATIVO):
            self.login(role)
            response = self.client.post('/documents/1/confirmacion/activar')
            self.assertEqual(302, response.status_code)
            self.assertTrue(response.location.endswith('/dashboard/'))
            self.assertEqual(before, self.state())
        self.login(RoleEnum.ADMINISTRADOR)
        self.flag()
        self.assertTrue(self.fetch(Document, 1).requires_read_confirmation)
        self.assertEqual('update', self.actions()[-1])
        before = self.state()
        self.flag()
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/documents/1/confirmacion/desactivar').status_code)
        self.assertFalse(self.fetch(Document, 1).requires_read_confirmation)

    def test_person_pending_confirmed_and_new_revision_pending_without_losing_history(self):
        self.flag()
        html = self.client.get('/personas/1').get_data(as_text=True)
        self.assertIn('ETH-1', html)
        self.assertIn('Pendiente', html)
        self.create()
        html = self.client.get('/personas/1').get_data(as_text=True)
        self.assertIn('Confirmada', html)
        with self.app.app_context():
            document_revisions.start_draft(db.session, Actor(None, 'fixture', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba"),
                1, {'author_id': 1, 'change_summary': 'New ethics'})
            db.session.commit()
        self.publish(2)
        html = self.client.get('/personas/1').get_data(as_text=True)
        self.assertIn('Pendiente', html)
        self.assertIn('/confirmaciones/1', html)
        self.assertNotIn('Confirmada', html)

    def test_required_unpublished_visible_to_document_readers_without_draft_metadata(self):
        self.flag()
        with self.app.app_context():
            db.session.execute(DocumentRevision.__table__.update().values(estado=EstadoRevision.borrador))
            db.session.commit()
        html = self.client.get('/personas/1').get_data(as_text=True)
        self.assertIn('ETH-1', html)
        self.assertIn('Sin revisión vigente', html)
        self.assertIn('Pendiente', html)
        self.login(RoleEnum.OPERATIVO)
        self.assertNotIn('ETH-1', self.client.get('/personas/1').get_data(as_text=True))

    def test_legacy_document_rows_are_immutable_and_duplicates_survive_annulment(self):
        from app.models import ConfirmacionLectura
        self.flag()
        with self.app.app_context():
            db.session.execute(ConfirmacionLectura.__table__.insert(), [dict(
                persona_id=1, tipo='documento', document_revision_id=1,
                fecha_confirmacion=date(2020, 1, 1), notas='Legacy') for _ in range(2)])
            db.session.commit()
        before = self.state()
        self.assertEqual(302, self.client.post('/confirmaciones/1/editar', data=FORM).status_code)
        self.assertEqual(302, self.client.post('/confirmaciones/2/eliminar').status_code)
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/confirmaciones/1/anular', data={'reason': 'Duplicate'}).status_code)
        self.assertIn('Confirmada', self.client.get('/personas/1').get_data(as_text=True))
        self.assertEqual(302, self.client.post('/confirmaciones/2/anular', data={'reason': 'Wrong'}).status_code)
        self.assertIn('Pendiente', self.client.get('/personas/1').get_data(as_text=True))

    def test_document_page_lists_current_revision_readers_only(self):
        self.create()
        html = self.client.get('/documents/1').get_data(as_text=True)
        self.assertIn('Lecturas de la revisión vigente', html)
        self.assertIn('Reader', html)
        self.assertIn('/confirmaciones/1', html)
        self.assertEqual(302, self.client.post('/confirmaciones/1/anular', data={'reason': 'Wrong person'}).status_code)
        html = self.client.get('/documents/1').get_data(as_text=True)
        self.assertNotIn('/confirmaciones/1', html)

    def test_document_confirmation_web_immutable_including_type_conversion(self):
        self.create()
        before = self.state()
        for suffix, data in (('editar', FORM | {'tipo': 'objetivos', 'document_revision_id': ''}),
                              ('eliminar', {})):
            response = self.client.post('/confirmaciones/1/' + suffix, data=data)
            self.assertEqual(302, response.status_code)
            self.assertEqual(before, self.state())
            self.assertIn(('danger', IMMUTABLE), self.flashes())
        self.assertEqual(302, self.client.get('/confirmaciones/1/editar').status_code)
        html = self.client.get('/confirmaciones/1').get_data(as_text=True)
        self.assertNotIn('/confirmaciones/1/editar', html)
        self.assertNotIn('/confirmaciones/1/eliminar', html)

    def test_annulment_admin_reason_immutable_visible_and_excluded_from_status(self):
        self.flag()
        self.create()
        before = self.state()
        for role in (RoleEnum.OPERATIVO, RoleEnum.AUDITOR):
            self.login(role)
            denied = self.client.post('/confirmaciones/1/anular', data={'reason': 'Wrong'})
            self.assertEqual(302, denied.status_code)
            self.assertTrue(denied.location.endswith('/dashboard/'))
            self.assertEqual(before, self.state())
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual(200, self.client.post('/confirmaciones/1/anular', data={'reason': ' '}).status_code)
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/confirmaciones/1/anular', data={'reason': 'Wrong person'}).status_code)
        before = self.state()
        self.assertEqual(200, self.client.post('/confirmaciones/1/anular', data={'reason': 'Changed'}).status_code)
        self.assertEqual(before, self.state())
        for path in ('/confirmaciones/', '/confirmaciones/1', '/personas/1'):
            self.assertIn('Anulada', self.client.get(path).get_data(as_text=True))
        html = self.client.get('/confirmaciones/1').get_data(as_text=True)
        self.assertIn('Wrong person', html)
        self.assertIn('Read ethics', html)
        self.assertIn('Pendiente', self.client.get('/personas/1').get_data(as_text=True))
        self.assertEqual(302, self.client.post('/confirmaciones/nueva', data=FORM).status_code)
        self.assertIn('Confirmada', self.client.get('/personas/1').get_data(as_text=True))

    def test_only_in_force_revision_and_active_document_accepted(self):
        for state in (EstadoRevision.borrador, EstadoRevision.en_revision,
                      EstadoRevision.aprobado, EstadoRevision.obsoleto, EstadoRevision.vigente):
            with self.app.app_context():
                db.session.execute(DocumentRevision.__table__.update().values(estado=state))
                db.session.execute(Document.__table__.update().values(
                    withdrawn_at=date(2020, 1, 1) if state is EstadoRevision.vigente else None))
                db.session.commit()
            before = self.state()
            response = self.client.post('/confirmaciones/nueva', data=FORM)
            self.assertEqual(200, response.status_code)
            self.assertIn(IN_FORCE, response.get_data(as_text=True))
            self.assertEqual(before, self.state())

    def test_duplicate_rejected_without_writes(self):
        self.create()
        before = self.state()
        response = self.client.post('/confirmaciones/nueva', data=FORM)
        self.assertEqual(200, response.status_code)
        self.assertIn(DUPLICATE, response.get_data(as_text=True))
        self.assertEqual(before, self.state())

    def test_objectives_still_editable_and_deletable_and_not_annullable(self):
        form = FORM | {'tipo': 'objetivos', 'document_revision_id': ''}
        self.assertEqual(302, self.client.post('/confirmaciones/nueva', data=form).status_code)
        self.assertEqual(302, self.client.post('/confirmaciones/1/editar', data=form | {'notas': 'Updated'}).status_code)
        self.assertIn('Updated', self.client.get('/confirmaciones/1').get_data(as_text=True))
        before = self.state()
        self.assertEqual(200, self.client.post('/confirmaciones/1/anular', data={'reason': 'Wrong'}).status_code)
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/confirmaciones/1/eliminar').status_code)
        self.assertEqual(404, self.client.get('/confirmaciones/1').status_code)

    def test_csrf_protects_new_admin_actions(self):
        self.create()
        self.app.config['WTF_CSRF_ENABLED'] = True
        before = self.state()
        for path in ('/documents/1/confirmacion/activar', '/confirmaciones/1/anular'):
            self.assertEqual(400, self.client.post(path, data={'reason': 'Wrong'}).status_code)
            self.assertEqual(before, self.state())


class ReadingMcp(McpDbCase):
    def prepare(self):
        self.seed('documentos')
        db.session.execute(DocumentRevision.__table__.update().values(estado=EstadoRevision.vigente))
        db.session.commit()

    async def test_document_immutable_mcp_and_objectives_update_preserved(self):
        self.prepare()
        result = await self.call(mcp_actor(RoleEnum.OPERATIVO), 'qms_create',
            {'module': 'confirmaciones_lectura', 'data': PAYLOAD})
        self.assertFalse(result.is_error, result.content)
        before = hashes()
        refused = await self.call(mcp_actor(), 'qms_update', {'module': 'confirmaciones_lectura',
            'id': 1, 'data': {'tipo': 'objetivos', 'document_revision_id': None}})
        self.assertTrue(refused.is_error)
        self.assertEqual('Error executing tool qms_update: ' + IMMUTABLE, refused.content[0].text)
        self.assertEqual(before, hashes())
        self.assertNotIn('qms_delete', {t.name for t in await self.list_tools()})
        id = self.seed('confirmaciones_lectura')
        result = await self.call(mcp_actor(), 'qms_update', {'module': 'confirmaciones_lectura',
            'id': id, 'data': {'notas': 'Still editable'}})
        self.assertFalse(result.is_error)
        self.assertEqual('Still editable', result.structured_content['notas'])

    async def test_objectives_get_and_list_keep_the_existing_response_fields(self):
        id = self.seed('confirmaciones_lectura')
        expected = {'id', 'persona_id', 'tipo', 'document_revision_id', 'fecha_confirmacion',
                    'notas', 'created_at', 'updated_at', 'created_by_id', 'updated_by_id'}
        before = hashes()
        for tool, arguments in (('qms_get', {'id': id}), ('qms_list', {})):
            result = await self.call(mcp_actor(scopes=('read',)), tool,
                {'module': 'confirmaciones_lectura'} | arguments)
            self.assertFalse(result.is_error, result.content)
            record = result.structured_content if tool == 'qms_get' else result.structured_content['items'][0]
            self.assertEqual(expected, set(record))
            self.assertEqual(before, hashes())

    async def test_write_only_objectives_updates_preserve_existing_permissions(self):
        self.seed('personas')
        actor = mcp_actor(RoleEnum.OPERATIVO, scopes=('write',))
        result = await self.call(actor, 'qms_create', {'module': 'confirmaciones_lectura',
            'data': FORM | {'persona_id': 1, 'tipo': 'objetivos', 'document_revision_id': None}})
        self.assertFalse(result.is_error, result.content)
        updated = await self.call(actor, 'qms_update', {'module': 'confirmaciones_lectura',
            'id': result.structured_content['id'], 'data': {'notas': 'Still writable'}})
        self.assertFalse(updated.is_error, updated.content)
        self.assertEqual('Still writable', updated.structured_content['notas'])

    async def test_write_only_person_creation_preserves_existing_permissions(self):
        result = await self.call(mcp_actor(scopes=('write',)), 'qms_create',
            {'module': 'personas', 'data': {'nombre': 'Writer'}})
        self.assertFalse(result.is_error, result.content)
        self.assertEqual('Writer', result.structured_content['nombre'])
        self.assertEqual([], result.structured_content['rol_ids'])
        self.assertEqual([], result.structured_content['read_status'])

    async def test_mcp_status_read_only_and_annulment_cannot_be_written(self):
        self.prepare()
        # The flag is set through its administrator web service, not MCP.
        from app.services import read_confirmations
        documents.set_read_confirmation(db.session, Actor(None, 'fixture', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba"), 1, True)
        db.session.commit()
        before = hashes()
        result = await self.call(mcp_actor(), 'qms_get', {'module': 'personas', 'id': 1})
        self.assertEqual(before, hashes())
        document = await self.call(mcp_actor(), 'qms_get', {'module': 'documentos', 'id': 1})
        self.assertEqual(1, document.structured_content['effective_revision']['id'])
        self.assertTrue(document.structured_content['requires_read_confirmation'])
        self.assertEqual(before, hashes())
        self.assertEqual([{'document_id': 1, 'code': 'MC-1', 'title': 'Manual',
            'document_revision_id': 1, 'revision_number': 1, 'confirmed': False}],
            result.structured_content['read_status'])
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'confirmaciones_lectura', 'data': PAYLOAD})
        self.assertFalse(result.is_error)
        self.assertFalse(result.structured_content['annulled'])
        result = await self.call(mcp_actor(), 'qms_get', {'module': 'personas', 'id': 1})
        self.assertTrue(result.structured_content['read_status'][0]['confirmed'])
        read_confirmations.annul(db.session, Actor(None, 'fixture', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba"), 1, 'Wrong')
        db.session.commit()
        result = await self.call(mcp_actor(), 'qms_get', {'module': 'confirmaciones_lectura', 'id': 1})
        self.assertTrue(result.structured_content['annulled'])
        self.assertEqual('Wrong', result.structured_content['annulment']['reason'])
        result = await self.call(mcp_actor(), 'qms_get', {'module': 'personas', 'id': 1})
        self.assertFalse(result.structured_content['read_status'][0]['confirmed'])
        from app.services.errors import PermissionDenied
        before = hashes()
        with self.assertRaises(PermissionDenied):
            read_confirmations.annul(db.session, mcp_actor(), 1, 'MCP forbidden')
        with self.assertRaises(PermissionDenied):
            documents.set_read_confirmation(db.session, mcp_actor(), 1, False)
        self.assertEqual(before, hashes())
        for module, data in (('confirmaciones_lectura', {'annulled': True, 'reason': 'Wrong'}),
                              ('personas', {'read_status': []}),
                              ('documentos', {'requires_read_confirmation': True})):
            result = await self.call(mcp_actor(), 'qms_update', {'module': module, 'id': 1, 'data': data})
            self.assertTrue(result.is_error)
            self.assertEqual(before, hashes())

    async def test_mcp_duplicate_draft_and_scope_refusals_are_atomic(self):
        self.prepare()
        self.seed('confirmaciones_lectura', tipo='documento', document_revision_id=1)
        before = hashes()
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'confirmaciones_lectura', 'data': PAYLOAD})
        self.assertTrue(result.is_error)
        self.assertEqual('Error executing tool qms_create: ' + DUPLICATE, result.content[0].text)
        self.assertEqual(before, hashes())
        db.session.execute(DocumentRevision.__table__.update().values(estado=EstadoRevision.borrador))
        db.session.commit()
        before = hashes()
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'confirmaciones_lectura', 'data': PAYLOAD})
        self.assertTrue(result.is_error)
        self.assertEqual('Error executing tool qms_create: ' + IN_FORCE, result.content[0].text)
        self.assertEqual(before, hashes())
        result = await self.call(mcp_actor(scopes=('read',)), 'qms_create',
            {'module': 'confirmaciones_lectura', 'data': PAYLOAD})
        self.assertTrue(result.is_error)
        self.assertEqual(before, hashes())


class ReadingMigration(RegisterRoutesBase):
    def test_additive_migration_tolerates_legacy_duplicate_and_draft_rows(self):
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/e2a4c6e8f0b3_read_confirmation_status.py'
        self.assertTrue(path.exists())
        spec = importlib.util.spec_from_file_location('reading_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('d1f3a5c7e9b2', migration.down_revision)
        engine = create_engine('sqlite:///:memory:')
        try:
            with engine.begin() as connection:
                connection.execute(text('PRAGMA foreign_keys=ON'))
                connection.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY)'))
                connection.execute(text('CREATE TABLE personas (id INTEGER PRIMARY KEY)'))
                connection.execute(text('CREATE TABLE documents (id INTEGER PRIMARY KEY)'))
                connection.execute(text('CREATE TABLE document_revisions (id INTEGER PRIMARY KEY, '
                    'document_id INTEGER REFERENCES documents(id), estado TEXT)'))
                connection.execute(text('CREATE TABLE confirmaciones_lectura '
                    '(id INTEGER PRIMARY KEY, persona_id INTEGER REFERENCES personas(id), '
                    'tipo TEXT, document_revision_id INTEGER REFERENCES document_revisions(id))'))
                connection.execute(text('INSERT INTO personas VALUES (1)'))
                connection.execute(text('INSERT INTO documents VALUES (1)'))
                connection.execute(text("INSERT INTO document_revisions VALUES (1, 1, 'borrador')"))
                connection.execute(text("INSERT INTO confirmaciones_lectura VALUES (1, 1, 'documento', 1), (2, 1, 'documento', 1)"))
                before = connection.execute(text('SELECT * FROM confirmaciones_lectura')).all()
                with patch.object(migration, 'op', Operations(MigrationContext.configure(connection))):
                    migration.upgrade()
                self.assertEqual(before, connection.execute(text('SELECT * FROM confirmaciones_lectura')).all())
                self.assertEqual([(0,)], connection.execute(text('SELECT requires_read_confirmation FROM documents')).all())
        finally:
            engine.dispose()
