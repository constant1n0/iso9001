"""Leadership T1: public browser and MCP contracts, including rejected-write atomicity."""
from datetime import date

from app.extensions import db
from app.models import RoleEnum, RolResponsabilidad
from app.services import people, roles_responsibilities
from app.services.actor import Actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes
from mcp_support import ADMIN, AUDITOR, OPERATIVO, McpDbCase, mcp_actor

FORM = dict(date='2020-01-02', person_id='1', subclause='5.1.1 a',
            description='Leadership minutes', reference='Minutes L-1')
PAYLOAD = dict(date='2020-01-02', person_id=1, subclause='5.1.1 a',
               description='Leadership minutes', reference='Minutes L-1')


class LeadershipScreens(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.seed_with(roles_responsibilities, {'rol': 'Director'})
        self.seed_with(people, {'nombre': 'Leader', 'rol_ids': [1]})
        self.login(RoleEnum.ADMINISTRADOR)

    def state(self):
        with self.app.app_context():
            return hashes()

    def flag(self):
        response = self.client.post('/roles/1/editar', data={
            'rol': 'Director', 'alta_direccion': 'y', 'lista_responsabilidades': 'Lead',
            'lista_autoridades': 'Decide', 'compromiso_calidad': 'y'})
        self.assertEqual(302, response.status_code)

    def create(self, **changes):
        self.flag()
        response = self.client.post('/liderazgo/nueva', data=FORM | changes)
        self.assertEqual(302, response.status_code, response.get_data(as_text=True))
        return response

    def test_person_filter_keeps_former_top_management_and_never_broadens(self):
        self.create()
        self.seed_with(people, {'nombre': 'Other leader', 'rol_ids': [1]})
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=FORM | {'person_id': '2'}).status_code)
        with self.app.app_context():
            people.update(db.session, Actor(1, 'probe', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba"), 1,
                          {'activo': False, 'rol_ids': []})
            db.session.commit()
        before = self.state()
        page = self.client.get('/liderazgo/?person_id=1').get_data(as_text=True)
        self.assertIn('<option value="1" selected>Leader</option>', page)
        self.assertEqual(1, page.count('class="list__item"'))
        self.assertIn('· Leader ·', page)
        page = self.client.get('/liderazgo/?person_id=999').get_data(as_text=True)
        self.assertEqual(0, page.count('class="list__item"'))
        self.assertEqual(2, self.client.get('/liderazgo/').get_data(as_text=True).count('class="list__item"'))
        self.assertEqual(before, self.state())

    def test_flag_default_edit_and_previous_role_fields(self):
        self.assertIs(False, getattr(self.fetch(RolResponsabilidad, 1), 'alta_direccion', None))
        self.assertIn('Alta dirección', self.client.get('/roles/1/editar').get_data(as_text=True))
        self.flag()
        role = self.fetch(RolResponsabilidad, 1)
        self.assertTrue(role.alta_direccion)
        with self.app.app_context():
            items = roles_responsibilities.items_of(db.session, 1)
        self.assertEqual(('Director', ['Lead'], ['Decide'], True),
                         (role.rol, items['lista_responsabilidades'], items['lista_autoridades'],
                          role.compromiso_calidad))
        self.assertEqual(302, self.client.post('/roles/1/editar', data={'rol': 'Renamed'}).status_code)
        self.assertFalse(self.fetch(RolResponsabilidad, 1).alta_direccion)

    def test_top_management_active_people_only(self):
        self.flag()
        self.seed_with(people, {'nombre': 'Inactive', 'activo': False, 'rol_ids': [1]})
        self.seed_with(people, {'nombre': 'Not management'})
        response = self.client.get('/liderazgo/alta-direccion')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn('Leader', html)
        self.assertIn('Director', html)
        self.assertNotIn('Inactive', html)
        self.assertNotIn('Not management', html)

    def test_future_date_rejected_without_writes(self):
        self.flag()
        before = self.state()
        response = self.client.post('/liderazgo/nueva', data=FORM | {'date': '2999-01-01'})
        self.assertEqual(200, response.status_code)
        self.assertIn('La fecha de evidencia no puede ser futura.', response.get_data(as_text=True))
        self.assertEqual(before, self.state())

    def test_non_management_and_inactive_people_rejected(self):
        for flagged, active in ((False, True), (True, False)):
            if flagged:
                self.flag()
            with self.app.app_context():
                people.update(db.session, self.actor(), 1, {'activo': active})
                db.session.commit()
            before = self.state()
            response = self.client.post('/liderazgo/nueva', data=FORM)
            self.assertEqual(200, response.status_code)
            self.assertNotIn('Evidencia registrada.', response.get_data(as_text=True))
            self.assertEqual(before, self.state())

    @staticmethod
    def actor():
        from app.services.actor import Actor
        return Actor(1, 'fixture', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")

    def test_invalid_subclause_and_blank_description_rejected(self):
        self.flag()
        for changes in ({'subclause': '5.1.1 k'}, {'subclause': '5.1.2 d'}, {'description': ' '}):
            before = self.state()
            response = self.client.post('/liderazgo/nueva', data=FORM | changes)
            self.assertEqual(200, response.status_code)
            self.assertEqual(before, self.state())

    def test_web_insertion_only_and_frozen_after_role_change(self):
        response = self.create()
        self.assertTrue(response.location.endswith('/liderazgo/1'))
        before = self.state()
        for path in ('/liderazgo/1/editar', '/liderazgo/1/eliminar'):
            self.assertEqual(404, self.client.post(path, data=FORM).status_code)
            self.assertEqual(before, self.state())
        self.client.post('/roles/1/editar', data={'rol': 'Former director'})
        html = self.client.get('/liderazgo/1').get_data(as_text=True)
        for text in ('Leadership minutes', 'Minutes L-1', 'Leader', '5.1.1 a'):
            self.assertIn(text, html)

    def test_annulment_requires_admin_reason_and_cannot_change(self):
        self.create()
        before = self.state()
        self.login(RoleEnum.AUDITOR)
        denied = self.client.post('/liderazgo/1/anular', data={'reason': 'Wrong'})
        self.assertEqual(302, denied.status_code)
        self.assertTrue(denied.location.endswith('/dashboard/'))
        self.assertEqual(before, self.state())
        self.login(RoleEnum.ADMINISTRADOR)
        empty = self.client.post('/liderazgo/1/anular', data={'reason': ' '})
        self.assertEqual(200, empty.status_code)
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/liderazgo/1/anular', data={'reason': 'Duplicate'}).status_code)
        before = self.state()
        self.assertEqual(200, self.client.post('/liderazgo/1/anular', data={'reason': 'Changed'}).status_code)
        self.assertEqual(before, self.state())
        for path in ('/liderazgo/', '/liderazgo/1'):
            html = self.client.get(path).get_data(as_text=True)
            self.assertIn('Anulada', html)
            self.assertIn('Leadership minutes', html)
        self.assertIn('Duplicate', self.client.get('/liderazgo/1').get_data(as_text=True))
        self.assertEqual(['create', 'create', 'update', 'create', 'create'], self.actions())

    def test_coverage_counts_latest_non_annulled_and_all_fourteen_items(self):
        self.create()
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=FORM | {
            'description': 'Latest evidence', 'date': '2020-01-03'}).status_code)
        response = self.client.get('/liderazgo/cobertura')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        # The culture item has no letter: the page shows its wording instead of the stored code.
        for clause in ([f'5.1.1 {c}' for c in 'abcdefghij'] +
                       ['Promover la cultura de la calidad y el comportamiento ético'] +
                       [f'5.1.2 {c}' for c in 'abc']):
            self.assertIn(clause, html)
        self.assertIn('Latest evidence', html)
        self.assertIn('data-count="2"', html)
        self.client.post('/liderazgo/2/anular', data={'reason': 'Duplicate'})
        html = self.client.get('/liderazgo/cobertura').get_data(as_text=True)
        self.assertIn('Leadership minutes', html)
        self.assertNotIn('Latest evidence', html)
        self.assertIn('data-count="1"', html)

    def test_web_citations_and_reference_roundtrip_without_exposing_restricted_reviews(self):
        from app.services import management_reviews, quality_objectives, communication, communication_log
        self.flag()
        self.seed_with(management_reviews.reviews, {'fecha': date(2020, 1, 2),
            'periodo_desde': date(2020, 1, 1), 'periodo_hasta': date(2020, 1, 2)})
        self.seed_with(quality_objectives.objectives, {'titulo': 'Quality target', 'indicador': '%',
            'meta': 95, 'sentido': 'mayor_igual', 'responsable_id': 1, 'fecha_inicio': date(2020, 1, 1),
            'fecha_limite': date(2020, 12, 31), 'frecuencia': 'mensual'})
        self.seed_with(communication.items, {'title': 'Results', 'content': 'Explain', 'scope': 'ambas',
            'channel': 'correo', 'owner_id': 1, 'frequency': 'Monthly',
            'next_date': date(2020, 1, 2), 'audience_text': 'Staff'})
        with self.app.app_context():
            communication_log.items.create(db.session, self.actor(), {'plan_id': 1, 'date': date(2020, 1, 2),
                'communicator_id': 1, 'channel': 'correo', 'evidence': 'Email',
                'next_date': date(2020, 2, 1)}, today=date(2020, 1, 2))
            db.session.commit()
        before = self.state()
        for key in ('review_ids', 'communication_ids', 'objective_ids'):
            response = self.client.post('/liderazgo/nueva', data=FORM | {key: ['999']})
            self.assertEqual(200, response.status_code)
            self.assertIn('no es una opción válida para este campo.', response.get_data(as_text=True))
            self.assertEqual(before, self.state())
        result = self.client.post('/liderazgo/nueva', data=FORM | {
            'review_ids': ['1'], 'communication_ids': ['1'], 'objective_ids': ['1']})
        self.assertEqual(302, result.status_code)
        html = self.client.get('/liderazgo/1').get_data(as_text=True)
        for url in ('/revisiones-direccion/1', '/comunicaciones/registro/1', '/objetivos-calidad/1'):
            self.assertIn('href="' + url + '"', html)
        self.login(RoleEnum.OPERATIVO)
        html = self.client.get('/liderazgo/1').get_data(as_text=True)
        self.assertNotIn('href="/revisiones-direccion/1"', html)
        self.assertIn('Revisión #1', html)

    def test_permissions_and_existing_register_grants_preserved(self):
        self.flag()
        self.login(RoleEnum.OPERATIVO)
        self.assertEqual(200, self.client.get('/liderazgo/').status_code)
        before = self.state()
        for path, data in (('/liderazgo/nueva', FORM), ('/roles/1/editar', {'rol': 'Forbidden'})):
            denied = self.client.post(path, data=data)
            self.assertEqual(302, denied.status_code)  # existing helper redirects, not HTTP 403
            self.assertTrue(denied.location.endswith('/dashboard/'))
            self.assertEqual(before, self.state())
        self.login(RoleEnum.AUDITOR)
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=FORM).status_code)
        self.app.config['WTF_CSRF_ENABLED'] = True
        before = self.state()
        self.assertEqual(400, self.client.post('/liderazgo/nueva', data=FORM).status_code)
        self.assertEqual(before, self.state())


