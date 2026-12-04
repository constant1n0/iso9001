"""Independent T1 probes: S1/S2/S4/S5; isolated SQLite and storage."""
import hashlib
import io
from pathlib import Path
import stat
import tempfile
from unittest.mock import patch

from app.extensions import db
from app.models import RoleEnum, User
from app.services import equipment_certificates, policy
from app.services.errors import PermissionDenied
from register_routes import RegisterRoutesBase
from mcp_support import McpDbCase, SEEDS, mcp_actor
from test_communication_independent import hashes
from test_equipment_screens import CHECK, MASTER

PDF = b'%PDF-1.6\nindependent certificate\n%%EOF\n'
NEW = '/equipos/1/comprobaciones/nueva'
URL = '/equipos/comprobaciones/{}/certificado'


class IndependentCertificates(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.storage = Path(temporary.name)
        self.app.config['DOCUMENT_STORAGE_DIR'] = str(self.storage)
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual(
            302, self.client.post('/equipos/nuevo', data=MASTER).status_code)

    def state(self):
        with self.app.app_context():
            return hashes()

    def files(self):
        return {
            str(p.relative_to(self.storage)): p.read_bytes()
            for p in self.storage.rglob('*') if p.is_file()
        }

    def upload(self, payload=PDF, name='probe.pdf',
               mime='application/pdf', **changes):
        response = self.client.post(NEW, data=CHECK | changes | {
            'certificate_file': (io.BytesIO(payload), name, mime)})
        response.request.close()
        return response

    def test_s2_s5_rejections_preserve_existing_data_and_files(self):
        self.assertEqual(302, self.upload().status_code)
        cases = [
            (b'<html>fake</html>', 'fake.pdf',
             'El contenido del fichero no es un PDF, DOCX, XLSX u ODT válido.'),
            (PDF, 'real.txt', 'Solo se admiten certificados PDF.'),
            (b'', 'empty.pdf', 'El fichero está vacío.'),
            (PDF + b' ' * (20 * 1024 * 1024 + 1 - len(PDF)), 'big.pdf',
             'El fichero supera el tamaño máximo de 20 MB.'),
        ]
        for payload, name, message in cases:
            with self.subTest(name=name):
                before = self.state(), self.files()
                response = self.upload(payload, name)
                self.assertEqual(200, response.status_code)
                self.assertIn(message, response.text)
                self.assertEqual(before, (self.state(), self.files()))
        before = self.state(), self.files()
        response = self.upload(fecha_proxima='2010-01-01')
        self.assertEqual(200, response.status_code)
        self.assertIn(
            'Un resultado apto requiere una próxima fecha posterior '
            'a la comprobación.', response.text)
        self.assertEqual(before, (self.state(), self.files()))

    def test_s2_s5_mime_names_storage_and_headers(self):
        for name in (
            '../../outside.pdf', r'C:\fakepath\résultat.PDF',
            'x";evil.pdf', 'a' * 180 + '.pdf',
        ):
            before = self.state(), self.files()
            response = self.upload(name=name, mime='text/html')
            if response.status_code == 200:
                self.assertEqual(before, (self.state(), self.files()))
                continue
            self.assertEqual(302, response.status_code)
        files = self.files()
        self.assertGreaterEqual(len(files), 3)
        for filename, payload in files.items():
            path = self.storage / filename
            self.assertEqual(PDF, payload)
            self.assertEqual('equipment-certificates', path.parent.name)
            self.assertRegex(path.name, r'^[0-9a-f]{32}$')
            self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))
            self.assertFalse(
                path.is_relative_to(Path(self.app.static_folder)))
            self.assertEqual(
                404, self.client.get('/static/' + path.name).status_code)
        for check in range(1, len(files) + 1):
            response = self.client.get(URL.format(check))
            self.assertEqual(PDF, response.data)
            self.assertEqual(
                'nosniff', response.headers['X-Content-Type-Options'])
            self.assertEqual(
                '"' + hashlib.sha256(PDF).hexdigest() + '"',
                response.headers['ETag'])
            self.assertTrue(response.headers[
                'Content-Disposition'].startswith('attachment;'))
            self.assertNotIn('..', response.headers['Content-Disposition'])
            response.close()

    def test_s2_s4_roles_anonymous_and_permission_before_disk(self):
        self.assertEqual(302, self.upload().status_code)
        for role in RoleEnum:
            self.login(role)
            before = self.state(), self.files()
            response = self.client.get(URL.format(1))
            self.assertEqual(200, response.status_code)
            self.assertEqual(PDF, response.data)
            response.close()
            self.assertEqual(before, (self.state(), self.files()))
            self.assertEqual(302, self.upload(name='role.pdf').status_code)
            if role is RoleEnum.OPERATIVO:
                self.assertEqual(before, (self.state(), self.files()))
        response = self.app.test_client().get(URL.format(1))
        self.assertEqual(302, response.status_code)
        self.assertIn('/login', response.location)
        self.login(RoleEnum.ADMINISTRADOR)
        original = policy.require

        def deny(actor, action, resource):
            if (action == policy.Action.READ
                    and resource == policy.Resource.MEASURING_EQUIPMENT):
                raise PermissionDenied()
            return original(actor, action, resource)

        before = self.state(), self.files()
        with patch.object(policy, 'require', side_effect=deny), patch(
                'app.services.document_files.open_stored') as opened:
            response = self.client.get(URL.format(1), headers={
                'If-None-Match': '"' + hashlib.sha256(PDF).hexdigest() + '"'})
            self.assertEqual(302, response.status_code)
            opened.assert_not_called()
        self.assertEqual(before, (self.state(), self.files()))

    def test_s2_s4_check_ids_and_name_tampering(self):
        self.assertEqual(302, self.client.post(NEW, data=CHECK).status_code)
        self.assertEqual(302, self.upload().status_code)
        self.assertEqual(
            302, self.upload(PDF + b'other', 'other.pdf').status_code)
        before = self.state(), self.files()
        for check_id in (0, 1, 999):
            self.assertEqual(
                404, self.client.get(URL.format(check_id)).status_code)
        for query in (
            '?filename=../../etc/passwd', '?name=other.pdf', '?check_id=3',
        ):
            response = self.client.get(URL.format(2) + query)
            self.assertEqual(200, response.status_code)
            self.assertEqual(PDF, response.data)
            response.close()
        response = self.client.get(URL.format(3))
        self.assertEqual(PDF + b'other', response.data)
        response.close()
        self.assertEqual(before, (self.state(), self.files()))

    def test_s2_immutability_and_csrf(self):
        self.assertEqual(302, self.upload().status_code)
        before = self.state(), self.files()
        for method in ('post', 'put', 'patch', 'delete'):
            for suffix in ('', '/delete', '/replace', '/attachment'):
                response = getattr(self.client, method)(
                    URL.format(1) + suffix, data={
                        'certificate_file': (
                            io.BytesIO(PDF + b'changed'), 'changed.pdf')})
                response.request.close()
                self.assertIn(response.status_code, (404, 405))
                self.assertEqual(before, (self.state(), self.files()))
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(400, self.upload().status_code)
        self.assertEqual(before, (self.state(), self.files()))

    def test_s4_empty_browser_selection_is_optional(self):
        self.assertEqual(302, self.upload(b'', '').status_code)
        self.assertEqual({}, self.files())

    def test_s2_missing_symlink_and_inactive_downloads(self):
        self.assertEqual(302, self.upload().status_code)
        path = self.storage / next(iter(self.files()))
        target = self.storage / 'other-private-file'
        path.rename(target)
        before = self.state(), self.files()
        self.assertEqual(404, self.client.get(URL.format(1)).status_code)
        self.assertEqual(before, (self.state(), self.files()))
        path.symlink_to(target)
        before = self.state()
        self.assertEqual(404, self.client.get(URL.format(1)).status_code)
        self.assertEqual(before, self.state())
        self.assertTrue(path.is_symlink())
        self.assertEqual(PDF, target.read_bytes())
        path.unlink()
        target.rename(path)
        with self.app.app_context():
            db.session.execute(db.update(User).where(
                User.id == self.ids[RoleEnum.ADMINISTRADOR]
            ).values(active=False))
            db.session.commit()
        before = self.state(), self.files()
        response = self.client.get(URL.format(1))
        self.assertEqual(302, response.status_code)
        self.assertIn('/login', response.location)
        self.assertEqual(before, (self.state(), self.files()))

    def test_s5_higher_config_and_request_limit(self):
        self.app.config['DOCUMENT_MAX_BYTES'] = 40 * 1024 * 1024
        before = self.state(), self.files()
        response = self.upload(
            PDF + b' ' * (20 * 1024 * 1024 + 1 - len(PDF)))
        self.assertEqual(200, response.status_code)
        self.assertIn(
            'El fichero supera el tamaño máximo de 20 MB.', response.text)
        self.assertEqual(before, (self.state(), self.files()))
        self.app.config['MAX_CONTENT_LENGTH'] = 1024
        self.assertEqual(
            413, self.upload(PDF + b' ' * 2048).status_code)
        self.assertEqual(before, (self.state(), self.files()))

    def test_s2_postflush_and_commit_failures(self):
        self.assertEqual(302, self.upload().status_code)
        before = self.state(), self.files()
        original = equipment_certificates._record

        def fail(*args):
            original(*args)
            raise RuntimeError('independent failure after certificate flush')

        with patch.object(
                equipment_certificates, '_record', side_effect=fail):
            self.assertEqual(500, self.upload().status_code)
        self.assertEqual(before, (self.state(), self.files()))
        with patch.object(db.session, 'commit', side_effect=RuntimeError(
                'independent failed commit')):
            self.assertEqual(500, self.upload().status_code)
        # An uncertain commit keeps the new file for the cleanup command; nothing else changes.
        state, files = self.state(), self.files()
        self.assertEqual(before[0], state)
        self.assertEqual(before[1], {k: v for k, v in files.items() if k in before[1]})
        self.assertEqual(1, len(files) - len(before[1]))


