"""Satisfaction targets and period analysis through service, web and MCP boundaries."""
from datetime import date
from decimal import Decimal

from test_nonconformity_service import ServiceBase, actor, errors
from register_routes import RegisterRoutesBase
from mcp_support import McpDbCase, mcp_actor, survey_values
from app.extensions import db
from app.models import AuditLog, Person, RoleEnum, SatisfaccionCliente
from app.services import audit, people, reclamaciones, satisfaction

START, END = date(2026, 1, 1), date(2026, 1, 31)
VALID = dict(periodo_desde=START, periodo_hasta=END, indicador='media_encuestas',
             valor_objetivo=8, sentido='minimo')
FORM = {k: v.isoformat() if isinstance(v, date) else str(v) for k, v in VALID.items()}


def targets():
    from app.services import satisfaction_targets
    return satisfaction_targets


def analyse(start=START, end=END, who=None):
    from app.services.satisfaction_analysis import analyse as run
    return run(db.session, who or actor(), start, end)


class TargetsTestCase(ServiceBase):
    def create(self, **values):
        row = targets().create(db.session, actor(), VALID | values)
        db.session.commit()
        return row

    def test_all_roles_create_edit_retire_with_attribution_and_noop(self):
        for role in RoleEnum:
            row = targets().create(db.session, actor(role), VALID)
            db.session.commit()
            self.assertEqual((7, 7, False), (row.created_by_id, row.updated_by_id, row.retirada))
            self.assertEqual('metas_satisfaccion', self.audit_rows()[-1].entity_type)
            before = len(self.audit_rows())
            targets().update(db.session, actor(role), row.id, VALID)
            db.session.commit()
            self.assertEqual(before, len(self.audit_rows()))
            targets().update(db.session, actor(role), row.id, {'retirada': True})
            db.session.commit()
            self.assertTrue(targets().get(db.session, actor(role), row.id).retirada)
            self.assertEqual({'retirada': True}, {k: v for k, v in self.audit_rows()[-1].after.items()
                                                if k == 'retirada'})

    def test_invalid_values_leave_record_and_audit_unchanged(self):
        row = self.create()
        for changes, message in (
            ({'periodo_hasta': date(2025, 12, 31)}, 'El fin del periodo no puede ser anterior al inicio.'),
            ({'valor_objetivo': 0}, 'La puntuación objetivo debe estar entre 1 y 10.'),
            ({'valor_objetivo': 11}, 'La puntuación objetivo debe estar entre 1 y 10.'),
            ({'indicador': 'otra'}, 'El valor del campo «indicador» no es válido.'),
            ({'sentido': 'igual'}, 'El valor del campo «sentido» no es válido.'),
            ({'retirada': None}, 'El campo «retirada» debe ser verdadero o falso.'),
            ({'responsable_id': 999}, 'El campo «responsable_id» no corresponde a ninguna persona.'),
            ({'id': 99}, 'Campos no permitidos: id.'),
        ):
            with self.subTest(changes=changes):
                before, count = audit.snapshot(row), len(self.audit_rows())
                with self.assertRaises(errors().ValidationError) as caught:
                    targets().update(db.session, actor(), row.id, changes)
                self.assertEqual(message, caught.exception.message)
                db.session.commit()  # rejection must not leave even pending changes
                self.assertEqual(before, audit.snapshot(targets().get(db.session, actor(), row.id)))
                self.assertEqual(count, len(self.audit_rows()))
        for value in (True, 'NaN', 'Infinity', 'bad', -1, 100000000):
            with self.subTest(value=value), self.assertRaises(errors().ValidationError):
                self.create(indicador='plazo_respuesta', valor_objetivo=value)
            self.assertEqual(1, len(targets().list_(db.session, actor())))
            self.assertEqual(1, len(self.audit_rows()))

    def test_indicator_domains_and_partial_updates_validate_the_result(self):
        for value in (1, 10):
            self.create(valor_objetivo=value)
        count = self.create(indicador='numero_reclamaciones', valor_objetivo=0)
        with self.assertRaises(errors().ValidationError) as caught:
            targets().update(db.session, actor(), count.id, {'valor_objetivo': 1.5})
        self.assertEqual('El número objetivo de reclamaciones debe ser un entero no negativo.',
                         caught.exception.message)
        with self.assertRaises(errors().ValidationError):
            targets().update(db.session, actor(), count.id, {'indicador': 'media_encuestas'})
        response = self.create(indicador='plazo_respuesta', valor_objetivo='0.5')
        self.assertEqual(Decimal('0.5000'), response.valor_objetivo)
        same_day = self.create(periodo_hasta=START)
        self.assertEqual(START, same_day.periodo_hasta)

    def test_active_owner_when_chosen_historical_owner_retained_and_restrict(self):
        person = people.create(db.session, actor(RoleEnum.ADMINISTRADOR), {'nombre': 'Ana'})
        db.session.commit()
        row = self.create(responsable_id=person.id)
        people.update(db.session, actor(RoleEnum.ADMINISTRADOR), person.id, {'activo': False})
        db.session.commit()
        targets().update(db.session, actor(), row.id, {'notas': 'History', 'responsable_id': person.id})
        db.session.commit()
        before = len(self.audit_rows())
        with self.assertRaises(errors().ValidationError):
            self.create(responsable_id=person.id)
        with self.assertRaises(errors().Conflict):
            people.delete(db.session, actor(RoleEnum.ADMINISTRADOR), person.id)
        db.session.commit()
        self.assertEqual(person.id, targets().get(db.session, actor(), row.id).responsable_id)
        self.assertEqual(before, len(self.audit_rows()))
        self.assertIsNotNone(people.get(db.session, actor(), person.id))

    def test_filters_unknown_values_pagination_and_retirement_instead_of_delete(self):
        first = self.create()
        retired = self.create(indicador='numero_reclamaciones', valor_objetivo=1, retirada=True)
        self.assertEqual(([retired], 2), targets().list_page(db.session, actor(), per_page=1))
        self.assertEqual([first], targets().list_(db.session, actor(), indicador='media_encuestas'))
        self.assertEqual([retired], targets().list_(db.session, actor(), retirada=True))
        self.assertEqual([retired, first], targets().list_(db.session, actor(), indicador='unknown',
                                                                         retirada='unknown'))
        before = len(self.audit_rows())
        with self.assertRaises(errors().Conflict) as caught:
            targets().delete(db.session, actor(RoleEnum.ADMINISTRADOR), first.id)
        self.assertEqual('Las metas se retiran en lugar de eliminarse.', caught.exception.message)
        with self.assertRaises(errors().PermissionDenied):
            targets().create(db.session, actor(scopes={'read'}), VALID)
        with self.assertRaises(errors().PermissionDenied):
            targets().list_(db.session, actor(scopes={'write'}))
        self.assertEqual(before, len(self.audit_rows()))
        self.assertEqual([retired, first], targets().list_(db.session, actor()))


