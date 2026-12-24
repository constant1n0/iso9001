"""Policy dissemination reuses immutable 7.4 evidence and actual 4.2 recipients."""
from datetime import date, timedelta
import unittest

from sqlalchemy.exc import IntegrityError

from test_nonconformity_service import ServiceBase
from register_routes import RegisterRoutesBase
from mcp_support import McpDbCase, mcp_actor
from test_communication_independent import hashes
from app.extensions import db
from app.models import CommunicationLog, DocumentRevision, RoleEnum
from app.services import communication, communication_log, document_revisions, documents, people, stakeholders
from app.services.actor import Actor
from app.services.errors import Conflict, ValidationError

ADMIN = Actor(None, 'recorder', RoleEnum.ADMINISTRADOR, 'cli', reason="Motivo de prueba")
DAY = date(2020, 1, 2)
PLAN = dict(title='política de la calidad', content='Disseminate the policy', scope='externa',
            channel='correo', owner_id=1, frequency='On revision', next_date=date(2099, 1, 1),
            audience_text='External interested parties')
LOG = dict(plan_id=1, date=DAY, communicator_id=1, channel='correo',
           evidence='Email POLICY-1', next_date=date(2020, 2, 1))
UNKNOWN = 'El campo «policy_revision_id» no corresponde a ninguna revisión.'
CATEGORY = 'La revisión citada debe pertenecer a una política de calidad (POLITICA_CALIDAD).'
NOT_IN_FORCE = 'La revisión citada no estaba vigente en la fecha de comunicación.'


def fixture():
    people.create(db.session, ADMIN, {'nombre': 'Author'})
    people.create(db.session, ADMIN, {'nombre': 'Approver'})
    communication.items.create(db.session, ADMIN, PLAN)
    stakeholders.create(db.session, ADMIN, {'nombre': 'External council', 'tipo': 'externa'})
    stakeholders.create(db.session, ADMIN, {'nombre': 'Not a recipient'})
    document = documents.create(db.session, ADMIN, dict(title='Policy', code='POL-1',
        category='POLITICA_CALIDAD', owner_id=1, author_id=1, content='Quality commitment',
        change_summary='First issue'))
    revision = document_revisions.list_(db.session, ADMIN, document.id)[0]
    document_revisions.submit(db.session, ADMIN, revision.id)
    document_revisions.approve(db.session, ADMIN, revision.id, approver_id=2, today=DAY)
    document_revisions.publish(db.session, ADMIN, revision.id, today=DAY)
    db.session.commit()
    return document.id, revision.id


