"""Quality culture and ethical behaviour (5.1.1 and 7.3): service, web and MCP contracts.

The user chose fixed entries without an invented letter: a fifth awareness
topic and the leadership item stored as ``5.1.1 cultura``.
"""
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes
from test_nonconformity_service import ServiceBase
from app.extensions import db
from app.models import AwarenessSession, LeadershipEvidence, RoleEnum
from app.services import awareness, leadership, people, roles_responsibilities
from app.services.actor import Actor
from app.services.errors import ValidationError

TOPIC_LABEL = 'Cultura de la calidad y comportamiento ético'
ITEM_CODE = '5.1.1 cultura'
ITEM_LABEL = 'Promover la cultura de la calidad y el comportamiento ético'
NEW_MESSAGE = 'Indica al menos un tema de la lista de 7.3.'
CLAUSE_MESSAGE = 'El apartado debe ser 5.1.1 a–j, 5.1.1 cultura o 5.1.2 a–c.'
ADMIN = Actor(None, 'test', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")
SESSION = dict(fecha=date(2026, 11, 29), presenter_id=1, attendee_ids=[1])
EVIDENCE = dict(date=date(2020, 1, 2), person_id=1, subclause='5.1.1 a', description='Minutes')
EVIDENCE_JSON = EVIDENCE | {'date': '2020-01-02'}
OLD_TOPICS = ('topic_a', 'topic_b', 'topic_c', 'topic_d')


def record(code):
    return leadership.create(db.session, ADMIN, EVIDENCE | {'subclause': code}, today=date(2026, 12, 9))


def seed_leader():
    """Person 1: top management, also the presenter and attendee of the sessions."""
    roles_responsibilities.create(db.session, ADMIN, {'rol': 'Director', 'alta_direccion': True})
    people.create(db.session, ADMIN, {'nombre': 'Leader', 'rol_ids': [1]})
    db.session.commit()


class CultureEthicsService(ServiceBase):
    def setUp(self):
        super().setUp()
        seed_leader()

    def test_a_session_with_only_the_new_topic_is_accepted_and_stored(self):
        row = awareness.create(db.session, ADMIN, SESSION | {'topic_culture': True})
        db.session.commit()
        self.assertIs(True, row.topic_culture)
        self.assertEqual([False] * 4, [getattr(row, key) for key in OLD_TOPICS])
        self.assertTrue(db.session.get(AwarenessSession, row.id).topic_culture)
        logged = [r for r in self.audit_rows() if r.entity_type == 'awareness_sessions']
        self.assertIs(True, logged[-1].after['topic_culture'])
        self.assertEqual(TOPIC_LABEL, awareness.TOPICS['topic_culture'])

    def test_the_new_topic_combines_with_the_others_and_defaults_to_false(self):
        combined = awareness.create(db.session, ADMIN, SESSION | {'topic_a': True, 'topic_culture': True})
        plain = awareness.create(db.session, ADMIN, SESSION | {'topic_a': True})
        db.session.commit()
        self.assertEqual((True, True), (combined.topic_a, combined.topic_culture))
        self.assertIs(False, plain.topic_culture)

    def test_the_new_topic_alone_can_be_cleared_only_while_another_remains(self):
        row = awareness.create(db.session, ADMIN, SESSION | {'topic_culture': True})
        db.session.commit()
        before = hashes()
        with self.assertRaises(ValidationError) as caught:
            awareness.update(db.session, ADMIN, row.id, {'topic_culture': False})
        self.assertEqual(NEW_MESSAGE, caught.exception.message)
        db.session.rollback()
        self.assertEqual(before, hashes())
        awareness.update(db.session, ADMIN, row.id, {'topic_culture': False, 'topic_b': True})
        db.session.commit()
        self.assertEqual((False, True), (row.topic_culture, row.topic_b))

    def test_a_session_without_any_topic_is_still_refused_with_the_updated_message(self):
        self.assertEqual(NEW_MESSAGE, awareness.TOPIC_REQUIRED)
        for data in ({}, {'topic_culture': False}, {'topic_a': False, 'topic_culture': False}):
            before = hashes()
            with self.assertRaises(ValidationError) as caught:
                awareness.create(db.session, ADMIN, SESSION | data)
            self.assertEqual(NEW_MESSAGE, caught.exception.message)
            db.session.rollback()
            self.assertEqual(before, hashes())

    def test_sessions_with_the_four_original_topics_behave_as_before(self):
        for key in OLD_TOPICS:
            row = awareness.create(db.session, ADMIN, SESSION | {key: True})
            db.session.commit()
            self.assertEqual([key == name for name in OLD_TOPICS], [getattr(row, n) for n in OLD_TOPICS])
            self.assertIs(False, row.topic_culture)
        row = awareness.update(db.session, ADMIN, row.id, {'evidence': 'Minutes'})
        db.session.commit()
        self.assertEqual(('Minutes', False), (row.evidence, row.topic_culture))

    def test_leadership_accepts_the_new_item_and_lists_filters_and_counts_it(self):
        for code in ('5.1.1 a', ITEM_CODE, ITEM_CODE):
            row = record(code)
        db.session.commit()
        self.assertEqual(ITEM_CODE, row.subclause)
        self.assertEqual(ITEM_LABEL, leadership.clause_label(ITEM_CODE))
        self.assertEqual('5.1.1 a', leadership.clause_label('5.1.1 a'))
        self.assertEqual([ITEM_CODE] * 2, [r.subclause for r in leadership.list_(
            db.session, ADMIN, subclause=ITEM_CODE)])
        coverage = {code: count for code, count, _ in leadership.coverage(db.session, ADMIN)}
        self.assertEqual(14, len(coverage))
        self.assertEqual((1, 2, 0), (coverage['5.1.1 a'], coverage[ITEM_CODE], coverage['5.1.2 a']))
        codes = list(coverage)
        self.assertEqual(['5.1.1 j', ITEM_CODE, '5.1.2 a'], codes[9:12])

    def test_leadership_refuses_unknown_codes_with_the_updated_message(self):
        for code in ('5.1.1 k', '5.1.2 d', '5.1.1 Cultura', '5.1.1 cultur'):
            before = hashes()
            with self.assertRaises(ValidationError) as caught:
                record(code)
            self.assertEqual(CLAUSE_MESSAGE, caught.exception.message)
            db.session.rollback()
            self.assertEqual(before, hashes())
        self.assertEqual(0, db.session.query(LeadershipEvidence).count())

    def test_existing_leadership_codes_behave_as_before(self):
        for code in [f'5.1.1 {c}' for c in 'abcdefghij'] + [f'5.1.2 {c}' for c in 'abc']:
            row = record(code)
            self.assertEqual(code, row.subclause)
        db.session.commit()
        self.assertEqual(1, len(leadership.list_(db.session, ADMIN, subclause='5.1.2 c')))
        self.assertEqual(13, len(leadership.list_(db.session, ADMIN, subclause="unknown")))


class CultureEthicsWeb(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        with self.app.app_context():
            seed_leader()
        self.login(RoleEnum.ADMINISTRADOR)
        self.form = dict(fecha='2026-11-29', presenter_id='1', attendee_ids=['1'],
                         revision_ids=[], evidence='Minutes')

    def test_the_session_form_offers_the_topic_and_saves_it_alone(self):
        page = self.client.get('/sensibilizacion/nueva').get_data(as_text=True)
        self.assertIn('name="topic_culture"', page)
        self.assertIn(TOPIC_LABEL, page)
        self.assertNotIn(f'e) {TOPIC_LABEL}', page)
        response = self.client.post('/sensibilizacion/nueva', data=self.form | {'topic_culture': 'y'})
        self.assertEqual(302, response.status_code)
        with self.app.app_context():
            row = db.session.get(AwarenessSession, 1)
            self.assertEqual((True, False), (row.topic_culture, row.topic_a))
        shown = self.client.get('/sensibilizacion/1').get_data(as_text=True)
        self.assertIn(f'<li>{TOPIC_LABEL}</li>', shown)
        edit = self.client.get('/sensibilizacion/1/editar').get_data(as_text=True)
        self.assertIn('<input checked id="topic_culture" name="topic_culture"', edit)

    def test_a_session_without_topics_is_refused_with_the_updated_message(self):
        with self.app.app_context():
            before = hashes()
        response = self.client.post('/sensibilizacion/nueva', data=self.form)
        self.assertEqual(200, response.status_code)
        self.assertIn(NEW_MESSAGE, response.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual(before, hashes())

    def test_existing_topics_still_save_and_show_without_the_new_one(self):
        self.assertEqual(302, self.client.post('/sensibilizacion/nueva',
                                               data=self.form | {'topic_d': 'y'}).status_code)
        with self.app.app_context():
            row = db.session.get(AwarenessSession, 1)
            self.assertEqual((True, False), (row.topic_d, row.topic_culture))
        shown = self.client.get('/sensibilizacion/1').get_data(as_text=True)
        self.assertIn('d) Las implicaciones de no cumplir los requisitos del SGC', shown)
        self.assertNotIn(TOPIC_LABEL, shown)

    def test_leadership_form_lists_filters_and_counts_the_new_item_in_order(self):
        form = dict(date='2020-01-02', person_id='1', subclause=ITEM_CODE,
                    description='Ethics workshop', reference='')
        page = self.client.get('/liderazgo/nueva').get_data(as_text=True)
        self.assertIn(f'value="{ITEM_CODE}"', page)
        self.assertIn(ITEM_LABEL, page)
        self.assertLess(page.index('value="5.1.1 j"'), page.index(f'value="{ITEM_CODE}"'))
        self.assertLess(page.index(f'value="{ITEM_CODE}"'), page.index('value="5.1.2 a"'))
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=form).status_code)
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=form | {
            'subclause': '5.1.1 a', 'description': 'Other'}).status_code)
        shown = self.client.get('/liderazgo/1').get_data(as_text=True)
        self.assertIn(ITEM_LABEL, shown)
        listed = self.client.get('/liderazgo/').get_data(as_text=True)
        self.assertEqual(2, listed.count('class="list__item"'))
        filtered = self.client.get('/liderazgo/', query_string={'subclause': ITEM_CODE})
        text = filtered.get_data(as_text=True)
        self.assertEqual(1, text.count('class="list__item"'))
        self.assertIn('Ethics workshop', text)
        self.assertRegex(text, rf'<option value="{ITEM_CODE}" selected>')
        coverage = self.client.get('/liderazgo/cobertura').get_data(as_text=True)
        self.assertIn(ITEM_LABEL, coverage)
        self.assertEqual(14, coverage.count('<tr data-count='))
        self.assertLess(coverage.index('5.1.1 j'), coverage.index(ITEM_LABEL))
        self.assertLess(coverage.index(ITEM_LABEL), coverage.index('5.1.2 a'))

    def test_the_web_refuses_unknown_leadership_codes(self):
        with self.app.app_context():
            before = hashes()
        response = self.client.post('/liderazgo/nueva', data=dict(
            date='2020-01-02', person_id='1', subclause='5.1.1 k', description='x'))
        self.assertEqual(200, response.status_code)
        # The select field refuses the code before the service message is reached.
        self.assertIn('Opción inválida.', response.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual(before, hashes())

    def test_existing_leadership_codes_still_save_and_show_their_code(self):
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=dict(
            date='2020-01-02', person_id='1', subclause='5.1.2 c', description='Minutes')).status_code)
        self.assertIn('5.1.2 c', self.client.get('/liderazgo/1').get_data(as_text=True))


