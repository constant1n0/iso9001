"""Control screens preserve process criteria, navigation and append-only history."""
from app.extensions import db
from app.models import AuditLog, RoleEnum
from app.services import nonconformities, process_operations
from app.services.actor import Actor
from app.services.audit import snapshot
from register_routes import RegisterRoutesBase
from test_delete_forms import _PostForms
from datetime import date

MASTER = dict(proceso_id='1', descripcion='Dimensional inspection', criterio='1 mm',
              frecuencia='Every batch', registro_esperado='Inspection report',
              fecha_proxima='2020-01-01', responsable_id='')
ENTRY = dict(fecha='2020-01-01', resultado='conforme', realizado_por='Ana',
             evidencia='Report R-1', acciones='', fecha_proxima='2099-01-01', no_conformidad_id='')
WHO = Actor(None, 'fixture', RoleEnum.ADMINISTRADOR, 'cli', reason="Motivo de prueba")


class OperationalControlScreensTestCase(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)
        with self.app.app_context():
            process_operations.create(db.session, WHO, {'proceso': 'Manufacturing', 'recursos': 'Original',
                'criterio_calidad': 'Operating reference', 'criterios_aceptacion': 'Acceptance reference'})
            process_operations.create(db.session, WHO, {'proceso': 'Delivery'})
            nonconformities.create(db.session, WHO, {'descripcion': 'Existing NC', 'fecha_detectada': date(2020, 1, 1)})
            db.session.commit()

    def state(self):
        from app.services import operational_controls
        with self.app.app_context():
            return ([snapshot(r) for r in operational_controls.items.list_(db.session, WHO)],
                    [snapshot(r) for r in operational_controls.executions.list_(db.session, WHO)],
                    [snapshot(r) for r in AuditLog.query.order_by(AuditLog.id)],
                    [snapshot(r) for r in nonconformities.list_(db.session, WHO)])

    def test_forms_filters_references_history_and_existing_process_navigation(self):
        html = self.client.get('/controles/nuevo?proceso_id=1').get_data(as_text=True)
        for text in ('Operating reference', 'Acceptance reference'):
            self.assertIn(text, html)
        self.assertNotIn('name="criterio_calidad"', html)
        self.assertNotIn('name="criterios_aceptacion"', html)
        response = self.client.post('/controles/nuevo', data=MASTER)
        self.assertEqual((302, '/controles/1'), (response.status_code, response.location))
        self.assertIn('Control registrado.', self.client.get(response.location).get_data(as_text=True))
        for query, present in (('', True), ('?proceso_id=2', False), ('?retirado=1', False),
                               ('?vencida=1', True), ('?vencida=0', False),
                               ('?proceso_id=999&retirado=x&vencida=x', True)):
            result = self.client.get('/controles/' + query)
            self.assertEqual(200, result.status_code)
            self.assertEqual(present, 'Dimensional inspection' in result.get_data(as_text=True))
        html = self.client.get('/controles/1').get_data(as_text=True)
        for text in ('Operating reference', 'Acceptance reference', 'Inspection report',
                     'href="/controles/"', 'href="/ambiente/"', 'href="/infraestructura/"'):
            self.assertIn(text, html)
        html = self.client.get('/procesos/1').get_data(as_text=True)
        for text in ('Dimensional inspection', 'href="/controles/1"', 'Original', 'Criterios de operación',
                     'Ambiente para la operación del proceso'):
            self.assertIn(text, html)
        self.assertNotIn('action="/procesos/1/eliminar"', html)
        before = self.state()
        refused = self.client.post('/procesos/1/eliminar', follow_redirects=True)
        self.assertEqual(200, refused.status_code)
        self.assertIn('No se puede eliminar un proceso con controles operacionales.', refused.get_data(as_text=True))
        self.assertEqual(before, self.state())
        html = self.client.get('/controles/1/ejecuciones/nueva').get_data(as_text=True)
        self.assertIn('Existing NC', html)
        self.assertEqual(302, self.client.post('/controles/1/ejecuciones/nueva', data=ENTRY | {'no_conformidad_id': '1'}).status_code)
        html = self.client.get('/controles/1').get_data(as_text=True)
        for text in ('Report R-1', 'Conforme', '2099-01-01', 'Historial inmutable', 'href="/no_conformidades/1"'):
            self.assertIn(text, html)
        for action in ('editar', 'eliminar'):
            before = self.state()
            self.assertEqual(404, self.client.post('/controles/1/ejecuciones/1/' + action).status_code)
            self.assertEqual(before, self.state())
        before = self.state()
        refused = self.client.post('/controles/1/eliminar', follow_redirects=True)
        self.assertEqual(200, refused.status_code)
        self.assertIn('retíralo en su lugar', refused.get_data(as_text=True))
        self.assertEqual(before, self.state())
        html = self.client.get('/procesos/2').get_data(as_text=True)
        self.assertIn('Delivery', html)
        self.assertIn('action="/procesos/2/eliminar"', html)
        self.assertEqual(302, self.client.post('/procesos/2/eliminar').status_code)
        self.assertEqual(404, self.client.get('/procesos/2').status_code)
        self.assertEqual(200, self.client.get('/ambiente/').status_code)

    def test_validation_permissions_retirement_and_csrf_leave_state_unchanged(self):
        self.assertEqual(302, self.client.post('/controles/nuevo', data=MASTER).status_code)
        for changes, message in (({'resultado': 'no_conforme'}, 'Un resultado no conforme requiere indicar las acciones realizadas.'),
                                 ({'fecha': '2999-01-01'}, 'La fecha de ejecución no puede ser futura.'),
                                 ({'fecha_proxima': '2020-01-01'}, 'Indica una nueva próxima fecha posterior a la ejecución.')):
            before = self.state()
            result = self.client.post('/controles/1/ejecuciones/nueva', data=ENTRY | changes)
            self.assertEqual(200, result.status_code)
            self.assertIn(message, result.get_data(as_text=True))
            self.assertEqual(before, self.state())
        for role in RoleEnum:
            self.login(role)
            self.assertEqual(200, self.client.get('/controles/1').status_code)
            before = self.state()
            result = self.client.post('/controles/1/editar', data=MASTER | {'descripcion': role.name})
            self.assertEqual(302, result.status_code)
            self.assertEqual('/dashboard/' if role is RoleEnum.OPERATIVO else '/controles/1', result.location)
            if role is RoleEnum.OPERATIVO:
                self.assertEqual(before, self.state())
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual(302, self.client.post('/controles/1/editar', data=MASTER | {'retirado': 'y'}).status_code)
        before = self.state()
        result = self.client.post('/controles/1/ejecuciones/nueva', data=ENTRY)
        self.assertEqual(200, result.status_code)
        self.assertIn('No se pueden registrar ejecuciones de un control retirado.', result.get_data(as_text=True))
        self.assertEqual(before, self.state())
        self.app.config['WTF_CSRF_ENABLED'] = True
        for url in ('/controles/1/ejecuciones/nueva', '/controles/1/eliminar'):
            self.assertEqual(400, self.client.post(url, data=ENTRY).status_code)
            self.assertEqual(before, self.state())
        parser = _PostForms()
        parser.feed(self.client.get('/controles/1').get_data(as_text=True))
        form, = parser.forms
        self.assertTrue(form['fields']['csrf_token'])
        result = self.client.post(form['action'], data=form['fields'])
        self.assertEqual((302, '/controles/'), (result.status_code, result.location))
        self.assertEqual([], self.state()[0])