class AnalysisTestCase(ServiceBase):
    def survey(self, when, score, customer='A'):
        values = survey_values(customer)
        db.session.commit()
        satisfaction.create(db.session, actor(), values | {'fecha_encuesta': when, 'puntuacion': score})
        db.session.commit()

    def complaint(self, received, responded=None, state='recibida', customer='A'):
        customer_id = survey_values(customer)['cliente_id']
        db.session.commit()
        row = reclamaciones.create(db.session, actor(), {'cliente_id': customer_id,
            'descripcion': 'Delay', 'fecha_recepcion': received}, today=END)
        if responded:
            reclamaciones.respond(db.session, actor(), row.id, 'Done', today=responded)
        if state == 'cerrada':
            reclamaciones.close(db.session, actor(), row.id, today=END)
        if state == 'cancelada':
            reclamaciones.cancel(db.session, actor(), row.id, 'Duplicate')
        db.session.commit()

    def test_metrics_pin_inclusive_edges_current_states_and_response_cohort(self):
        self.survey(START, 6)
        self.survey(END, 10, 'B')
        self.survey(date(2025, 12, 31), 1)
        self.survey(date(2026, 2, 1), 1)
        self.complaint(START, date(2026, 1, 3), 'cerrada')  # 2 days
        self.complaint(END, END, 'respondida', 'B')  # 0 days, still open
        self.complaint(START)
        self.complaint(END, state='cancelada')
        self.complaint(date(2025, 12, 31), START)  # 1 day: response cohort, not received
        self.complaint(date(2025, 12, 30), date(2025, 12, 31))  # excluded entirely
        before = len(self.audit_rows())
        result = analyse()
        self.assertEqual({'encuestas': 2, 'media_encuestas': 8.0, 'recibidas': 4,
            'abiertas': 2, 'cerradas': 1, 'canceladas': 1, 'respuestas': 3,
            'plazo_respuesta': 1.0}, result['totales'])
        self.assertEqual(['A', 'B'], [c['cliente'] for c in result['clientes']])
        a, b = result['clientes']
        self.assertEqual((1, 6.0, 3, 1, 1, 1, 2, 1.5), tuple(a['metricas'].values()))
        self.assertEqual((1, 10.0, 1, 1, 0, 0, 1, 0.0), tuple(b['metricas'].values()))
        self.assertEqual(before, len(self.audit_rows()))
        self.assertEqual(result, analyse())

    def test_targets_containing_period_comparisons_at_equality_and_no_data(self):
        from app.services import satisfaction_targets as t
        self.survey(START, 8)
        self.complaint(START, START)
        ids = []
        for indicator, value in [('media_encuestas', 8), ('numero_reclamaciones', 1),
                                 ('plazo_respuesta', 0)]:
            for direction in ('minimo', 'maximo'):
                row = t.create(db.session, actor(), VALID | {'indicador': indicator,
                    'valor_objetivo': value, 'sentido': direction})
                ids.append(row.id)
        for changes in ({'retirada': True}, {'periodo_desde': date(2026, 1, 2)},
                        {'periodo_hasta': date(2026, 1, 30)}):
            t.create(db.session, actor(), VALID | changes)
        broad = t.create(db.session, actor(), VALID | {'periodo_desde': date(2025, 1, 1),
            'periodo_hasta': date(2027, 12, 31), 'valor_objetivo': 9})
        db.session.commit()
        comparisons = {r['id']: r for r in analyse()['metas']}
        self.assertEqual(set(ids + [broad.id]), comparisons.keys())
        self.assertEqual(['cumplida'] * 6, [comparisons[i]['resultado'] for i in ids])
        self.assertEqual('no cumplida', comparisons[broad.id]['resultado'])
        self.assertEqual([8.0, 8.0, 1, 1, 0.0, 0.0], [comparisons[i]['valor_real'] for i in ids])
        empty = analyse(date(2027, 1, 1), date(2027, 1, 2))
        self.assertEqual('sin datos', empty['metas'][0]['resultado'])
        self.assertIsNone(empty['metas'][0]['valor_real'])
        self.assertEqual([], empty['clientes'])
        self.assertEqual((0, None, 0, 0, 0, 0, 0, None), tuple(empty['totales'].values()))

    def test_missing_count_and_response_data_never_pass_a_target(self):
        for indicator in ('media_encuestas', 'numero_reclamaciones', 'plazo_respuesta'):
            targets().create(db.session, actor(), VALID | {'indicador': indicator,
                'valor_objetivo': 1, 'sentido': 'maximo'})
        db.session.commit()
        self.assertEqual(['sin datos'] * 3, [m['resultado'] for m in analyse()['metas']])
        self.survey(START, 8)
        self.complaint(START)
        values = {m['indicador']: m['resultado'] for m in analyse()['metas']}
        self.assertEqual({'media_encuestas': 'no cumplida', 'numero_reclamaciones': 'cumplida',
                          'plazo_respuesta': 'sin datos'}, values)

    def test_invalid_period_and_missing_read_scope_do_not_write(self):
        before = len(self.audit_rows())
        with self.assertRaises(errors().ValidationError) as caught:
            analyse(END, START)
        self.assertEqual('El fin del periodo no puede ser anterior al inicio.', caught.exception.message)
        with self.assertRaises(errors().PermissionDenied):
            analyse(who=actor(scopes={'write'}))
        self.assertEqual(before, len(self.audit_rows()))