class PolicyDisseminationServiceTests(ServiceBase):
    def setUp(self):
        super().setUp()
        self.document_id, self.revision_id = fixture()
        db.session.execute(db.text('PRAGMA foreign_keys=ON'))
        db.session.commit()

    def reject(self, changes, message):
        before = hashes()
        with self.assertRaises(ValidationError) as caught:
            communication_log.items.create(db.session, ADMIN, LOG | changes, today=DAY)
        self.assertEqual(message, caught.exception.message)
        db.session.commit()
        self.assertEqual(before, hashes())

    def record(self, **changes):
        row = communication_log.items.create(db.session, ADMIN,
            LOG | {'policy_revision_id': self.revision_id, 'stakeholder_ids': [1]} | changes,
            today=DAY)
        db.session.commit()
        return communication_log.items.get(db.session, ADMIN, row.id)

    def test_exact_revision_actual_recipients_and_audit_are_retained(self):
        row = self.record(stakeholder_ids=[2, 1, 2])
        self.assertEqual(self.revision_id, row.policy_revision_id)
        self.assertEqual([1, 2], row.stakeholder_ids)
        self.assertEqual(['External council', 'Not a recipient'], [p.nombre for p in row.stakeholders])
        creation = self.audit_rows()[-1]
        self.assertEqual(('communication_log', 'create'), (creation.entity_type, creation.action))
        self.assertEqual([1, 2], creation.after['stakeholder_ids'])
        self.assertEqual(self.revision_id, creation.after['policy_revision_id'])
        communication.items.update(db.session, ADMIN, 1, {'stakeholder_ids': [2]})
        db.session.commit()
        self.assertEqual([1, 2], communication_log.items.get(db.session, ADMIN, row.id).stakeholder_ids)
        before = hashes()
        for operation in (lambda: communication_log.items.update(db.session, ADMIN, row.id,
                              {'stakeholder_ids': [], 'policy_revision_id': None}, today=DAY),
                          lambda: communication_log.items.delete(db.session, ADMIN, row.id)):
            with self.assertRaisesRegex(ValidationError, communication_log.IMMUTABLE):
                operation()
            db.session.commit()
            self.assertEqual(before, hashes())

    def test_invalid_revision_ids_and_categories_are_atomic(self):
        for value in (999, -1, 10**100):
            self.reject({'policy_revision_id': value}, UNKNOWN)
        for value in (True, '1'):
            self.reject({'policy_revision_id': value},
                        'El campo «policy_revision_id» debe ser un número entero.')
        other = documents.create(db.session, ADMIN, dict(title='Other', code='OTHER',
            category='OTRO', owner_id=1, author_id=1, content='Other text'))
        revision = document_revisions.list_(db.session, ADMIN, other.id)[0]
        db.session.commit()
        self.reject({'policy_revision_id': revision.id}, CATEGORY)

    def test_pending_revisions_and_dates_outside_effective_interval_are_atomic(self):
        draft = document_revisions.start_draft(db.session, ADMIN, self.document_id,
                                               {'author_id': 1, 'change_summary': 'Next'})
        db.session.commit()
        for transition in ('draft', 'submit', 'approve'):
            if transition == 'submit':
                document_revisions.submit(db.session, ADMIN, draft.id)
            elif transition == 'approve':
                document_revisions.approve(db.session, ADMIN, draft.id, approver_id=2, today=DAY)
            db.session.commit()
            self.reject({'policy_revision_id': draft.id}, NOT_IN_FORCE)
        self.reject({'policy_revision_id': self.revision_id, 'date': DAY - timedelta(days=1)}, NOT_IN_FORCE)
        document_revisions.publish(db.session, ADMIN, draft.id, today=DAY)
        db.session.commit()
        self.reject({'policy_revision_id': self.revision_id}, NOT_IN_FORCE)
        self.assertEqual(draft.id, self.record(policy_revision_id=draft.id).policy_revision_id)

    def test_obsolete_revision_valid_before_but_not_on_supersession_or_withdrawal(self):
        document_revisions.withdraw(db.session, ADMIN, self.document_id, 'Replaced',
                                   today=DAY + timedelta(days=1))
        db.session.commit()
        self.assertEqual(self.revision_id, self.record().policy_revision_id)
        before = hashes()
        with self.assertRaisesRegex(ValidationError, NOT_IN_FORCE):
            communication_log.items.create(db.session, ADMIN,
                LOG | {'policy_revision_id': self.revision_id, 'date': DAY + timedelta(days=1)},
                today=DAY + timedelta(days=1))
        db.session.commit()
        self.assertEqual(before, hashes())

    def test_stakeholders_use_plan_validation_without_inheriting_plan_audience(self):
        for value in ('1', [True], [1, '2'], None):
            self.reject({'stakeholder_ids': value},
                        'El campo «stakeholder_ids» debe ser una lista de identificadores.')
        for value in ([999], [10**100], [-1]):
            self.reject({'stakeholder_ids': value}, 'El campo «stakeholder_ids» contiene '
                        f'identificadores desconocidos: {value[0]}.')
        communication.items.update(db.session, ADMIN, 1, {'stakeholder_ids': [2]})
        db.session.commit()
        self.assertEqual([1], self.record().stakeholder_ids)

    def test_cited_party_and_document_category_deletion_guards_are_atomic(self):
        self.record()
        before = hashes()
        with self.assertRaisesRegex(Conflict, 'No se puede eliminar una parte interesada citada en una comunicación registrada.'):
            stakeholders.delete(db.session, ADMIN, 1)
        db.session.commit()
        self.assertEqual(before, hashes())
        with self.assertRaisesRegex(ValidationError, 'Una política citada en comunicaciones registradas no puede cambiar de categoría.'):
            documents.update(db.session, ADMIN, self.document_id, {'category': 'OTRO'})
        db.session.commit()
        self.assertEqual(before, hashes())
        stakeholders.delete(db.session, ADMIN, 2)
        db.session.commit()
        self.assertEqual(['External council'], [p.nombre for p in stakeholders.list_(db.session, ADMIN)])

    def test_database_restricts_revision_and_party_deletion(self):
        row = self.record()
        from app.models import ParteInteresada
        for table, column, value in ((DocumentRevision.__table__, DocumentRevision.id, self.revision_id),
                                    (ParteInteresada.__table__, ParteInteresada.id_interesado, 1)):
            with self.subTest(table=table.name), self.assertRaises(IntegrityError):
                with db.session.begin_nested():
                    db.session.execute(table.delete().where(column == value))
        self.assertEqual([1], communication_log.items.get(db.session, ADMIN, row.id).stakeholder_ids)

    def test_cited_draft_discard_guard_defends_legacy_data_without_audit_mutation(self):
        draft = document_revisions.start_draft(db.session, ADMIN, self.document_id,
                                               {'author_id': 1, 'change_summary': 'Next'})
        db.session.commit()
        # Legacy/external corruption must not silently erase a restrictive citation.
        db.session.execute(CommunicationLog.__table__.insert().values(
            **LOG, policy_revision_id=draft.id))
        db.session.commit()
        before = hashes()
        with self.assertRaisesRegex(Conflict, 'No se puede descartar una revisión citada en una comunicación registrada.'):
            document_revisions.discard_draft(db.session, ADMIN, draft.id)
        db.session.commit()
        self.assertEqual(before, hashes())

    def test_legacy_create_filters_and_plan_audience_preserved(self):
        communication.items.update(db.session, ADMIN, 1, {'stakeholder_ids': [1, 1]})
        db.session.commit()
        row = communication_log.items.create(db.session, ADMIN, LOG, today=DAY)
        db.session.commit()
        self.assertIsNone(row.policy_revision_id)
        self.assertEqual([], row.stakeholder_ids)
        self.assertEqual([1], communication.items.get(db.session, ADMIN, 1).stakeholder_ids)
        self.assertEqual(([row], 1), communication_log.items.list_page(db.session, ADMIN,
            plan_id=1, communicator_id=1, date_from=DAY, date_to=DAY))
        self.assertEqual([], communication_log.items.list_(db.session, ADMIN, plan_id=999))


