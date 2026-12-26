"""Public quality policy: an explicit, read-only projection of current revisions."""
import io
from unittest.mock import patch

from flask import url_for
from alembic.script import ScriptDirectory
from test_auth_bootstrap import PROJECT_ROOT

from test_delete_forms import _PostForms
from test_document_files import PDF
from test_document_screens import ADMIN, AUDITOR, OPERATIVO, R, ScreensBase

from app.extensions import db
from app.models import AuditLog, Document, DocumentCategory
from app.services import audit, document_revisions, documents
from app.services.actor import Actor
from app.services.errors import PermissionDenied, ValidationError

PUBLIC = '/politica-calidad'
POLICY = DocumentCategory.POLITICA_CALIDAD
CATEGORY_ERROR = 'Solo se puede publicar en la página pública una política de calidad.'


class PublicPolicyTestCase(ScreensBase):
    def publication_url(self, doc_id, enabled=True):
        return f'/documents/{doc_id}/publicacion/{"activar" if enabled else "desactivar"}'

    def attachment_url(self, doc_id, rev_id):
        return f'{PUBLIC}/{doc_id}/revisions/{rev_id}/attachment'

    def enable(self, doc_id, enabled=True):
        self.login()
        response = self.client.post(self.publication_url(doc_id, enabled))
        self.assertEqual(302, response.status_code)
        self.assertEqual(self.detail(doc_id), response.headers['Location'])

    def attach(self, doc_id, number=1, content=PDF):
        rev_id = self.revision(doc_id, number).id
        self.login()
        self.assertEqual(302, self.client.post(self.rev_url(doc_id, rev_id, 'attachment'),
            data={'file': (io.BytesIO(content), 'Policy.pdf')}).status_code)
        return rev_id

    def observed(self, doc_id):
        with self.app.app_context():
            return (audit.snapshot(documents.get(db.session,
                Actor(self.ids[ADMIN], 'administrador', ADMIN, 'web', reason="Motivo de prueba"), doc_id)),
                [audit.snapshot(row) for row in AuditLog.query.order_by(AuditLog.id)])

    def test_anonymous_reads_only_public_fields_and_exact_verified_attachment(self):
        doc_id = self.seed(category=POLICY, title='Quality commitment',
            content='Public text <script>not executable</script>', change_summary='Internal summary')
        rev_id = self.attach(doc_id)
        self.advance(doc_id, 1, R.vigente)
        self.later_draft(doc_id, content='Secret draft', change_summary='Secret notes')
        self.enable(doc_id)
        anonymous = self.app.test_client()
        response = anonymous.get(PUBLIC)
        self.assertEqual(200, response.status_code)
        page = response.get_data(as_text=True)
        for text in ('Quality commitment', 'Revisión 1', '05/10/2026',
                     'Public text &lt;script&gt;', self.attachment_url(doc_id, rev_id)):
            self.assertIn(text, page)
        for secret in ('Secret draft', 'Secret notes', 'Internal summary', 'Eva Ruiz', 'Luis Gil',
                       'administrador', '/dashboard', '/logout', 'Historial', '<script>'):
            self.assertNotIn(secret, page)
        self.assertEqual('no-store', response.headers['Cache-Control'])
        self.assertIn("object-src 'none'", response.headers['Content-Security-Policy'])
        download = anonymous.get(self.attachment_url(doc_id, rev_id))
        self.assertEqual((200, PDF, 'application/pdf'),
                         (download.status_code, download.data, download.mimetype))
        self.assertTrue(download.headers['Content-Disposition'].startswith('attachment;'))
        self.assertEqual('nosniff', download.headers['X-Content-Type-Options'])
        self.assertEqual('no-store', download.headers['Cache-Control'])
        download.close()

    def test_empty_page_is_identical_for_hidden_policies_and_guessed_files_are_404(self):
        anonymous = self.app.test_client()
        empty = anonymous.get(PUBLIC)
        self.assertEqual(200, empty.status_code)
        cases = [(None, POLICY), (R.en_revision, POLICY), (R.aprobado, POLICY),
                 (R.vigente, POLICY), (R.vigente, DocumentCategory.OTRO)]
        for index, (stage, category) in enumerate(cases):
            doc_id = self.seed(f'HIDDEN-{index}', category=category, content='Confidential')
            rev_id = self.attach(doc_id)
            if stage:
                self.advance(doc_id, 1, stage)
            if stage is not R.vigente:
                self.enable(doc_id)
            if index == 3:
                self.enable(doc_id)
                self.withdraw(doc_id)
            self.assertEqual(empty.data, anonymous.get(PUBLIC).data)
            response = anonymous.get(self.attachment_url(doc_id, rev_id))
            self.assertEqual((404, {'message': 'Recurso no encontrado'}),
                             (response.status_code, response.get_json()))
        unpublished = self.seed('UNPUBLISHED', R.vigente, category=POLICY)
        rev_id = self.revision(unpublished, 1).id
        for doc, rev in ((unpublished, rev_id), (unpublished, 999999), (999999, rev_id)):
            self.assertEqual(404, anonymous.get(self.attachment_url(doc, rev)).status_code)
        self.assertEqual(empty.data, anonymous.get(PUBLIC).data)

    def test_publication_is_attributed_audited_idempotent_and_revocable(self):
        doc_id = self.seed(stage=R.vigente, category=POLICY)
        before = self.observed(doc_id)
        self.enable(doc_id)
        after, rows = self.observed(doc_id)
        self.assertTrue(after['public_policy'])
        self.assertEqual(self.ids[ADMIN], after['updated_by_id'])
        self.assertEqual(len(before[1]) + 1, len(rows))
        row = rows[-1]
        self.assertEqual(('documents', doc_id, 'update', 'web', self.ids[ADMIN], 'administrador'),
            tuple(row[k] for k in ('entity_type', 'entity_id', 'action', 'channel',
                                  'actor_user_id', 'actor_label')))
        self.assertFalse(row['before']['public_policy'])
        self.assertTrue(row['after']['public_policy'])
        self.enable(doc_id)
        self.assertEqual((after, rows), self.observed(doc_id))
        page = self.html(self.detail(doc_id))
        self.assertIn('Publicada en la página pública', page)
        self.assertIn(PUBLIC, page)
        self.enable(doc_id, False)
        self.assertFalse(self.document(doc_id).public_policy)
        self.assertEqual(len(rows) + 1, len(self.observed(doc_id)[1]))
        self.assertNotIn('Texto de DOC-1', self.app.test_client().get(PUBLIC).get_data(as_text=True))

    def test_refused_publication_changes_neither_data_nor_audit(self):
        doc_id = self.seed(category=POLICY)
        other = self.seed('OTHER')
        self.enable(doc_id)
        for role in (AUDITOR, OPERATIVO):
            self.login(role)
            for enabled in (True, False):
                before = self.observed(doc_id)
                response = self.client.post(self.publication_url(doc_id, enabled))
                self.assertEqual(302, response.status_code)
                self.assertTrue(response.headers['Location'].endswith('/dashboard/'))
                self.assertEqual(before, self.observed(doc_id))
        self.login()
        for enabled in (True, False):
            before = self.observed(other)
            response = self.client.post(self.publication_url(other, enabled))
            self.assertEqual(302, response.status_code)
            self.assertIn(('danger', CATEGORY_ERROR), self.flashes())
            self.assertEqual(before, self.observed(other))
        for role, channel in ((AUDITOR, 'web'), (OPERATIVO, 'web'), (ADMIN, 'mcp')):
            before = self.observed(doc_id)
            with self.app.app_context(), self.assertRaises(PermissionDenied):
                documents.set_public_policy(db.session,
                    Actor(self.ids[role], role.name, role, channel), doc_id, True)
            self.assertEqual(before, self.observed(doc_id))

    def test_current_revision_replaces_old_public_text_and_attachment(self):
        doc_id = self.seed(category=POLICY, content='Original public text')
        old = self.attach(doc_id)
        self.advance(doc_id, 1, R.vigente)
        self.enable(doc_id)
        new = self.later_draft(doc_id, content='Replacement public text')
        self.attach(doc_id, 2, PDF + b'new')
        anonymous = self.app.test_client()
        self.assertEqual(404, anonymous.get(self.attachment_url(doc_id, new)).status_code)
        self.advance(doc_id, 2, R.vigente)
        page = anonymous.get(PUBLIC).get_data(as_text=True)
        self.assertIn('Replacement public text', page)
        self.assertIn('Revisión 2', page)
        self.assertNotIn('Original public text', page)
        self.assertEqual(404, anonymous.get(self.attachment_url(doc_id, old)).status_code)
        with anonymous.get(self.attachment_url(doc_id, new)) as response:
            self.assertEqual(PDF + b'new', response.data)
        self.enable(doc_id, False)
        self.assertEqual(404, anonymous.get(self.attachment_url(doc_id, new)).status_code)

    def test_published_document_cannot_change_to_another_category(self):
        doc_id = self.seed(category=POLICY)
        self.enable(doc_id)
        before = self.observed(doc_id)
        with self.app.app_context(), self.assertRaisesRegex(ValidationError, CATEGORY_ERROR):
            documents.update(db.session, Actor(self.ids[ADMIN], 'admin', ADMIN, 'web', reason="Motivo de prueba"),
                             doc_id, {'category': DocumentCategory.OTRO})
        self.assertEqual(before, self.observed(doc_id))

    def test_authenticated_screens_and_download_keep_previous_behavior(self):
        doc_id = self.seed(content='Internal draft content')
        rev_id = self.attach(doc_id)
        for role in (ADMIN, AUDITOR):
            self.login(role)
            page = self.html(self.detail(doc_id))
            self.assertIn('Internal draft content', page)
            self.assertIn('Historial de revisiones', page)
            self.assertNotIn('Publicada en la página pública', page)
            response = self.client.get(self.rev_url(doc_id, rev_id, 'attachment'))
            self.assertEqual((200, PDF, 'no-store'),
                             (response.status_code, response.data, response.headers['Cache-Control']))
            response.close()
        self.login(OPERATIVO)
        self.assertEqual(404, self.client.get(self.detail(doc_id)).status_code)

    def test_endpoint_inventory_keeps_every_other_endpoint_authenticated(self):
        # The company logo is public: the sign-in page shows it (company-settings S4).
        known_public = {'static', 'auth.login', 'auth.reset_password_request',
                        'auth.reset_password', 'public_policy.index', 'public_policy.attachment',
                        'settings.logo'}
        anonymous = self.app.test_client()
        for rule in self.app.url_map.iter_rules():
            if rule.endpoint in known_public:
                continue
            values = {name: (sorted(converter.items)[0] if hasattr(converter, 'items') else
                       'test' if converter.__class__.__name__ in
                       ('UnicodeConverter', 'PathConverter') else 1)
                      for name, converter in rule._converters.items()}
            with self.app.test_request_context():
                path = url_for(rule.endpoint, **values)
            for method in rule.methods - {'HEAD', 'OPTIONS'}:
                with self.subTest(endpoint=rule.endpoint, method=method):
                    response = anonymous.open(path, method=method)
                    self.assertEqual(302, response.status_code)
                    self.assertIn('/login', response.headers['Location'])

    def test_public_page_and_download_retain_rate_limits_and_security_headers(self):
        # Preserve the existing limiter and global headers; no auth hook is exempted.
        import test_auth_bootstrap as bootstrap
        from app.extensions import limiter
        app = bootstrap.build_app(RATELIMIT_ENABLED=True, DOCUMENT_STORAGE_DIR=self.storage)
        self.addCleanup(setattr, limiter, 'enabled', False)
        with app.app_context():
            db.create_all()

        def cleanup():
            with app.app_context():
                db.session.remove()
                db.drop_all()

        self.addCleanup(cleanup)
        anonymous = app.test_client()
        for path, status in ((PUBLIC, 200), (self.attachment_url(999, 999), 404)):
            for _ in range(60):
                response = anonymous.get(path)
                self.assertEqual(status, response.status_code)
            response = anonymous.get(path)
            self.assertEqual(429, response.status_code)
            self.assertEqual('nosniff', response.headers['X-Content-Type-Options'])
            self.assertIn("default-src 'self'", response.headers['Content-Security-Policy'])
        self.assertEqual(405, anonymous.post(PUBLIC).status_code)

    def test_category_guard_compares_text_in_model_and_migration(self):
        # Never coerce the literal to a just-added PostgreSQL enum value.
        expected = "NOT public_policy OR CAST(category AS TEXT) = 'POLITICA_CALIDAD'"
        constraint, = (constraint for constraint in Document.__table__.constraints
                       if constraint.name == 'ck_documents_public_policy_category')
        self.assertEqual(expected, str(constraint.sqltext))
        scripts = ScriptDirectory(str(PROJECT_ROOT / 'migrations'))
        migration = scripts.get_revision('b9d1f3a5c7e0').module
        with patch.object(migration.op, 'add_column'), \
                patch.object(migration.op, 'create_check_constraint') as create:
            migration.upgrade()
        create.assert_called_once_with('ck_documents_public_policy_category', 'documents', expected)

    def test_invalid_attachment_ids_do_not_query_the_database(self):
        anonymous = self.app.test_client()
        for doc_id, rev_id in ((0, 1), (1, 0), (2**31, 1), (1, 2**31)):
            with self.subTest(document=doc_id, revision=rev_id), \
                    patch.object(db.session, 'execute', side_effect=AssertionError('Unexpected query')):
                response = anonymous.get(self.attachment_url(doc_id, rev_id))
                self.assertEqual((404, {'message': 'Recurso no encontrado'}),
                                 (response.status_code, response.get_json()))

    def test_only_public_endpoints_reject_automatic_options(self):
        anonymous = self.app.test_client()
        for url in (PUBLIC, self.attachment_url(999999, 999999)):
            self.assertEqual(405, anonymous.options(url).status_code)
        self.assertEqual(200, anonymous.options('/documents/').status_code)

    def test_migration_has_one_head_and_the_requested_parent(self):
        scripts = ScriptDirectory(str(PROJECT_ROOT / 'migrations'))
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('b9d1f3a5c7e0', scripts.get_revision('c0e2f4a6b8d1').down_revision)
        self.assertEqual('a8c0e2f4b6d9', scripts.get_revision('b9d1f3a5c7e0').down_revision)

    def test_published_policy_without_attachment_has_no_download(self):
        doc_id = self.seed(stage=R.vigente, category=POLICY)
        self.enable(doc_id)
        anonymous = self.app.test_client()
        self.assertNotIn('Descargar fichero', anonymous.get(PUBLIC).get_data(as_text=True))
        self.assertEqual(404, anonymous.get(self.attachment_url(
            doc_id, self.revision(doc_id, 1).id)).status_code)
        self.login(OPERATIVO)
        page = self.html(self.detail(doc_id))
        self.assertIn('Publicada en la página pública', page)
        self.assertIn(PUBLIC, page)
        self.assertNotIn('/publicacion/', page)

    def test_publication_action_requires_csrf_and_is_post_only(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        doc_id = self.seed(category=POLICY)
        self.login()
        before = self.observed(doc_id)
        url = self.publication_url(doc_id)
        self.assertEqual(405, self.client.get(url).status_code)
        self.assertEqual(400, self.client.post(url).status_code)
        self.assertEqual(before, self.observed(doc_id))
        forms = _PostForms()
        forms.feed(self.html(self.detail(doc_id)))
        form, = (form for form in forms.forms if form['action'] == url)
        self.assertTrue(form['fields']['csrf_token'])
        self.assertEqual(302, self.client.post(url, data=form['fields']).status_code)
        self.assertTrue(self.document(doc_id).public_policy)
