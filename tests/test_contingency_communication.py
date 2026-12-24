"""8.2.1 e: communication plans can be marked as contingency plans.

The mark «Plan de contingencia» is an optional boolean of a communication plan. It
is set and cleared wherever the plan's other fields change (web and MCP), the list
filters on it (web and MCP), the plan page shows it, and existing plans start
unmarked. A rejected write leaves nothing stored or changed.
"""
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes

from app.extensions import db
from app.models import CommunicationPlan, RoleEnum
from app.services import communication, people
from app.services.actor import Actor
from app.services.errors import ValidationError

MARK = '<span class="badge">Plan de contingencia</span>'
FORM = dict(title='Aviso de incidencia', content='Informar a los clientes', scope='externa',
            channel='correo', owner_id='1', frequency='Al ocurrir', next_date='2030-01-01',
            audience_text='Clientes afectados')
PLAN = {'title': 'Aviso de incidencia', 'content': 'Informar a los clientes', 'scope': 'externa',
        'channel': 'correo', 'owner_id': 1, 'frequency': 'Al ocurrir',
        'next_date': date(2030, 1, 1), 'audience_text': 'Clientes afectados'}
ADMIN = Actor(1, 'admin', RoleEnum.ADMINISTRADOR, 'system', reason="Motivo de prueba")
BAD_TYPE = 'El campo «contingency» debe ser verdadero o falso.'


class ContingencyWeb(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.seed_with(people, {'nombre': 'Owner'})
        self.login(RoleEnum.ADMINISTRADOR)

    def stored(self, plan_id=1):
        return self.fetch(CommunicationPlan, plan_id).contingency

    def create(self, **extra):
        response = self.client.post('/comunicaciones/nuevo', data=FORM | extra)
        self.assertEqual(302, response.status_code)

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code)
        return response.get_data(as_text=True)

    def test_a_plan_is_created_marked_and_its_page_shows_the_mark(self):
        self.create(contingency='y')
        self.assertIs(True, self.stored())
        self.assertIn(MARK, self.page('/comunicaciones/1'))

    def test_a_plan_created_without_the_mark_is_unmarked_and_shows_no_mark(self):
        self.create()
        self.assertIs(False, self.stored())
        self.assertNotIn(MARK, self.page('/comunicaciones/1'))

    def test_the_form_offers_the_mark_and_preselects_a_marked_plan(self):
        self.assertIn('Plan de contingencia', self.page('/comunicaciones/nuevo'))
        self.create(contingency='y')
        self.assertRegex(self.page('/comunicaciones/1/editar'),
                         r'<input checked id="contingency" name="contingency"')

    def test_a_plan_is_marked_and_unmarked_through_the_edit_form(self):
        self.create()
        seeded = self.actions()
        self.assertEqual(302, self.client.post('/comunicaciones/1/editar',
                                              data=FORM | {'contingency': 'y'}).status_code)
        self.assertIs(True, self.stored())
        self.assertEqual(302, self.client.post('/comunicaciones/1/editar', data=FORM).status_code)
        self.assertIs(False, self.stored())
        self.assertEqual(seeded + ['update', 'update'], self.actions())

    def test_the_list_filters_marked_and_unmarked_plans_and_keeps_the_choice(self):
        self.create(title='Plan ordinario')
        self.create(title='Plan de crisis', contingency='y')
        both = self.page('/comunicaciones/')
        self.assertIn('Plan ordinario', both)
        self.assertIn('Plan de crisis', both)
        marked = self.page('/comunicaciones/?contingency=1')
        self.assertIn('Plan de crisis', marked)
        self.assertNotIn('Plan ordinario', marked)
        self.create(title='Segundo plan de crisis', contingency='y')
        # The pagination links keep the filter.
        self.assertRegex(self.page('/comunicaciones/?contingency=1&per_page=1'),
                         r'href="[^"]*contingency=1[^"]*page=2')
        self.assertRegex(marked, r'<option value="1"\s+selected>')
        unmarked = self.page('/comunicaciones/?contingency=0')
        self.assertIn('Plan ordinario', unmarked)
        self.assertNotIn('Plan de crisis', unmarked)

    def test_the_list_marks_contingency_rows(self):
        self.create(title='Plan ordinario')
        self.assertNotIn(MARK, self.page('/comunicaciones/'))
        self.create(title='Plan de crisis', contingency='y')
        self.assertEqual(1, self.page('/comunicaciones/').count(MARK))

    def test_an_invalid_list_filter_is_refused(self):
        # Like the other invalid filters, it redirects with a message instead of listing.
        self.assertEqual(302, self.client.get('/comunicaciones/?overdue=maybe').status_code)
        self.assertEqual(302, self.client.get('/comunicaciones/?contingency=maybe').status_code)
        refused = self.client.get('/comunicaciones/?contingency=maybe', follow_redirects=True)
        self.assertIn('El filtro de plan de contingencia no es válido.', refused.get_data(as_text=True))

    def test_existing_plans_without_the_field_still_list_filter_and_show(self):
        with self.app.app_context():
            communication.items.create(db.session, ADMIN, PLAN)
            db.session.commit()
        self.assertIs(False, self.stored())
        self.assertIn('Aviso de incidencia', self.page('/comunicaciones/'))
        self.assertIn('Aviso de incidencia', self.page('/comunicaciones/?scope=externa&retired=0'))
        self.assertNotIn('Aviso de incidencia', self.page('/comunicaciones/?contingency=1'))
        self.assertIn('Aviso de incidencia', self.page('/comunicaciones/1'))


