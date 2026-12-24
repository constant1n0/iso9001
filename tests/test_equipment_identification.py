"""Calibration-status identification and protection records (7.1.5), through public interfaces."""
import importlib.util
from datetime import date, timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ComprobacionEquipo, EquipoMedicion, RoleEnum
from app.services import equipment
from app.services.errors import ValidationError
from mcp_support import McpDbCase, SEEDS, mcp_actor
from register_routes import RegisterRoutesBase
from test_nonconformity_service import ServiceBase
from app.services.actor import Actor

TODAY = date(2026, 11, 2)
ADMIN = Actor(None, 'test', RoleEnum.ADMINISTRADOR, 'cli', reason="Motivo de prueba")
ANSWERS = dict(etiqueta_actualizada=True, proteccion_intacta=True)
MASTER = dict(codigo='EQ-1', nombre='Balanza', responsable_id='')
FORM_CHECK = dict(fecha='2020-01-01', tipo='calibracion', resultado='apto',
                  realizado_por='Lab', referencia='Patrón C-1', certificado='C-1',
                  fecha_proxima='2099-01-01', evaluacion_impacto='', acciones='',
                  etiqueta_actualizada='si', proteccion_intacta='si',
                  observacion_proteccion='')
MISSING = 'Faltan campos obligatorios: etiqueta_actualizada, proteccion_intacta.'