class CultureEthicsMcp(McpDbCase):
    async def prepare(self):
        await self.call(mcp_actor(), 'qms_create', {'module': 'roles_responsabilidades',
                                                    'data': {'rol': 'Director', 'alta_direccion': True}})
        await self.call(mcp_actor(), 'qms_create', {'module': 'personas',
                                                    'data': {'nombre': 'Leader', 'rol_ids': [1]}})

    async def test_the_module_catalogue_lists_the_new_values(self):
        modules = (await self.call(mcp_actor(), 'qms_modules')).structured_content
        listing = str(modules)
        self.assertIn(TOPIC_LABEL, listing)
        self.assertIn('topic_culture', listing)
        self.assertIn(ITEM_CODE, listing)

    async def test_a_session_with_only_the_new_topic_is_accepted_and_refusal_is_unchanged(self):
        self.seed('personas')
        data = {'fecha': '2026-11-29', 'presenter_id': 1, 'attendee_ids': [1]}
        created = await self.call(mcp_actor(), 'qms_create', {
            'module': 'sensibilizacion', 'data': data | {'topic_culture': True}})
        self.assertFalse(created.is_error, created.content)
        self.assertIs(True, created.structured_content['topic_culture'])
        got = await self.call(mcp_actor(), 'qms_get', {
            'module': 'sensibilizacion', 'id': created.structured_content['id']})
        self.assertIs(True, got.structured_content['topic_culture'])
        self.assertIs(False, got.structured_content['topic_a'])
        before = hashes()
        refused = await self.call(mcp_actor(), 'qms_create', {'module': 'sensibilizacion', 'data': data})
        self.assertTrue(refused.is_error)
        self.assertIn(NEW_MESSAGE, refused.content[0].text)
        self.assertEqual(before, hashes())

    async def test_sessions_with_the_original_topics_still_round_trip(self):
        self.seed('personas')
        created = await self.call(mcp_actor(), 'qms_create', {'module': 'sensibilizacion', 'data': {
            'fecha': '2026-11-29', 'presenter_id': 1, 'attendee_ids': [1], 'topic_c': True}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual((True, False), (created.structured_content['topic_c'],
                                         created.structured_content['topic_culture']))

    async def test_leadership_evidence_for_the_new_item_is_created_listed_and_filtered(self):
        await self.prepare()
        for code in (ITEM_CODE, '5.1.1 a'):
            created = await self.call(mcp_actor(), 'qms_create', {
                'module': 'leadership_evidence', 'data': EVIDENCE_JSON | {'subclause': code}})
            self.assertFalse(created.is_error, created.content)
            self.assertEqual(code, created.structured_content['subclause'])
        listed = await self.call(mcp_actor(), 'qms_list', {
            'module': 'leadership_evidence', 'filters': {'subclause': ITEM_CODE}})
        self.assertEqual(1, listed.structured_content['total'])

    async def test_leadership_unknown_codes_are_refused_with_the_updated_message(self):
        await self.prepare()
        before = hashes()
        result = await self.call(mcp_actor(), 'qms_create', {
            'module': 'leadership_evidence', 'data': EVIDENCE_JSON | {'subclause': '5.1.1 k'}})
        self.assertTrue(result.is_error)
        self.assertIn(CLAUSE_MESSAGE, result.content[0].text)
        self.assertEqual(before, hashes())