class ContingencyService(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.seed_with(people, {'nombre': 'Owner'})

    def test_a_rejected_create_stores_nothing(self):
        with self.app.app_context():
            before = hashes()
            for bad in (None, 1, 'true'):
                with self.assertRaises(ValidationError) as raised:
                    communication.items.create(db.session, ADMIN, PLAN | {'contingency': bad})
                self.assertEqual(BAD_TYPE, str(raised.exception))
                db.session.rollback()
            self.assertEqual(before, hashes())

    def test_a_rejected_update_changes_nothing(self):
        with self.app.app_context():
            communication.items.create(db.session, ADMIN, PLAN | {'contingency': True})
            db.session.commit()
            before = hashes()
            with self.assertRaises(ValidationError) as raised:
                communication.items.update(db.session, ADMIN, 1,
                                           {'contingency': 'no', 'title': 'Must not persist'})
            self.assertEqual(BAD_TYPE, str(raised.exception))
            db.session.rollback()
            self.assertEqual(before, hashes())
            self.assertIs(True, db.session.get(CommunicationPlan, 1).contingency)

    def test_an_unchanged_mark_writes_no_audit_row(self):
        with self.app.app_context():
            communication.items.create(db.session, ADMIN, PLAN | {'contingency': True})
            db.session.commit()
            before = hashes()
            communication.items.update(db.session, ADMIN, 1, {'contingency': True})
            self.assertEqual(before, hashes())

    def test_the_filter_refuses_a_value_that_cannot_be_stored(self):
        with self.app.app_context():
            communication.items.create(db.session, ADMIN, PLAN)
            db.session.commit()
            for bad in (1, 'yes'):
                with self.assertRaises(ValidationError) as raised:
                    communication.items.list_(db.session, ADMIN, contingency=bad)
                self.assertEqual(BAD_TYPE, str(raised.exception))
            # None means no filter, like the other filters.
            self.assertEqual(1, len(communication.items.list_(db.session, ADMIN, contingency=None)))

    def test_the_audit_snapshot_records_the_mark(self):
        from app.models import AuditLog
        with self.app.app_context():
            communication.items.create(db.session, ADMIN, PLAN | {'contingency': True})
            db.session.commit()
            row = AuditLog.query.filter_by(entity_type='communication_plan').one()
            self.assertIs(True, row.after['contingency'])


class ContingencyMcp(McpDbCase):
    async def call_ok(self, tool, args, actor=None):
        result = await self.call(actor or mcp_actor(), tool, args)
        self.assertFalse(result.is_error, result.content)
        return result.structured_content

    async def test_create_and_update_with_the_mark_and_a_list_filter(self):
        self.seed('personas')
        created = await self.call_ok('qms_create', {'module': 'communication', 'data': {
            'title': 'Aviso', 'content': 'Informar', 'scope': 'externa', 'channel': 'correo',
            'owner_id': 1, 'frequency': 'Al ocurrir', 'next_date': '2030-01-01',
            'audience_text': 'Clientes', 'contingency': True}})
        self.assertIs(True, created['contingency'])
        plain = self.seed('communication', title='Ordinario')
        listed = await self.call_ok('qms_list', {'module': 'communication',
                                                 'filters': {'contingency': True}})
        self.assertEqual([created['id']], [row['id'] for row in listed['items']])
        listed = await self.call_ok('qms_list', {'module': 'communication',
                                                 'filters': {'contingency': False}})
        self.assertEqual([plain], [row['id'] for row in listed['items']])
        cleared = await self.call_ok('qms_update', {'module': 'communication', 'id': created['id'],
                                                    'data': {'contingency': False}})
        self.assertIs(False, cleared['contingency'])
        got = await self.call_ok('qms_get', {'module': 'communication', 'id': created['id']})
        self.assertIs(False, got['contingency'])

    async def test_the_module_declares_the_field_and_the_filter(self):
        modules = await self.call_ok('qms_modules', {})
        module = next(m for m in modules['modules'] if m['slug'] == 'communication')
        field = next(f for f in module['fields'] if f['name'] == 'contingency')
        self.assertEqual('boolean', field['type'])
        self.assertFalse(field['required'])
        self.assertIn('contingency', [f['name'] for f in module['filters']])

    async def test_a_wrong_type_is_refused_and_nothing_is_stored(self):
        self.seed('personas')
        plan = self.seed('communication', contingency=True)
        for tool, args, message in (
                ('qms_update', {'module': 'communication', 'id': plan,
                                'data': {'contingency': 'yes', 'title': 'Must not persist'}}, BAD_TYPE),
                ('qms_update', {'module': 'communication', 'id': plan,
                                'data': {'contingency': None}}, BAD_TYPE),
                ('qms_create', {'module': 'communication', 'data': {
                    'title': 'X', 'content': 'Y', 'scope': 'externa', 'channel': 'correo',
                    'owner_id': 1, 'frequency': 'Z', 'next_date': '2030-01-01',
                    'audience_text': 'A', 'contingency': 1}}, BAD_TYPE),
                ('qms_list', {'module': 'communication', 'filters': {'contingency': 'yes'}},
                 'El filtro «contingency» debe ser verdadero o falso.')):
            before = hashes()
            result = await self.call(mcp_actor(), tool, args)
            self.assertTrue(result.is_error)
            self.assertEqual(f'Error executing tool {tool}: {message}', result.content[0].text)
            self.assertEqual(before, hashes())

    async def test_calls_without_the_field_still_work_and_plans_start_unmarked(self):
        self.seed('personas')
        created = await self.call_ok('qms_create', {'module': 'communication', 'data': {
            'title': 'Aviso', 'content': 'Informar', 'scope': 'externa', 'channel': 'correo',
            'owner_id': 1, 'frequency': 'Al ocurrir', 'next_date': '2030-01-01',
            'audience_text': 'Clientes'}})
        self.assertIs(False, created['contingency'])
        updated = await self.call_ok('qms_update', {'module': 'communication', 'id': created['id'],
                                                    'data': {'title': 'Renombrado'}})
        self.assertEqual('Renombrado', updated['title'])
        self.assertIs(False, updated['contingency'])
        listed = await self.call_ok('qms_list', {'module': 'communication',
                                                 'filters': {'scope': 'externa'}})
        self.assertEqual(1, listed['total'])