class IdentificationServiceTestCase(ServiceBase):
    def setUp(self):
        super().setUp()
        self.item = equipment.equipment.create(
            db.session, ADMIN, {'codigo': 'EQ-1', 'nombre': 'Balanza'})
        db.session.commit()

    def check(self, **changes):
        result = equipment.checks.create(
            db.session, ADMIN, self.base_check() | ANSWERS | changes, today=TODAY)
        db.session.commit()
        return result

    def test_equipment_identification_and_protection_are_stored_and_editable(self):
        fresh = equipment.equipment.create(db.session, ADMIN, {
            'codigo': 'EQ-2', 'nombre': 'Pie de rey',
            'identificacion_estado': 'Etiqueta verde en la tapa',
            'medidas_proteccion': 'Estuche precintado'})
        db.session.commit()
        self.assertEqual(('Etiqueta verde en la tapa', 'Estuche precintado'),
                         (fresh.identificacion_estado, fresh.medidas_proteccion))
        equipment.equipment.update(db.session, ADMIN, fresh.id, {
            'identificacion_estado': 'Precinto numerado', 'medidas_proteccion': '  '})
        db.session.commit()
        db.session.refresh(fresh)
        self.assertEqual(('Precinto numerado', None),
                         (fresh.identificacion_estado, fresh.medidas_proteccion))
        self.assertEqual((None, None), (self.item.identificacion_estado, self.item.medidas_proteccion))

    def test_new_check_requires_both_answers(self):
        for omitted in ('etiqueta_actualizada', 'proteccion_intacta'):
            with self.subTest(omitted=omitted):
                data = dict(self.base_check(), **ANSWERS)
                del data[omitted]
                with self.assertRaises(ValidationError) as caught:
                    equipment.checks.create(db.session, ADMIN, data, today=TODAY)
                self.assertEqual(f'Faltan campos obligatorios: {omitted}.', caught.exception.message)
                db.session.rollback()
        with self.assertRaises(ValidationError) as caught:
            equipment.checks.create(db.session, ADMIN, dict(
                self.base_check(), etiqueta_actualizada=None, proteccion_intacta=True), today=TODAY)
        self.assertIn('etiqueta_actualizada', caught.exception.message)
        db.session.rollback()
        self.assertEqual(0, db.session.query(ComprobacionEquipo).count())

    def test_a_no_answer_requires_a_non_blank_observation(self):
        for answers in (dict(etiqueta_actualizada=False, proteccion_intacta=True),
                        dict(etiqueta_actualizada=True, proteccion_intacta=False),
                        dict(etiqueta_actualizada=False, proteccion_intacta=False)):
            for observation in ({}, {'observacion_proteccion': '  '},
                                {'observacion_proteccion': None}):
                with self.subTest(answers=answers, observation=observation):
                    with self.assertRaises(ValidationError):
                        equipment.checks.create(db.session, ADMIN, dict(
                            self.base_check(), **answers, **observation), today=TODAY)
                    db.session.rollback()
        self.assertEqual(0, db.session.query(ComprobacionEquipo).count())
        saved = equipment.checks.create(db.session, ADMIN, dict(
            self.base_check(), etiqueta_actualizada=False, proteccion_intacta=True,
            observacion_proteccion=' Etiqueta ilegible, sustituida '), today=TODAY)
        db.session.commit()
        self.assertEqual((False, True, 'Etiqueta ilegible, sustituida'),
                         (saved.etiqueta_actualizada, saved.proteccion_intacta,
                          saved.observacion_proteccion))

    def test_valid_answers_are_stored_without_changing_result_or_next_date(self):
        yes = self.check(**ANSWERS)
        self.assertEqual((True, True, None),
                         (yes.etiqueta_actualizada, yes.proteccion_intacta, yes.observacion_proteccion))
        no = self.check(certificado='CERT-2',
                        etiqueta_actualizada=False, proteccion_intacta=False,
                        observacion_proteccion='Precinto roto',
                        fecha_proxima=TODAY + timedelta(days=400))
        db.session.refresh(no)
        self.assertEqual(('apto', TODAY + timedelta(days=400)),
                         (no.resultado.name, no.fecha_proxima))
        self.assertEqual('apto', equipment.status(db.session, self.item, today=TODAY))

    def test_answers_do_not_open_the_replayed_success_rule(self):
        self.check(resultado='no_apto', fecha_proxima=None,
                   evaluacion_impacto='Lotes', acciones='Revisar')
        success = self.check(certificado='CERT-9', **ANSWERS)
        self.assertIsNotNone(success.id)
        self.check(resultado='no_apto', fecha_proxima=None,
                   evaluacion_impacto='Lotes', acciones='Revisar')
        with self.assertRaises(ValidationError) as caught:
            self.check(certificado='CERT-9', etiqueta_actualizada=False,
                       proteccion_intacta=True, observacion_proteccion='Otra')
        self.assertIn('repite una ya registrada', caught.exception.message)

    def test_historical_rows_keep_empty_values_and_the_database_constraint(self):
        table = ComprobacionEquipo.__table__
        base = dict(equipo_id=self.item.id, fecha=TODAY, tipo='calibracion', resultado='apto',
                    realizado_por='Lab', referencia='Ref', fecha_proxima=TODAY + timedelta(days=1))
        db.session.execute(table.insert().values(base))
        db.session.commit()
        row = db.session.query(ComprobacionEquipo).one()
        self.assertEqual((None, None, None),
                         (row.etiqueta_actualizada, row.proteccion_intacta, row.observacion_proteccion))
        for changes in (dict(etiqueta_actualizada=True),
                        dict(proteccion_intacta=False),
                        dict(observacion_proteccion='Solo observación'),
                        dict(etiqueta_actualizada=False, proteccion_intacta=True),
                        dict(etiqueta_actualizada=True, proteccion_intacta=False,
                             observacion_proteccion=' ')):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError):
                    with db.session.begin_nested():
                        db.session.execute(table.insert().values(base | changes))
        db.session.execute(table.insert().values(base | ANSWERS))
        db.session.execute(table.insert().values(base | dict(
            etiqueta_actualizada=False, proteccion_intacta=True, observacion_proteccion='X')))

    def base_check(self):
        return dict(equipo_id=self.item.id, fecha=TODAY, tipo='calibracion',
                    resultado='apto', realizado_por='Laboratorio',
                    referencia='Patrón trazable C-1', certificado='CERT-1',
                    fecha_proxima=TODAY + timedelta(days=365))