class IndependentCertificateMcp(McpDbCase):
    async def test_s2_s4_metadata_and_mutation_rejections(self):
        self.seed('comprobaciones_equipo')
        module = {'module': 'comprobaciones_equipo'}
        for role in RoleEnum:
            result = await self.call(
                mcp_actor(role), 'qms_get', module | {'id': 1})
            self.assertFalse(result.is_error)
            self.assertIsNone(result.structured_content['certificate'])
        for key in (
            'certificate', 'certificate_file', 'attachment_name',
            'attachment_path', 'attachment_size', 'attachment_sha256',
            'attachment_mime',
        ):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_create', module | {
                'data': SEEDS['comprobaciones_equipo']
                | {key: 'explicit-upload'}})
            self.assertTrue(result.is_error)
            self.assertEqual(
                'Error executing tool qms_create: Campos no permitidos: '
                + key + '.', result.content[0].text)
            self.assertEqual(before, hashes())
        for data in (
            {'certificate': None}, {'attachment_path': 'a' * 32},
            {'certificado': 'replace'},
        ):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_update', module | {
                'id': 1, 'data': data})
            self.assertTrue(result.is_error)
            self.assertEqual(
                'Error executing tool qms_update: Las comprobaciones '
                'no se modifican ni se eliminan; registra una nueva.',
                result.content[0].text)
            self.assertEqual(before, hashes())
        for equipment_id in (0, -1, 999):
            result = await self.call(mcp_actor(), 'qms_list', module | {
                'filters': {'equipo_id': equipment_id}})
            self.assertEqual(0, result.structured_content['total'])