class LeadershipMcp(McpDbCase):
    async def prepare(self):
        await self.call(mcp_actor(), 'qms_create', {'module': 'roles_responsabilidades',
            'data': {'rol': 'Director', 'alta_direccion': True}})
        await self.call(mcp_actor(), 'qms_create', {'module': 'personas',
            'data': {'nombre': 'Leader', 'rol_ids': [1]}})

    async def test_role_flag_rejects_non_booleans_without_changing_existing_fields(self):
        await self.prepare()
        for value in (None, 'true', 1):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_update', {
                'module': 'roles_responsabilidades', 'id': 1,
                'data': {'alta_direccion': value, 'rol': 'Must not change'}})
            self.assertTrue(result.is_error)
            self.assertIn('alta_direccion', result.content[0].text)
            self.assertEqual(before, hashes())

    async def test_inactive_or_unflagged_person_rejected_via_mcp_and_empty_citations_allowed(self):
        await self.prepare()
        for module, data in (('roles_responsabilidades', {'alta_direccion': False}),
                              ('personas', {'activo': False})):
            changed = await self.call(mcp_actor(), 'qms_update', {'module': module, 'id': 1, 'data': data})
            self.assertFalse(changed.is_error)
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
            self.assertTrue(result.is_error)
            self.assertIn('La persona debe estar activa y desempeñar un rol de alta dirección.', result.content[0].text)
            self.assertEqual(before, hashes())
            restored = await self.call(mcp_actor(), 'qms_update', {'module': module, 'id': 1,
                'data': {key: not value for key, value in data.items()}})
            self.assertFalse(restored.is_error)
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence',
            'data': PAYLOAD | {'review_ids': [], 'communication_ids': [], 'objective_ids': []}})
        self.assertFalse(result.is_error)
        self.assertIsNone(result.structured_content['annulment'])
        self.assertFalse(result.structured_content['annulled'])

    async def test_all_subclauses_and_today_boundary_allow_repeats_and_backdates(self):
        from app.audit_notifications import local_today
        await self.prepare()
        clauses = ([f'5.1.1 {letter}' for letter in 'abcdefghij'] + ['5.1.1 cultura']
                   + [f'5.1.2 {letter}' for letter in 'abc'])
        for clause in clauses:
            result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence',
                'data': PAYLOAD | {'date': local_today().isoformat(), 'subclause': clause}})
            self.assertFalse(result.is_error)
            self.assertEqual(clause, result.structured_content['subclause'])
        for _ in range(2):
            result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
            self.assertFalse(result.is_error)
        listed = await self.call(mcp_actor(), 'qms_list', {'module': 'leadership_evidence',
            'filters': {'subclause': '5.1.1 a', 'person_id': 1}})
        self.assertFalse(listed.is_error)
        self.assertEqual(3, listed.structured_content['total'])

    async def test_roles_mcp_flag_and_previous_fields(self):
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'roles_responsabilidades',
            'data': {'rol': 'Director', 'lista_responsabilidades': ['Lead']}})
        self.assertFalse(result.is_error)
        self.assertIs(False, result.structured_content.get('alta_direccion'))
        changed = await self.call(mcp_actor(), 'qms_update', {'module': 'roles_responsabilidades',
            'id': 1, 'data': {'alta_direccion': True, 'lista_autoridades': ['Decide']}})
        self.assertFalse(changed.is_error)
        self.assertEqual(('Director', ['Lead'], ['Decide'], True), tuple(changed.structured_content[k]
            for k in ('rol', 'lista_responsabilidades', 'lista_autoridades', 'alta_direccion')))

    async def test_mcp_create_list_immutability_permissions_and_unknown_filters(self):
        await self.prepare()
        for who in (mcp_actor(OPERATIVO), mcp_actor(AUDITOR, scopes=('read',))):
            before = hashes()
            denied = await self.call(who, 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
            self.assertTrue(denied.is_error)
            self.assertEqual(before, hashes())
        result = await self.call(mcp_actor(AUDITOR), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
        self.assertFalse(result.is_error, result.content)
        before = hashes()
        for data in ({'description': 'Changed'}, {'reason': 'Annul'}, {'annulled': True}):
            refused = await self.call(mcp_actor(), 'qms_update', {'module': 'leadership_evidence', 'id': 1, 'data': data})
            self.assertTrue(refused.is_error)
            self.assertEqual(before, hashes())
        result = await self.call(mcp_actor(OPERATIVO), 'qms_list', {'module': 'leadership_evidence',
            'filters': {'subclause': 'unknown'}})
        self.assertFalse(result.is_error)
        self.assertEqual(1, result.structured_content['total'])
        for person_id in (999, 2**40):
            result = await self.call(mcp_actor(OPERATIVO), 'qms_list', {'module': 'leadership_evidence',
                'filters': {'person_id': person_id}})
            self.assertFalse(result.is_error)
            self.assertEqual(0, result.structured_content['total'])
        self.assertEqual(before, hashes())

    async def test_citations_any_number_roundtrip_and_rejection_atomicity(self):
        await self.prepare()
        for slug in ('revisiones_direccion', 'objetivos_calidad', 'communication_log'):
            self.seed(slug)
        self.seed('revisiones_direccion')
        data = PAYLOAD | {'review_ids': [2, 1, 1], 'communication_ids': [1], 'objective_ids': [1]}
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': data})
        self.assertFalse(result.is_error, result.content)
        for key, ids in (('review_ids', [1, 2]), ('communication_ids', [1]), ('objective_ids', [1])):
            self.assertEqual(ids, result.structured_content[key])
            before = hashes()
            refused = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence',
                'data': PAYLOAD | {key: [999]}})
            self.assertTrue(refused.is_error)
            self.assertIn('identificadores desconocidos', refused.content[0].text)
            self.assertEqual(before, hashes())

    async def test_mcp_validation_and_no_annul_tool(self):
        await self.prepare()
        for change, message in (({'date': '2999-01-01'}, 'no puede ser futura'),
                                ({'person_id': 999}, 'persona'),
                                ({'subclause': '5.1.2 d'}, 'apartado'),
                                ({'description': ' '}, 'description'),
                                ({'review_ids': '1'}, 'lista de identificadores')):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD | change})
            self.assertTrue(result.is_error)
            self.assertIn(message, result.content[0].text)
            self.assertEqual(before, hashes())
        tools = {t.name for t in await self.list_tools()}
        self.assertFalse(any('annul' in name or 'leadership' in name for name in tools))