class IdentificationScreensTestCase(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)

    def create_equipment(self, **extra):
        return self.client.post('/equipos/nuevo', data=MASTER | extra)

    def test_equipment_fields_are_set_shown_and_changed_with_the_placeholder(self):
        self.assertEqual(302, self.create_equipment().status_code)
        html = self.client.get('/equipos/1').get_data(as_text=True)
        self.assertEqual(2, html.count('Sin registrar'))
        form = self.client.get('/equipos/1/editar').get_data(as_text=True)
        self.assertIn('name="identificacion_estado"', form)
        self.assertIn('name="medidas_proteccion"', form)
        self.assertEqual(302, self.client.post('/equipos/1/editar', data=MASTER | dict(
            identificacion_estado='Etiqueta verde', medidas_proteccion='Estuche precintado')).status_code)
        html = self.client.get('/equipos/1').get_data(as_text=True)
        self.assertIn('Etiqueta verde', html)
        self.assertIn('Estuche precintado', html)
        self.assertNotIn('Sin registrar', html)
        with self.app.app_context():
            item = db.session.get(EquipoMedicion, 1)
            self.assertEqual(('Etiqueta verde', 'Estuche precintado'),
                             (item.identificacion_estado, item.medidas_proteccion))

    def test_check_without_answers_is_rejected_and_nothing_is_stored(self):
        self.create_equipment()
        for omitted in ('etiqueta_actualizada', 'proteccion_intacta'):
            data = dict(FORM_CHECK)
            data[omitted] = ''
            response = self.client.post('/equipos/1/comprobaciones/nueva', data=data)
            self.assertEqual(200, response.status_code)
            self.assertIn(omitted, response.get_data(as_text=True))
        self.assertEqual(0, self.count(ComprobacionEquipo))

    def test_no_answer_without_observation_is_rejected_then_stored_and_shown(self):
        self.create_equipment()
        data = FORM_CHECK | dict(proteccion_intacta='no')
        response = self.client.post('/equipos/1/comprobaciones/nueva', data=data)
        self.assertEqual(200, response.status_code)
        self.assertIn('observación', response.get_data(as_text=True))
        self.assertEqual(0, self.count(ComprobacionEquipo))
        self.assertEqual(302, self.client.post('/equipos/1/comprobaciones/nueva', data=data | dict(
            observacion_proteccion='Precinto roto')).status_code)
        html = self.client.get('/equipos/1').get_data(as_text=True)
        for text in ('Precinto roto', 'Etiqueta de estado actualizada', 'Protección intacta'):
            self.assertIn(text, html)
        with self.app.app_context():
            check = db.session.query(ComprobacionEquipo).one()
            self.assertEqual((True, False, 'Precinto roto'),
                             (check.etiqueta_actualizada, check.proteccion_intacta,
                              check.observacion_proteccion))
        self.assertIn('Precinto roto', self.client.get('/equipos/comprobaciones/1').get_data(as_text=True))

    def test_historical_check_is_shown_as_not_recorded(self):
        self.create_equipment()
        with self.app.app_context():
            db.session.execute(ComprobacionEquipo.__table__.insert().values(
                equipo_id=1, fecha=date(2020, 1, 1), tipo='calibracion', resultado='apto',
                realizado_por='Lab', referencia='Ref', fecha_proxima=date(2099, 1, 1)))
            db.session.commit()
        for url in ('/equipos/1', '/equipos/comprobaciones/1'):
            self.assertIn('No registrado', self.client.get(url).get_data(as_text=True))