class PolicyDisseminationScreensTests(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        with self.app.app_context():
            self.document_id, self.revision_id = fixture()
        self.login(RoleEnum.ADMINISTRADOR)
        self.form = {key: value.isoformat() if isinstance(value, date) else str(value)
                     for key, value in LOG.items() if key != 'plan_id'}

    def state(self):
        with self.app.app_context():
            return hashes()

    def test_web_form_and_three_linked_displays(self):
        response = self.client.get('/comunicaciones/1/registrar')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        for text in ('policy_revision_id', 'stakeholder_ids', 'POL-1', 'External council'):
            self.assertIn(text, html)
        response = self.client.post('/comunicaciones/1/registrar', data=self.form |
            {'policy_revision_id': str(self.revision_id), 'stakeholder_ids': ['1']})
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.endswith('/comunicaciones/1'))
        for path in (f'/documents/{self.document_id}', '/partes_interesadas/1', '/comunicaciones/registro/1'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(200, response.status_code)
                html = response.get_data(as_text=True)
                for text in ('02/01/2020', 'correo', 'External council', '/comunicaciones/registro/1'):
                    self.assertIn(text, html)
        self.assertNotIn('/comunicaciones/registro/1',
                         self.client.get('/partes_interesadas/2').get_data(as_text=True))
        html = self.client.get('/comunicaciones/registro/1').get_data(as_text=True)
        for text in ('POL-1', 'Revisión 1', '/partes_interesadas/1', 'Email POLICY-1'):
            self.assertIn(text, html)
        self.assertEqual(302, self.app.test_client().get('/comunicaciones/registro/1').status_code)

    def test_received_disseminations_require_both_citation_and_actual_recipient(self):
        for changes in ({'stakeholder_ids': ['1'], 'evidence': 'Ordinary communication'},
                        {'policy_revision_id': str(self.revision_id),
                         'evidence': 'Unaddressed dissemination'}):
            self.assertEqual(302, self.client.post('/comunicaciones/1/registrar',
                data=self.form | changes).status_code)
        html = self.client.get('/partes_interesadas/1').get_data(as_text=True)
        self.assertNotIn('Ordinary communication', html)
        self.assertNotIn('Unaddressed dissemination', html)
        html = self.client.get(f'/documents/{self.document_id}').get_data(as_text=True)
        self.assertNotIn('Ordinary communication', html)
        self.assertIn('Unaddressed dissemination', html)

    def test_document_and_party_keep_historical_revision_dissemination_for_all_roles(self):
        self.assertEqual(302, self.client.post('/comunicaciones/1/registrar', data=self.form |
            {'policy_revision_id': str(self.revision_id), 'stakeholder_ids': ['1']}).status_code)
        with self.app.app_context():
            draft = document_revisions.start_draft(db.session, ADMIN, self.document_id,
                {'author_id': 1, 'change_summary': 'Replacement'})
            document_revisions.submit(db.session, ADMIN, draft.id)
            document_revisions.approve(db.session, ADMIN, draft.id, approver_id=2, today=DAY)
            document_revisions.publish(db.session, ADMIN, draft.id, today=DAY + timedelta(days=1))
            db.session.commit()
        before = self.state()
        for role in RoleEnum:
            self.login(role)
            for path in (f'/documents/{self.document_id}', '/partes_interesadas/1', '/comunicaciones/registro/1'):
                response = self.client.get(path)
                self.assertEqual(200, response.status_code)
                self.assertIn('Email POLICY-1', response.get_data(as_text=True))
                self.assertIn('Revisión 1', response.get_data(as_text=True))
        self.assertEqual(before, self.state())

    def test_rejected_web_fields_leave_data_and_audit_unchanged(self):
        before = self.state()
        for changes, message in (({'stakeholder_ids': ['999']}, 'no es una opción válida para este campo.'),
                                  ({'policy_revision_id': '999'}, 'Opción inválida.'),
                                  ({'policy_revision_id': str(self.revision_id), 'date': '2020-01-01'}, NOT_IN_FORCE)):
            response = self.client.post('/comunicaciones/1/registrar', data=self.form | changes)
            self.assertEqual(200, response.status_code)
            self.assertIn(message, response.get_data(as_text=True))
            self.assertEqual(before, self.state())

    def test_legacy_form_plan_and_filtered_history_preserved(self):
        self.assertEqual(302, self.client.post('/comunicaciones/1/registrar', data=self.form).status_code)
        for path in ('/comunicaciones/1', '/comunicaciones/registro?plan_id=1&date_from=2020-01-02&date_to=2020-01-02'):
            response = self.client.get(path)
            self.assertEqual(200, response.status_code)
            self.assertIn('Email POLICY-1', response.get_data(as_text=True))
        html = self.client.get('/comunicaciones/registro?plan_id=999').get_data(as_text=True)
        self.assertNotIn('Email POLICY-1', html)


class PolicyDisseminationMcpTests(McpDbCase):
    async def test_create_get_list_and_rejections_share_service_validation(self):
        _, revision_id = fixture()
        payload = LOG | {'date': DAY.isoformat(), 'next_date': '2020-02-01',
                         'policy_revision_id': revision_id, 'stakeholder_ids': [1]}
        for changes, message in (({'policy_revision_id': 999}, UNKNOWN),
                                  ({'stakeholder_ids': [999]}, 'El campo «stakeholder_ids» contiene identificadores desconocidos: 999.'),
                                  ({'date': '2020-01-01'}, NOT_IN_FORCE)):
            before = hashes()
            rejected = await self.call(mcp_actor(), 'qms_create',
                {'module': 'communication_log', 'data': payload | changes})
            self.assertTrue(rejected.is_error)
            self.assertEqual('Error executing tool qms_create: ' + message, rejected.content[0].text)
            self.assertEqual(before, hashes())
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'communication_log', 'data': payload})
        self.assertFalse(result.is_error, result.content)
        row = result.structured_content
        self.assertEqual((revision_id, [1]), (row['policy_revision_id'], row['stakeholder_ids']))
        got = await self.call(mcp_actor(), 'qms_get', {'module': 'communication_log', 'id': row['id']})
        for key in row:
            expected, actual = row[key], got.structured_content[key]
            if key in ('created_at', 'updated_at'):
                expected, actual = expected.removesuffix('+00:00'), actual.removesuffix('+00:00')
            self.assertEqual(expected, actual, key)
        listed = await self.call(mcp_actor(), 'qms_list', {'module': 'communication_log', 'filters': {'plan_id': 1}})
        self.assertEqual(1, listed.structured_content['total'])

    async def test_legacy_mcp_create_and_filters_preserved(self):
        fixture()
        payload = LOG | {'date': DAY.isoformat(), 'next_date': '2020-02-01'}
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'communication_log', 'data': payload})
        self.assertFalse(result.is_error, result.content)
        self.assertEqual('Email POLICY-1', result.structured_content['evidence'])
        result = await self.call(mcp_actor(), 'qms_list', {'module': 'communication_log',
            'filters': {'plan_id': 1, 'communicator_id': 1, 'date_from': '2020-01-02', 'date_to': '2020-01-02'}})
        self.assertEqual(1, result.structured_content['total'])