class TargetScreensTestCase(RegisterRoutesBase):
    def test_create_edit_retire_and_unknown_filters_for_all_roles(self):
        for role in RoleEnum:
            self.login(role)
            self.assertEqual(200, self.client.get('/metas-satisfaccion/nueva').status_code)
            response = self.client.post('/metas-satisfaccion/nueva', data=FORM)
            self.assertEqual(302, response.status_code)
            location = response.headers['Location']
            html = self.client.get(location).get_data(as_text=True)
            self.assertIn('Puntuación media de encuestas', html)
            self.assertEqual(302, self.client.post(location, data=FORM | {'retirada': 'y'}).status_code)
        response = self.client.get('/metas-satisfaccion/?indicador=bad&retirada=bad&responsable_id=999')
        self.assertEqual(200, response.status_code)
        self.assertIn('3 registros', response.get_data(as_text=True))
        self.assertEqual(6, len(self.actions()))

    def test_rejections_visible_and_storage_unchanged(self):
        self.login()
        for changes, message in (({'periodo_hasta': '2025-01-01'}, 'El fin del periodo'),
                                 ({'valor_objetivo': '11'}, 'La puntuación objetivo'),
                                 ({'responsable_id': '999'}, 'válida')):
            response = self.client.post('/metas-satisfaccion/nueva', data=FORM | changes)
            self.assertEqual(200, response.status_code)
            self.assertIn(message, response.get_data(as_text=True))
            self.assertEqual([], self.actions())
        self.assertEqual(404, self.client.get('/metas-satisfaccion/999/editar').status_code)
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(400, self.client.post('/metas-satisfaccion/nueva', data=FORM).status_code)

    def test_analysis_selector_bad_period_and_existing_navigation_and_complaints(self):
        self.login()
        response = self.client.get('/analisis-satisfaccion/?periodo_desde=2026-01-01&periodo_hasta=2026-01-31')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn('Sin datos', html)
        for link in ('/reclamaciones/', '/satisfaccion_cliente/', '/metas-satisfaccion/', '/dashboard/'):
            self.assertIn(link, html)
        for query in ('periodo_desde=2026-02-01&periodo_hasta=2026-01-01',
                      'periodo_desde=bad&periodo_hasta=2026-01-01'):
            bad = self.client.get('/analisis-satisfaccion/?' + query)
            self.assertEqual(200, bad.status_code)
            self.assertIn('periodo', bad.get_data(as_text=True))
        complaints = self.client.get('/reclamaciones/')
        self.assertEqual(200, complaints.status_code)
        self.assertIn('Todavía no hay reclamaciones', complaints.get_data(as_text=True))
        self.assertIn('/analisis-satisfaccion/', complaints.get_data(as_text=True))
        self.assertEqual([], self.actions())
        self.client.get('/logout')
        self.assertEqual(302, self.client.get('/analisis-satisfaccion/').status_code)