class IdentificationMcpTestCase(McpDbCase):
    async def test_equipment_fields_are_written_and_read(self):
        actor = mcp_actor()
        created = await self.call(actor, 'qms_create', {'module': 'equipos_medicion', 'data': {
            'codigo': 'EQ-7', 'nombre': 'Balanza', 'identificacion_estado': 'Etiqueta verde',
            'medidas_proteccion': 'Estuche'}})
        self.assertFalse(created.is_error, created.content)
        item_id = created.structured_content['id']
        updated = await self.call(actor, 'qms_update', {
            'module': 'equipos_medicion', 'id': item_id,
            'data': {'medidas_proteccion': 'Estuche precintado'}})
        self.assertFalse(updated.is_error, updated.content)
        got = (await self.call(actor, 'qms_get', {'module': 'equipos_medicion', 'id': item_id})
               ).structured_content
        self.assertEqual(('Etiqueta verde', 'Estuche precintado'),
                         (got['identificacion_estado'], got['medidas_proteccion']))

    async def test_check_answers_are_required_validated_stored_and_read(self):
        actor = mcp_actor()
        item_id = self.seed('equipos_medicion')
        base = {k: v for k, v in SEEDS['comprobaciones_equipo'].items()
                if k not in ('etiqueta_actualizada', 'proteccion_intacta')} | {'equipo_id': item_id}

        async def create(values):
            return await self.call(actor, 'qms_create', {
                'module': 'comprobaciones_equipo', 'data': values})

        missing = await create(base)
        self.assertTrue(missing.is_error)
        self.assertIn(MISSING, missing.content[0].text)
        no_note = await create(base | dict(etiqueta_actualizada=True, proteccion_intacta=False))
        self.assertTrue(no_note.is_error)
        listed = await self.call(actor, 'qms_list', {
            'module': 'comprobaciones_equipo', 'filters': {'equipo_id': item_id}})
        self.assertEqual(0, listed.structured_content['total'])
        ok = await create(base | dict(etiqueta_actualizada=True, proteccion_intacta=False,
                                      observacion_proteccion='Precinto roto'))
        self.assertFalse(ok.is_error, ok.content)
        got = (await self.call(actor, 'qms_get', {
            'module': 'comprobaciones_equipo', 'id': ok.structured_content['id']})).structured_content
        self.assertEqual((True, False, 'Precinto roto'),
                         (got['etiqueta_actualizada'], got['proteccion_intacta'],
                          got['observacion_proteccion']))
        refused = await self.call(actor, 'qms_update', {
            'module': 'comprobaciones_equipo', 'id': got['id'],
            'data': {'observacion_proteccion': 'Cambiada'}})
        self.assertTrue(refused.is_error)


class IdentificationMigrationTestCase(TestCase):
    """The revision on SQLite; PostgreSQL runs through the migration chain tests."""

    def test_additive_upgrade_keeps_history_enforces_the_rule_and_round_trips(self):
        path = Path(__file__).resolve().parents[1] / (
            'migrations/versions/b7d9f1a3c5e8_equipment_identification_protection.py')
        spec = importlib.util.spec_from_file_location('identification_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('a4c6e8f0b2d5', migration.down_revision)
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            run = connection.exec_driver_sql
            run('CREATE TABLE equipos_medicion (id INTEGER PRIMARY KEY, codigo TEXT)')
            run('CREATE TABLE comprobaciones_equipo (id INTEGER PRIMARY KEY, equipo_id INTEGER NOT NULL)')
            run("INSERT INTO equipos_medicion VALUES (1, 'EQ-1')")
            run('INSERT INTO comprobaciones_equipo VALUES (1, 1)')
            run('CREATE TABLE certificates (check_id INTEGER REFERENCES comprobaciones_equipo(id) ON DELETE RESTRICT)')
            run('INSERT INTO certificates VALUES (1)')
            with patch.object(migration, 'op', Operations(MigrationContext.configure(connection))):
                migration.upgrade()
                self.assertEqual([(1, 1, None, None, None)],
                                 run('SELECT * FROM comprobaciones_equipo').fetchall())
                self.assertEqual([(1, 'EQ-1', None, None)], run('SELECT * FROM equipos_medicion').fetchall())
                self.assertEqual([(1,)], run('SELECT * FROM certificates').fetchall())
                for sql in ('INSERT INTO comprobaciones_equipo VALUES (2, 1, 1, NULL, NULL)',
                            'INSERT INTO comprobaciones_equipo VALUES (2, 1, NULL, 1, NULL)',
                            "INSERT INTO comprobaciones_equipo VALUES (2, 1, NULL, NULL, 'x')",
                            'INSERT INTO comprobaciones_equipo VALUES (2, 1, 1, 0, NULL)',
                            "INSERT INTO comprobaciones_equipo VALUES (2, 1, 0, 1, ' ')"):
                    with self.subTest(sql=sql), self.assertRaises(IntegrityError), connection.begin_nested():
                        run(sql)
                run('INSERT INTO comprobaciones_equipo VALUES (2, 1, 1, 1, NULL)')
                run("INSERT INTO comprobaciones_equipo VALUES (3, 1, 0, 1, 'Etiqueta ilegible')")
                run('DELETE FROM comprobaciones_equipo WHERE id > 1')
                migration.downgrade()
                self.assertEqual([(1, 1)], run('SELECT * FROM comprobaciones_equipo').fetchall())
                self.assertEqual([(1, 'EQ-1')], run('SELECT * FROM equipos_medicion').fetchall())
                migration.upgrade()
