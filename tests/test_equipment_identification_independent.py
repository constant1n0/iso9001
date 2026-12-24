"""Independent verification probes for equipment status identification and protection (7.1.5)."""
import io
import itertools
from datetime import date, timedelta

from app.extensions import db
from app.models import ComprobacionEquipo, RoleEnum
from app.services import equipment
from app.services.actor import Actor
from app.services.errors import ValidationError
from mcp_support import McpDbCase, SEEDS, mcp_actor
from register_routes import RegisterRoutesBase
from test_nonconformity_service import ServiceBase

PDF = b'%PDF-1.7\ncertificate\n%%EOF\n'
MASTER = dict(codigo='EQ-1', nombre='Balanza', responsable_id='')
CHECK = dict(fecha='2020-01-01', tipo='calibracion', resultado='apto', realizado_por='Lab',
             referencia='Patron C-1', certificado='C-1', fecha_proxima='2099-01-01',
             evaluacion_impacto='', acciones='', patron_id='')
YES = dict(etiqueta_actualizada='si', proteccion_intacta='si')
FAILED = dict(resultado='no_apto', fecha_proxima='', evaluacion_impacto='Lote revisado',
              acciones='Recomprobar')
ADMIN = Actor(None, 'verifier', RoleEnum.ADMINISTRADOR, 'cli', reason="Motivo de prueba")
DAY = date(2026, 11, 2)


class WebProbes(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)
        self.client.post('/equipos/nuevo', data=MASTER)
        self.client.post('/equipos/nuevo', data=dict(MASTER, codigo='EQ-2', nombre='Patron'))

    def post(self, equipment_id=1, **values):
        return self.client.post(f'/equipos/{equipment_id}/comprobaciones/nueva',
                                data=CHECK | values, content_type='multipart/form-data')

    def count(self):
        with self.app.app_context():
            return db.session.query(ComprobacionEquipo).count()

    def test_whitespace_only_observation_is_rejected_and_stores_nothing(self):
        for observation in ('', ' ', ' \r\n\t '):
            with self.subTest(observation=observation):
                response = self.post(etiqueta_actualizada='no', proteccion_intacta='si',
                                     observacion_proteccion=observation)
                self.assertEqual(200, response.status_code)
                self.assertIn(equipment.OBSERVATION_REQUIRED, response.get_data(as_text=True))
                self.assertEqual(0, self.count())

    def test_repeated_evidence_is_refused_even_with_a_different_label_answer(self):
        self.assertEqual(302, self.post(**YES).status_code)
        self.assertEqual(302, self.post(**YES | FAILED).status_code)
        response = self.post(etiqueta_actualizada='no', proteccion_intacta='si',
                             observacion_proteccion='Etiqueta ilegible')
        self.assertEqual(200, response.status_code)
        self.assertIn(equipment.REPLAYED_SUCCESS, response.get_data(as_text=True))
        self.assertEqual(2, self.count())

    def test_certificate_and_standard_are_recorded_with_negative_answers(self):
        self.assertEqual(302, self.post(equipment_id=2, **YES).status_code)
        response = self.post(etiqueta_actualizada='no', proteccion_intacta='no',
                             observacion_proteccion='Precinto roto', patron_id='2',
                             certificate_file=(io.BytesIO(PDF), 'c.pdf'))
        self.assertEqual(302, response.status_code)
        page = self.client.get('/equipos/1').get_data(as_text=True)
        self.assertIn('Descargar certificado', page)
        self.assertIn('Precinto roto', page)
        with self.app.app_context():
            row = db.session.query(ComprobacionEquipo).filter_by(equipo_id=1).one()
            self.assertEqual((False, False, 'Precinto roto', 2),
                             (row.etiqueta_actualizada, row.proteccion_intacta,
                              row.observacion_proteccion, row.patron_id))
            self.assertIsNotNone(row.certificate)


class McpProbes(McpDbCase):
    async def test_wrongly_typed_answers_are_rejected_and_store_nothing(self):
        actor = mcp_actor()
        base = SEEDS['comprobaciones_equipo'] | {'equipo_id': self.seed('equipos_medicion')}
        for answers in (dict(etiqueta_actualizada=None), dict(etiqueta_actualizada='true'),
                        dict(etiqueta_actualizada=1), dict(etiqueta_actualizada='si'),
                        dict(proteccion_intacta=[]),
                        dict(etiqueta_actualizada=False, observacion_proteccion='   '),
                        dict(etiqueta_actualizada=False, observacion_proteccion=5)):
            with self.subTest(answers=answers):
                result = await self.call(actor, 'qms_create', {
                    'module': 'comprobaciones_equipo', 'data': base | answers})
                self.assertTrue(result.is_error)
        self.assertEqual(0, db.session.query(ComprobacionEquipo).count())


class ConstraintProbes(ServiceBase):
    def test_the_constraint_never_rejects_what_the_service_accepts(self):
        item = equipment.equipment.create(db.session, ADMIN, {'codigo': 'E', 'nombre': 'Gauge'})
        db.session.commit()
        base = dict(equipo_id=item.id, fecha=DAY, tipo='calibracion', resultado='apto',
                    realizado_por='Lab', referencia='R', fecha_proxima=DAY + timedelta(days=9))
        accepted = 0
        for label, intact, note in itertools.product(
                (None, True, False), (None, True, False), (None, '', ' ', '\n', '\t', 'x', ' x ')):
            answers = dict(etiqueta_actualizada=label, proteccion_intacta=intact,
                           observacion_proteccion=note)
            with self.subTest(**answers):
                try:
                    equipment.checks.create(db.session, ADMIN, base | answers, today=DAY)
                    # A constraint stricter than the service would raise IntegrityError here.
                    db.session.flush()
                    accepted += 1
                except ValidationError:
                    pass
                finally:
                    db.session.rollback()
        # Both answers "yes" with any observation (7), or a "no" with a real observation (3 x 2).
        self.assertEqual(13, accepted)
