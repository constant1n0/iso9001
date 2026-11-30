"""S2/S5 and T1 security: anonymous guessing and immediate revocation."""
import hashlib
import io
import shutil
import tempfile
from pathlib import Path

from test_document_screens import ScreensBase, R, ADMIN
from test_document_files import PDF
from app.extensions import db
from app.models import DocumentCategory as C


class AnonymousBoundaryProbe(ScreensBase):
    def setUp(self):
        self.database = Path(tempfile.mkdtemp()) / 'policy.sqlite'
        self.addCleanup(shutil.rmtree, self.database.parent)
        self.overrides = {'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(self.database)}
        super().setUp()

    def digest(self):
        return hashlib.sha256(self.database.read_bytes()).hexdigest()

    def url(self, doc, rev):
        return f'/politica-calidad/{doc}/revisions/{rev}/attachment'

    def attach(self, doc, number, marker):
        rev = self.revision(doc, number).id
        self.login(ADMIN)
        self.assertEqual(302, self.client.post(self.rev_url(doc, rev, 'attachment'),
            data={'file': (io.BytesIO(PDF + marker), 'policy.pdf')}).status_code)
        return rev

    def flag(self, doc, action):
        self.login(ADMIN)
        self.assertEqual(302, self.client.post(
            f'/documents/{doc}/publicacion/{action}').status_code)

    def test_guessing_and_revocation(self):
        doc = self.seed(category=C.POLITICA_CALIDAD, content='OBSOLETE_SECRET')
        old = self.attach(doc, 1, b'OLD_SECRET')
        self.advance(doc, 1, R.vigente)
        current = self.later_draft(doc, content='PUBLIC_CURRENT')
        self.attach(doc, 2, b'CURRENT')
        self.advance(doc, 2, R.vigente)
        draft = self.later_draft(doc, content='DRAFT_SECRET')
        self.attach(doc, 3, b'DRAFT_SECRET')
        hidden = self.seed('HIDDEN', category=C.POLITICA_CALIDAD, content='HIDDEN_SECRET')
        hidden_rev = self.attach(hidden, 1, b'HIDDEN_SECRET')
        self.advance(hidden, 1, R.vigente)
        other = self.seed('OTHER', content='OTHER_SECRET')
        other_rev = self.attach(other, 1, b'OTHER_SECRET')
        self.advance(other, 1, R.vigente)
        self.flag(doc, 'activar')
        anon = self.app.test_client()
        page = anon.get('/politica-calidad')
        self.assertEqual(200, page.status_code)
        self.assertIn(b'PUBLIC_CURRENT', page.data)
        for secret in (b'OBSOLETE_SECRET', b'DRAFT_SECRET', b'HIDDEN_SECRET',
                       b'OTHER_SECRET', b'Eva Ruiz', b'Luis Gil', b'/logout', b'/dashboard'):
            self.assertNotIn(secret, page.data)
        canonical = anon.get(self.url(987654, 987654)).data
        cases = [(doc, old), (doc, draft), (hidden, hidden_rev), (other, other_rev),
                 (doc, other_rev), (hidden, current)]
        for value in ('abc', '-1', '0', '999999', '..%2F..%2Fetc%2Fpasswd', '1.0'):
            cases.extend(((value, current), (doc, value)))
        for d, r in cases:
            for method in ('GET', 'HEAD', 'POST'):
                before = self.digest()
                with anon.open(self.url(d, r), method=method) as response:
                    self.assertIn(response.status_code, (404, 405), (d, r, method))
                    if method == 'GET':
                        self.assertEqual(canonical, response.data)
                self.assertEqual(before, self.digest())
        url = self.url(doc, current)
        with anon.get(url) as response:
            self.assertEqual(PDF + b'CURRENT', response.data)
            etag = response.headers['ETag']
        self.advance(doc, 3, R.vigente)
        for headers in ({}, {'If-None-Match': etag}, {'Range': 'bytes=0-4'}):
            self.assertEqual(404, anon.get(url, headers=headers).status_code)
        self.assertNotIn(b'PUBLIC_CURRENT', anon.get('/politica-calidad').data)
        self.flag(doc, 'desactivar')
        self.assertEqual(404, anon.get(self.url(doc, draft)).status_code)
        self.assertNotIn(b'DRAFT_SECRET', anon.get('/politica-calidad').data)

    def test_out_of_range_ids_are_neutral_not_server_errors(self):
        anon = self.app.test_client()
        for d, r in ((10**30, 1), (1, 10**30)):
            with self.subTest(document=d, revision=r):
                before = self.digest()
                response = anon.get(self.url(d, r))
                self.assertEqual(before, self.digest())
                self.assertEqual((404, {'message': 'Recurso no encontrado'}),
                                 (response.status_code, response.get_json()))
                self.assertEqual(before, self.digest())

    def test_hidden_attachment_options_obeys_rejection_contract(self):
        anon = self.app.test_client()
        before = self.digest()
        response = anon.options(self.url(999999, 999999))
        self.assertEqual(before, self.digest())
        self.assertIn(response.status_code, (404, 405))
