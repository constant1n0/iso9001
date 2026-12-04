"""Certificate rules through web and MCP interfaces; all files live in system temp."""
import hashlib
import io
from pathlib import Path
import stat
import tempfile
from unittest.mock import patch

from app import session_lifetime
from app.extensions import db
from app.models import RoleEnum
from app.services import policy
from app.services.errors import PermissionDenied
from mcp_support import McpDbCase, SEEDS, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes
from test_equipment_screens import CHECK, MASTER

PDF = b'%PDF-1.7\ncertificate\n%%EOF\n'
LIMIT = 20 * 1024 * 1024
NEW = '/equipos/1/comprobaciones/nueva'
DOWNLOAD = '/equipos/comprobaciones/1/certificado'


class CertificateWebTests(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory(prefix='equipment-certificates-')
        self.addCleanup(temporary.cleanup)
        self.storage = Path(temporary.name)
        self.app.config['DOCUMENT_STORAGE_DIR'] = str(self.storage)
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual(302, self.client.post('/equipos/nuevo', data=MASTER).status_code)

    def state(self):
        with self.app.app_context():
            return hashes()

    def files(self):
        return sorted(path for path in self.storage.rglob('*') if path.is_file())

    def upload(self, content=PDF, name='certificate.pdf', **changes):
        response = self.client.post(NEW, data=CHECK | changes | {
            'certificate_file': (io.BytesIO(content), name)})
        response.request.close()
        return response

    def test_additive_migration_preserves_existing_rows_and_rolls_back(self):
        import importlib.util
        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        from sqlalchemy import inspect
        from app.models import EquipmentCheckCertificate

        self.assertEqual(302, self.client.post(NEW, data=CHECK).status_code)
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/f3b5d7e9a1c4_equipment_certificates.py'
        spec = importlib.util.spec_from_file_location('certificate_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('e2a4c6e8f0b3', migration.down_revision)
        with self.app.app_context():
            db.session.remove()
            EquipmentCheckCertificate.__table__.drop(db.engine)
            with db.engine.begin() as connection:
                tables = sorted(inspect(connection).get_table_names())
                def legacy_rows():
                    return [(table, connection.exec_driver_sql(f'SELECT * FROM "{table}"').fetchall())
                            for table in tables]
                before = legacy_rows()
                with patch.object(migration, 'op', Operations(MigrationContext.configure(connection))):
                    migration.upgrade()
                    self.assertEqual(before, legacy_rows())
                    self.assertEqual([], connection.exec_driver_sql(
                        'SELECT * FROM equipment_check_certificates').fetchall())
                    migration.downgrade()
                    self.assertEqual(tables, sorted(inspect(connection).get_table_names()))
                    self.assertEqual(before, legacy_rows())
                    migration.upgrade()
        self.assertEqual(200, self.client.get('/equipos/').status_code)

    def test_optional_file_preserves_web_creation_and_history(self):
        response = self.client.post(NEW, data=CHECK)
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.endswith('/equipos/1'))
        history = self.client.get('/equipos/1')
        self.assertEqual(200, history.status_code)
        for value in ('Lab', 'Patrón C-1', 'C-1', '1 comprobaciones'):
            self.assertIn(value, history.get_data(as_text=True))
        self.assertEqual([], self.files())
        self.assertEqual(404, self.client.get(DOWNLOAD).status_code)
        form = self.client.get(NEW).get_data(as_text=True)
        self.assertIn('enctype="multipart/form-data"', form)
        self.assertIn('name="certificate_file"', form)
        self.assertIn('accept=".pdf"', form)

    def test_pdf_stored_securely_and_downloaded_with_hash_headers(self):
        self.assertEqual(302, self.upload(name='../certificado á.pdf').status_code)
        stored, = self.files()
        self.assertEqual(PDF, stored.read_bytes())
        self.assertEqual(0o600, stat.S_IMODE(stored.stat().st_mode))
        self.assertFalse(stored.is_relative_to(Path(self.app.static_folder)))
        self.assertNotEqual('certificado á.pdf', stored.name)
        self.assertIn('/certificado', self.client.get('/equipos/1').get_data(as_text=True))
        response = self.client.get(DOWNLOAD)
        self.addCleanup(response.close)
        self.assertEqual(200, response.status_code)
        self.assertEqual(PDF, response.data)
        self.assertEqual('application/pdf', response.mimetype)
        self.assertEqual('nosniff', response.headers['X-Content-Type-Options'])
        self.assertTrue(response.headers['Content-Disposition'].startswith('attachment;'))
        self.assertIn("filename*=UTF-8''certificado%20%C3%A1.pdf",
                      response.headers['Content-Disposition'])
        self.assertEqual('"' + hashlib.sha256(PDF).hexdigest() + '"', response.headers['ETag'])
        cached = self.client.get(DOWNLOAD, headers={'If-None-Match': response.headers['ETag']})
        self.addCleanup(cached.close)
        self.assertEqual(304, cached.status_code)

    def test_non_pdf_content_with_pdf_name_is_rejected_atomically(self):
        before = self.state()
        response = self.upload(b'<html>not a PDF</html>')
        self.assertEqual(200, response.status_code)
        self.assertIn('El contenido del fichero', response.get_data(as_text=True))
        self.assertEqual(before, self.state())
        self.assertEqual([], self.files())

    def test_other_extension_and_empty_pdf_are_rejected_atomically(self):
        for content, name in ((PDF, 'certificate.docx'), (b'', 'empty.pdf')):
            with self.subTest(name=name):
                before = self.state()
                self.assertEqual(200, self.upload(content, name).status_code)
                self.assertEqual(before, self.state())
                self.assertEqual([], self.files())

    def test_twenty_mb_boundary_and_oversized_rejection(self):
        before = self.state()
        response = self.upload(PDF + b' ' * (LIMIT + 1 - len(PDF)))
        self.assertEqual(200, response.status_code)
        self.assertIn('El fichero supera el tamaño máximo de 20 MB.', response.get_data(as_text=True))
        self.assertEqual(before, self.state())
        self.assertEqual([], self.files())
        self.assertEqual(302, self.upload(PDF + b' ' * (LIMIT - len(PDF))).status_code)
        self.assertEqual(LIMIT, self.files()[0].stat().st_size)

    def test_lower_document_size_setting_is_respected(self):
        self.app.config['DOCUMENT_MAX_BYTES'] = len(PDF) - 1
        before = self.state()
        self.assertEqual(200, self.upload().status_code)
        self.assertEqual(before, self.state())
        self.assertEqual([], self.files())

    def test_invalid_check_removes_accepted_upload_without_database_changes(self):
        before = self.state()
        self.assertEqual(200, self.upload(fecha_proxima='2019-01-01').status_code)
        self.assertEqual(before, self.state())
        self.assertEqual([], self.files())

    def test_failed_commit_rolls_back_check_but_keeps_file_for_cleanup(self):
        # The commit may have succeeded with its acknowledgement lost: never delete then.
        before = self.state()
        def fail_commit():
            self.assertEqual(1, len(self.files()), 'file must exist before commit')
            raise RuntimeError('simulated commit failure')
        with patch.object(db.session, 'commit', side_effect=fail_commit), \
                self.assertLogs('app.routes.equipment_routes', 'ERROR') as logs:
            self.assertEqual(500, self.upload().status_code)
        self.assertEqual(before, self.state())
        kept = self.files()
        self.assertEqual(1, len(kept))
        self.assertIn(kept[0].name, '\n'.join(logs.output))
        self.assertIn('flask cleanup-document-files', '\n'.join(logs.output))

    def orphan(self, name, age_seconds):
        import os
        import time
        directory = self.storage / 'equipment-certificates'
        directory.mkdir(mode=0o700, exist_ok=True)
        path = directory / name
        path.write_bytes(b'x')
        moment = time.time() - age_seconds
        os.utime(path, (moment, moment))
        return name

    def certificate_names(self):
        directory = self.storage / 'equipment-certificates'
        return sorted(p.name for p in directory.iterdir())

    def test_cleanup_removes_only_old_unreferenced_certificates(self):
        self.assertEqual(302, self.upload().status_code)
        referenced = self.certificate_names()[0]
        old, recent = self.orphan('a' * 32, 2 * 3600), self.orphan('b' * 32, 60)
        self.orphan('.upload-x.tmp', 2 * 3600)
        before = self.state()
        runner = self.app.test_cli_runner()
        with patch.object(db.session, 'commit', side_effect=AssertionError('no writes')):
            dry = runner.invoke(args=['cleanup-document-files', '--dry-run'])
        self.assertEqual(0, dry.exit_code, dry.output)
        self.assertIn('0 referenced, 0 orphaned, 0 too recent, 1 ignored.', dry.output)
        self.assertIn('Equipment certificates: 1 referenced, 1 orphaned, 1 too recent, 1 ignored.',
                      dry.output)
        self.assertIn(f'Dry run: would delete 1 orphaned certificate file(s): {old}', dry.output)
        self.assertEqual(4, len(self.certificate_names()))
        with patch.object(db.session, 'commit', side_effect=AssertionError('no writes')):
            real = runner.invoke(args=['cleanup-document-files'])
        self.assertEqual(0, real.exit_code, real.output)
        self.assertIn('Deleted 1 orphaned certificate file(s).', real.output)
        self.assertEqual(sorted(['.upload-x.tmp', referenced, recent]), self.certificate_names())
        self.assertEqual(before, self.state())
        self.assertEqual(200, self.client.get(DOWNLOAD).status_code)

    def test_cleanup_reads_every_reference_before_deleting_anything(self):
        from sqlalchemy.exc import SQLAlchemyError
        old = self.orphan('a' * 32, 2 * 3600)
        with patch.object(db.session, 'scalars', side_effect=SQLAlchemyError('down')):
            result = self.app.test_cli_runner().invoke(args=['cleanup-document-files'])
        self.assertNotEqual(0, result.exit_code)
        self.assertIn('The referenced files could not be read.', result.output)
        self.assertEqual([old], self.certificate_names())

    def test_cleanup_without_certificate_directory_keeps_previous_output(self):
        result = self.app.test_cli_runner().invoke(args=['cleanup-document-files'])
        self.assertEqual(0, result.exit_code, result.output)
        self.assertEqual('0 referenced, 0 orphaned, 0 too recent, 0 ignored.\n'
                         'Deleted 0 orphaned file(s).\n', result.output)
        self.assertFalse((self.storage / 'equipment-certificates').exists())

    def test_download_requires_login_and_equipment_read_permission(self):
        self.assertEqual(302, self.upload().status_code)
        before = self.state()
        anonymous = self.app.test_client().get(DOWNLOAD)
        self.assertEqual(302, anonymous.status_code)
        self.assertIn('/login', anonymous.location)
        original = policy.require
        def require(actor, action, resource):
            if action == policy.Action.READ and resource == policy.Resource.MEASURING_EQUIPMENT:
                raise PermissionDenied()
            return original(actor, action, resource)
        with patch.object(policy, 'require', side_effect=require), \
                patch('app.services.document_files.open_stored') as opened:
            self.assertEqual(302, self.client.get(DOWNLOAD).status_code)
            opened.assert_not_called()
        self.assertEqual(before, self.state())

    def test_unknown_missing_and_absent_certificate_return_404(self):
        self.assertEqual(404, self.client.get(DOWNLOAD).status_code)
        self.assertEqual(302, self.client.post(NEW, data=CHECK).status_code)
        self.assertEqual(404, self.client.get(DOWNLOAD).status_code)
        self.assertEqual(404, self.client.get(DOWNLOAD.replace('/1/', '/999/')).status_code)
        self.assertEqual(302, self.upload().status_code)
        with patch('app.services.document_files.open_stored', side_effect=FileNotFoundError):
            self.assertEqual(404, self.client.get(DOWNLOAD.replace('/1/', '/2/')).status_code)

    def test_no_later_attach_replace_or_delete_and_csrf_is_required(self):
        self.assertEqual(302, self.upload().status_code)
        before, files = self.state(), self.files()
        for suffix in ('', '/delete', '/replace'):
            self.assertIn(self.client.post(DOWNLOAD + suffix).status_code, (404, 405))
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(400, self.upload().status_code)
        self.assertEqual(before, self.state())
        self.assertEqual(files, self.files())


class CertificateMcpTests(McpDbCase):
    async def test_mcp_create_list_preserved_and_metadata_cannot_be_uploaded(self):
        self.seed('equipos_medicion')
        data = SEEDS['comprobaciones_equipo'] | {'certificado': 'C-1'}
        result = await self.call(mcp_actor(), 'qms_create', {
            'module': 'comprobaciones_equipo', 'data': data})
        self.assertFalse(result.is_error, result.content)
        self.assertIn('certificate', result.structured_content)
        self.assertIsNone(result.structured_content['certificate'])
        self.assertEqual('C-1', result.structured_content['certificado'])
        listed = await self.call(mcp_actor(), 'qms_list', {'module': 'comprobaciones_equipo',
                                                       'filters': {'equipo_id': 1}})
        self.assertEqual(1, listed.structured_content['total'])
        # SQLite reloads timezone-aware metadata without the UTC offset.
        expected = dict(result.structured_content)
        for key in ('created_at', 'updated_at'):
            expected[key] = expected[key].removesuffix('+00:00')
        self.assertEqual(expected, listed.structured_content['items'][0])
        for key in ('certificate', 'certificate_file', 'attachment_path'):
            before = hashes()
            rejected = await self.call(mcp_actor(), 'qms_create', {
                'module': 'comprobaciones_equipo', 'data': data | {key: 'fake.pdf'}})
            self.assertTrue(rejected.is_error)
            self.assertEqual(before, hashes())
        before = hashes()
        rejected = await self.call(mcp_actor(), 'qms_update', {
            'module': 'comprobaciones_equipo', 'id': 1, 'data': {'certificate': None}})
        self.assertTrue(rejected.is_error)
        self.assertEqual(before, hashes())
        missing = await self.call(mcp_actor(), 'qms_list', {'module': 'comprobaciones_equipo',
                                                        'filters': {'equipo_id': 999}})
        self.assertEqual(0, missing.structured_content['total'])

    async def test_mcp_reads_only_public_certificate_metadata_from_web_check(self):
        self.seed('equipos_medicion')
        _, _, user = self.issue_token()
        temporary = tempfile.TemporaryDirectory(prefix='equipment-mcp-certificates-')
        self.addCleanup(temporary.cleanup)
        self.app.config['DOCUMENT_STORAGE_DIR'] = temporary.name
        client = self.app.test_client()
        with client.session_transaction() as session:
            session['_user_id'] = str(user.id)
            session_lifetime.start(session)
        self.assertEqual(302, client.post(NEW, data=CHECK | {
            'certificate_file': (io.BytesIO(PDF), 'certificate.pdf')}).status_code)
        expected = {'name': 'certificate.pdf', 'size': len(PDF),
                    'sha256': hashlib.sha256(PDF).hexdigest()}
        before = hashes()
        for tool, args in (('qms_get', {'id': 1}), ('qms_list', {'filters': {'equipo_id': 1}})):
            result = await self.call(mcp_actor(), tool, {'module': 'comprobaciones_equipo'} | args)
            self.assertFalse(result.is_error, result.content)
            row = result.structured_content if tool == 'qms_get' else result.structured_content['items'][0]
            self.assertEqual(expected, row.get('certificate'))
            self.assertFalse(any(key.startswith('attachment_') for key in row))
        self.assertEqual(before, hashes())
