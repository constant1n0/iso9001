"""Awareness sessions (7.3): public service, browser and MCP contracts."""
from copy import deepcopy
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_nonconformity_service import ServiceBase
from test_communication_independent import hashes
from app.extensions import db
from app.models import Document, DocumentCategory, DocumentRevision, Person, RoleEnum
from app.services import people, quality_objectives
from app.services.actor import Actor
from app.services.errors import Conflict, PermissionDenied, ValidationError

TODAY = date(2026, 11, 29)
ADMIN = Actor(None, 'test', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")
VALID = dict(fecha=TODAY, presenter_id=1, topic_a=True, attendee_ids=[1])
RESULT = dict(result='comprende', method='pregunta', reinforcement_action=None)


def service():
    from app.services import awareness
    return awareness


def seed_people():
    for name in ('Presenter', 'Attendee', 'Inactive'):
        db.session.execute(Person.__table__.insert().values(nombre=name, activo=name != 'Inactive'))
    db.session.commit()


class AwarenessService(ServiceBase):
    def setUp(self):
        super().setUp()
        seed_people()

    def create(self, **changes):
        row = service().create(db.session, ADMIN, VALID | changes)
        db.session.commit()
        return row

    def reject(self, call, message):
        before = hashes()
        with self.assertRaises(ValidationError) as caught:
            call()
        self.assertEqual(message, caught.exception.message)
        # Rejection is clean even before the adapter rolls back.
        self.assertEqual(before, hashes())
        db.session.rollback()

    def test_session_requires_date_presenter_topic_and_attendees(self):
        for key in ('fecha', 'presenter_id', 'attendee_ids'):
            self.reject(lambda: service().create(db.session, ADMIN,
                {k: v for k, v in VALID.items() if k != key}),
                f'Faltan campos obligatorios: {key}.')
        for data, message in [({'topic_a': False}, service().TOPIC_REQUIRED),
                              ({'attendee_ids': []}, service().ATTENDEES_REQUIRED),
                              ({'topic_a': None}, 'El campo «topic_a» debe ser verdadero o falso.'),
                              ({'fecha': '2026-11-29'}, 'El campo «fecha» es obligatorio y debe ser una fecha.')]:
            self.reject(lambda: service().create(db.session, ADMIN, VALID | data), message)

    def test_active_people_and_partial_update_validation(self):
        row = self.create(attendee_ids=[2])
        for data, message in [({'presenter_id': 3}, 'La persona del campo «presenter_id» está desactivada; elige una persona activa.'),
                              ({'attendee_ids': [3]}, 'La persona del campo «attendee_ids» está desactivada; elige una persona activa.'),
                              ({'presenter_id': 999}, 'El campo «presenter_id» no corresponde a ninguna persona.'),
                              ({'attendee_ids': [999]}, 'El campo «attendee_ids» no corresponde a ninguna persona.'),
                              ({'attendee_ids': [True]}, 'El campo «attendee_ids» debe ser una lista de identificadores.'),
                              ({'topic_a': False}, service().TOPIC_REQUIRED),
                              ({'attendee_ids': []}, service().ATTENDEES_REQUIRED)]:
            self.reject(lambda: service().update(db.session, ADMIN, row.id, data), message)
        people.update(db.session, ADMIN, 2, {'activo': False})
        db.session.commit()
        service().update(db.session, ADMIN, row.id, {'attendee_ids': [2], 'evidence': 'Minutes'})
        db.session.commit()
        self.assertEqual([2], row.attendee_ids)

    def test_results_fixed_choices_and_reinforcement(self):
        row = self.create()
        for result, message in [({'result': 'other', 'method': 'pregunta'}, 'El valor del campo «result» no es válido.'),
                                ({'result': 'comprende', 'method': 'other'}, 'El valor del campo «method» no es válido.'),
                                ({'result': 'comprende'}, service().METHOD_REQUIRED),
                                ({'result': 'requiere_refuerzo', 'method': 'pregunta'}, service().REINFORCEMENT_REQUIRED)]:
            self.reject(lambda: service().update(db.session, ADMIN, row.id, {'results': {'1': result}}), message)
        self.reject(lambda: service().update(db.session, ADMIN, row.id,
            {'results': {'2': RESULT}}), service().UNKNOWN_ATTENDEE)
        for method in ('pregunta', 'cuestionario', 'observacion'):
            service().update(db.session, ADMIN, row.id, {'results': {'1': RESULT | {'method': method}}})
            db.session.commit()
            self.assertEqual(method, service().details(row)['results']['1']['method'])
        service().update(db.session, ADMIN, row.id, {'results': {'1': dict(
            result='requiere_refuerzo', method='observacion', reinforcement_action='Repeat exercise')}})
        db.session.commit()
        self.assertEqual('Repeat exercise', service().details(row)['results']['1']['reinforcement_action'])

    def test_close_refusals_and_success_are_atomic(self):
        row = self.create(attendee_ids=[1, 2], topic_b=True)
        self.reject(lambda: service().close(db.session, ADMIN, row.id), service().EVIDENCE_REQUIRED)
        service().update(db.session, ADMIN, row.id, {'evidence': 'Attendance list'})
        db.session.commit()
        self.reject(lambda: service().close(db.session, ADMIN, row.id), service().RESULTS_REQUIRED)
        service().update(db.session, ADMIN, row.id, {'results': {'1': RESULT}})
        db.session.commit()
        self.reject(lambda: service().close(db.session, ADMIN, row.id), service().RESULTS_REQUIRED)
        service().update(db.session, ADMIN, row.id, {'results': {'2': RESULT}})
        db.session.commit()
        service().close(db.session, ADMIN, row.id)
        db.session.commit()
        self.assertEqual(('cerrada', []), (row.state.name, row.objectives_snapshot))
        self.assertEqual('Cerrada', self.audit_rows()[-1].after['state'])

    def test_closed_aggregate_is_immutable_including_noops_and_snapshot(self):
        row = self.create(evidence='Minutes', results={'1': RESULT})
        service().close(db.session, ADMIN, row.id)
        db.session.commit()
        for payload in ({}, {'evidence': 'Changed'}, {'attendee_ids': [2]},
                        {'results': {'1': RESULT}}, {'revision_ids': []},
                        {'objectives_snapshot': []}, {'state': 'borrador'}):
            self.reject(lambda: service().update(db.session, ADMIN, row.id, payload), service().IMMUTABLE)
        self.reject(lambda: service().delete(db.session, ADMIN, row.id), service().IMMUTABLE)
        self.reject(lambda: service().close(db.session, ADMIN, row.id), service().IMMUTABLE)

    def test_snapshot_copies_only_active_objectives_and_never_tracks_later_changes(self):
        base = dict(titulo='Delivery', indicador='On time', unidad='%', meta='95',
                    sentido='mayor_igual', responsable_id=1, fecha_inicio=date(2026, 1, 1),
                    fecha_limite=date(2026, 12, 31), frecuencia='mensual')
        objective = quality_objectives.objectives.create(db.session, ADMIN, base)
        for state in ('alcanzado', 'no_alcanzado', 'cancelado'):
            quality_objectives.objectives.create(db.session, ADMIN, base | {'estado': state})
        db.session.commit()
        row = self.create(topic_b=True, evidence='Minutes', results={'1': RESULT})
        self.assertIsNone(row.objectives_snapshot)
        service().close(db.session, ADMIN, row.id)
        db.session.commit()
        snapshot = deepcopy(row.objectives_snapshot)
        self.assertEqual([dict(id=objective.id, titulo='Delivery', meta='95.0000',
                               unidad='%', sentido='mayor_igual')], snapshot)
        quality_objectives.objectives.update(db.session, ADMIN, objective.id,
            {'titulo': 'New title', 'meta': 70, 'unidad': 'days', 'estado': 'cancelado'})
        db.session.commit()
        db.session.expire_all()
        self.assertEqual(snapshot, service().get(db.session, ADMIN, row.id).objectives_snapshot)
        other = self.create(evidence='No objectives', results={'1': RESULT})
        service().close(db.session, ADMIN, other.id)
        db.session.commit()
        self.assertEqual([], other.objectives_snapshot)

    def test_revision_validation_matches_read_confirmations_and_people_are_protected(self):
        doc = db.session.execute(Document.__table__.insert().values(
            code='P-1', title='Policy', category=DocumentCategory.POLITICA_CALIDAD)).inserted_primary_key[0]
        revision = db.session.execute(DocumentRevision.__table__.insert().values(
            document_id=doc, numero=1, content='Text')).inserted_primary_key[0]
        db.session.commit()
        row = self.create(attendee_ids=[2], revision_ids=[revision, revision])
        self.assertEqual([revision], row.revision_ids)
        for ids in ([999], [True]):
            self.reject(lambda: service().update(db.session, ADMIN, row.id, {'revision_ids': ids}),
                'El campo «revision_ids» debe ser una lista de identificadores.' if ids == [True]
                else 'El campo «document_revision_id» no corresponde a ninguna revisión.')
        for person_id in (1, 2):
            before = hashes()
            with self.assertRaises(Conflict) as caught:
                people.delete(db.session, ADMIN, person_id)
            self.assertEqual(people.STILL_REFERENCED, caught.exception.message)
            self.assertEqual(before, hashes())
        # Existing person deletion remains available for an uncited person.
        people.delete(db.session, ADMIN, 3)
        db.session.commit()
        self.assertEqual([1, 2], sorted(p.id for p in people.list_(db.session, ADMIN)))

    def test_attribution_audit_noop_filters_and_draft_delete(self):
        row = self.create(attendee_ids=[2, 1, 2])
        self.assertEqual([1, 2], row.attendee_ids)
        self.assertEqual(row.created_at, row.updated_at)
        before = hashes()
        service().update(db.session, ADMIN, row.id, VALID | {'attendee_ids': [2, 1, 2]})
        db.session.commit()
        self.assertEqual(before, hashes())
        self.assertEqual(([row], 1), service().list_page(db.session, ADMIN, state='unknown', presenter_id='bad'))
        self.assertEqual([row], service().list_(db.session, ADMIN, state='borrador', presenter_id=1))
        service().delete(db.session, ADMIN, row.id)
        db.session.commit()
        self.assertEqual([], service().list_(db.session, ADMIN))
        self.assertIn('delete', [r.action for r in self.audit_rows()])

    def test_each_writer_can_replace_draft_attendance_and_its_results(self):
        for role in RoleEnum:
            who = Actor(None, 'test', role, 'web')
            row = service().create(db.session, who, VALID | {'attendee_ids': [1, 2], 'results': {'1': RESULT}})
            db.session.commit()
            service().update(db.session, who, row.id, {'attendee_ids': [2]})
            db.session.commit()
            self.assertEqual([2], row.attendee_ids)
            self.assertEqual({'2': dict(result=None, method=None, reinforcement_action=None)},
                             service().details(row)['results'])
            self.assertEqual('delete', self.audit_rows()[-1].action)

    def test_open_register_roles_and_mcp_cannot_close_or_delete(self):
        for role in RoleEnum:
            who = Actor(None, 'test', role, 'web')
            row = service().create(db.session, who, VALID | {'evidence': 'Minutes', 'results': {'1': RESULT}})
            service().close(db.session, who, row.id)
            db.session.commit()
            self.assertEqual('cerrada', row.state.name)
        row = self.create(evidence='Minutes', results={'1': RESULT})
        for call in (service().close, service().delete):
            before = hashes()
            with self.assertRaises(PermissionDenied):
                call(db.session, mcp_actor(), row.id)
            self.assertEqual(before, hashes())


class AwarenessWeb(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        with self.app.app_context():
            seed_people()
        self.login(RoleEnum.ADMINISTRADOR)
        self.form = dict(fecha='2026-11-29', presenter_id='1', topic_a='y',
                         attendee_ids=['1', '2'], revision_ids=[], evidence='Minutes')

    def test_browser_draft_results_close_and_immutable_posts(self):
        response = self.client.post('/sensibilizacion/nueva', data=self.form)
        self.assertEqual(302, response.status_code)
        self.assertEqual('/sensibilizacion/1', response.location)
        for pid in (1, 2):
            response = self.client.post(f'/sensibilizacion/1/resultados/{pid}', data=RESULT)
            self.assertEqual(302, response.status_code)
        self.assertEqual(302, self.client.post('/sensibilizacion/1/cerrar').status_code)
        page = self.client.get('/sensibilizacion/1').get_data(as_text=True)
        self.assertIn('Cerrada', page)
        self.assertIn('Comprende', page)
        self.assertNotIn('action="/sensibilizacion/1/cerrar"', page)
        with self.app.app_context():
            before = hashes()
        for path, data in [('editar', self.form), ('resultados/1', RESULT), ('cerrar', {}), ('eliminar', {})]:
            self.assertEqual(302, self.client.post(f'/sensibilizacion/1/{path}', data=data).status_code)
            with self.app.app_context():
                self.assertEqual(before, hashes())
        self.assertEqual(302, self.client.get('/sensibilizacion/1/editar').status_code)
        self.assertEqual(200, self.client.get('/sensibilizacion/?state=unknown&presenter_id=bad').status_code)
        # The shared navigation still reaches the existing reading register.
        self.assertIn('href="/confirmaciones/"', page)
        self.assertEqual(200, self.client.get('/confirmaciones/').status_code)

    def test_web_shows_the_frozen_objectives_after_later_changes(self):
        with self.app.app_context():
            objective = quality_objectives.objectives.create(db.session, ADMIN, dict(
                titulo='Delivery target', indicador='On time', unidad='%', meta=95,
                sentido='mayor_igual', responsable_id=1, fecha_inicio=date(2026, 1, 1),
                fecha_limite=date(2026, 12, 31), frecuencia='mensual'))
            db.session.commit()
            oid = objective.id
        self.assertEqual(302, self.client.post('/sensibilizacion/nueva',
            data=self.form | {'topic_b': 'y'}).status_code)
        for pid in (1, 2):
            self.client.post(f'/sensibilizacion/1/resultados/{pid}', data=RESULT)
        self.assertEqual(302, self.client.post('/sensibilizacion/1/cerrar').status_code)
        with self.app.app_context():
            quality_objectives.objectives.update(db.session, ADMIN, oid,
                {'titulo': 'Retired target', 'meta': 70, 'estado': 'cancelado'})
            db.session.commit()
        page = self.client.get('/sensibilizacion/1').get_data(as_text=True)
        self.assertIn('Delivery target', page)
        self.assertIn('95.0000 %', page)
        self.assertNotIn('Retired target', page)

    def test_web_close_refusal_unknown_fields_and_csrf(self):
        self.assertEqual(302, self.client.post('/sensibilizacion/nueva', data=self.form).status_code)
        response = self.client.post('/sensibilizacion/1/cerrar', follow_redirects=True)
        self.assertIn('Todos los asistentes deben tener un resultado.', response.get_data(as_text=True))
        with self.app.app_context():
            before = hashes()
        for path, data in [('editar', self.form | {'state': 'cerrada'}),
                           ('cerrar', {'objectives_snapshot': '[]'}),
                           ('resultados/1', RESULT | {'persona_id': '2'})]:
            self.assertEqual(400, self.client.post(f'/sensibilizacion/1/{path}', data=data).status_code)
            with self.app.app_context():
                self.assertEqual(before, hashes())
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(400, self.client.post('/sensibilizacion/1/cerrar').status_code)


class AwarenessMcp(McpDbCase):
    async def test_existing_read_confirmation_module_keeps_its_round_trip(self):
        self.seed('personas')
        created = await self.call(mcp_actor(), 'qms_create', {'module': 'confirmaciones_lectura',
            'data': dict(persona_id=1, tipo='objetivos', fecha_confirmacion='2020-01-01')})
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        got = await self.call(mcp_actor(), 'qms_get', {'module': 'confirmaciones_lectura', 'id': record['id']})
        # SQLite reloads timestamps without their UTC offset; business fields
        # and attribution identities retain the established round-trip shape.
        for key in ('id', 'persona_id', 'tipo', 'fecha_confirmacion',
                    'document_revision_id', 'notas', 'created_by_id', 'updated_by_id'):
            self.assertEqual(record[key], got.structured_content[key])
        self.assertEqual('Objetivos de calidad', record['tipo'])
        self.assertIsNone(record['document_revision_id'])

    async def test_drafts_use_same_validation_and_closed_aggregate_never_changes(self):
        self.seed('personas')
        data = VALID | {'fecha': TODAY.isoformat(), 'evidence': 'Minutes', 'results': {'1': RESULT}}
        created = await self.call(mcp_actor(), 'qms_create', {'module': 'sensibilizacion', 'data': data})
        self.assertFalse(created.is_error, created.content)
        rid = created.structured_content['id']
        for bad in ({'state': 'cerrada'}, {'objectives_snapshot': []},
                    {'results': {'1': RESULT | {'result': 'requiere_refuerzo'}}}, {'attendee_ids': []}):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_update', {'module': 'sensibilizacion', 'id': rid, 'data': bad})
            self.assertTrue(result.is_error)
            self.assertEqual(before, hashes())
        service().close(db.session, ADMIN, rid)
        db.session.commit()
        for bad in ({'evidence': 'Changed'}, {'attendee_ids': [1]}, {'results': {'1': RESULT}}, {}):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_update', {'module': 'sensibilizacion', 'id': rid, 'data': bad})
            self.assertTrue(result.is_error)
            self.assertIn(service().IMMUTABLE, result.content[0].text)
            self.assertEqual(before, hashes())
        result = await self.call(mcp_actor(), 'qms_get', {'module': 'sensibilizacion', 'id': rid})
        self.assertEqual([], result.structured_content['objectives_snapshot'])
        self.assertEqual({'1': RESULT}, result.structured_content['results'])