class SatisfactionMcpTestCase(McpDbCase):
    async def test_analysis_tool_is_read_only_authenticated_and_scope_checked(self):
        tools = {t.name: t for t in await self.list_tools()}
        self.assertIn('qms_satisfaction_analysis', tools)
        self.assertTrue(tools['qms_satisfaction_analysis'].annotations.read_only_hint)
        args = {'periodo_desde': START.isoformat(), 'periodo_hasta': END.isoformat()}
        for role in RoleEnum:
            result = await self.call(mcp_actor(role, scopes=('read',)), 'qms_satisfaction_analysis', args)
            self.assertFalse(result.is_error, result.content)
            self.assertEqual(0, result.structured_content['totales']['encuestas'])
        for who in (None, mcp_actor(scopes=('write',))):
            denied = await self.call(who, 'qms_satisfaction_analysis', args)
            self.assertTrue(denied.is_error)
            self.assertIn('Sesión no autenticada.' if who is None else 'No tienes permiso',
                          denied.content[0].text)
        bad = await self.call(mcp_actor(), 'qms_satisfaction_analysis', args | {'periodo_hasta': '2025-01-01'})
        self.assertTrue(bad.is_error)
        self.assertIn('El fin del periodo', bad.content[0].text)
        self.assertEqual(0, db.session.query(AuditLog).count())

    async def test_target_roundtrip_validation_and_existing_survey_tool(self):
        who = mcp_actor(RoleEnum.OPERATIVO)
        data = FORM | {'valor_objetivo': 8}
        created = await self.call(who, 'qms_create', {'module': 'metas_satisfaccion', 'data': data})
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        for changes in ({'valor_objetivo': 11}, {'periodo_hasta': '2025-01-01'}, {'responsable_id': 999}):
            refused = await self.call(who, 'qms_update', {'module': 'metas_satisfaccion',
                'id': record['id'], 'data': changes})
            self.assertTrue(refused.is_error)
            self.assertEqual(1, db.session.query(AuditLog).count())
        retired = await self.call(who, 'qms_update', {'module': 'metas_satisfaccion',
            'id': record['id'], 'data': {'retirada': True}})
        self.assertFalse(retired.is_error, retired.content)
        self.assertTrue(retired.structured_content['retirada'])
        listed = await self.call(who, 'qms_list', {'module': 'metas_satisfaccion', 'filters': {'retirada': True}})
        self.assertEqual(1, listed.structured_content['total'])
        self.seed('satisfaccion_clientes')
        previous = await self.call(who, 'qms_list', {'module': 'satisfaccion_clientes'})
        self.assertFalse(previous.is_error)
        self.assertEqual(8, previous.structured_content['items'][0]['puntuacion'])
