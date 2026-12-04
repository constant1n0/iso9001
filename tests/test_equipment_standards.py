"""Traceable standards through public web/MCP interfaces and migration constraints."""
import importlib.util
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import RoleEnum
from mcp_support import McpDbCase, SEEDS, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes
from test_equipment_screens import CHECK, MASTER

UNKNOWN = 'El campo «patron_id» no corresponde a ningún equipo.'
SELF = 'El equipo patrón no puede ser el mismo equipo que se comprueba.'
RETIRED = 'El equipo patrón está retirado.'
UNFIT = 'El equipo patrón debe tener una última comprobación apta en la fecha indicada o anterior.'
NEW = '/equipos/1/comprobaciones/nueva'
FAIL = dict(resultado='no_apto', fecha_proxima='', evaluacion_impacto='Reviewed', acciones='Recheck')


class StandardWebTests(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)
        for code in ('EQ-1', 'STD-2'):
            self.assertEqual(302, self.client.post('/equipos/nuevo', data=MASTER | {'codigo': code}).status_code)

    def state(self):
        with self.app.app_context():
            return hashes()

    def standard_check(self, **changes):
        self.assertEqual(302, self.client.post('/equipos/2/comprobaciones/nueva', data=CHECK | changes).status_code)

    def reject(self, standard, message, **changes):
        before = self.state()
        response = self.client.post(NEW, data=CHECK | {'patron_id': str(standard)} | changes)
        self.assertEqual(200, response.status_code)
        self.assertIn(message, response.get_data(as_text=True))
        self.assertEqual(before, self.state())

    def test_optional_standard_preserves_web_create_and_history(self):
        response = self.client.post(NEW, data=CHECK)
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.endswith('/equipos/1'))
        html = self.client.get('/equipos/1').get_data(as_text=True)
        for text in ('Lab', 'Patrón C-1', 'C-1', '1 comprobaciones'):
            self.assertIn(text, html)

    def test_valid_standard_is_offered_and_shown_in_both_directions(self):
        self.standard_check()
        html = self.client.get(NEW).get_data(as_text=True)
        self.assertIn('name="patron_id"', html)
        self.assertIn('value="2">STD-2', html)
        self.assertNotIn('value="1">EQ-1', html)
        self.assertEqual(302, self.client.post(NEW, data=CHECK | {'patron_id': '2'}).status_code)
        html = self.client.get('/equipos/1').get_data(as_text=True)
        self.assertIn('Equipo patrón', html)
        self.assertIn('href="/equipos/2">STD-2', html)
        html = self.client.get('/equipos/2').get_data(as_text=True)
        self.assertIn('Utilizado como patrón en', html)
        self.assertIn('href="/equipos/comprobaciones/2"', html)
        detail = self.client.get('/equipos/comprobaciones/2')
        self.assertEqual(200, detail.status_code)
        self.assertIn('STD-2', detail.get_data(as_text=True))
        self.assertEqual(404, self.client.get('/equipos/comprobaciones/999').status_code)
        self.assertEqual(302, self.app.test_client().get('/equipos/comprobaciones/2').status_code)

    def test_standard_uses_are_bounded_to_the_twenty_most_recent(self):
        self.standard_check()
        for _ in range(21):
            self.assertEqual(302, self.client.post(NEW, data=CHECK | {'patron_id': '2'}).status_code)
        html = self.client.get('/equipos/2').get_data(as_text=True)
        uses = html.split('Utilizado como patrón en', 1)[1]
        self.assertEqual(20, uses.count('href="/equipos/comprobaciones/'))
        self.assertIn('href="/equipos/comprobaciones/22"', uses)
        self.assertNotIn('href="/equipos/comprobaciones/2"', uses)
        self.assertIn('Se muestran las 20 más recientes de 21.', uses)
        few = self.client.get('/equipos/1').get_data(as_text=True)
        self.assertNotIn('Utilizado como patrón en', few)

    def test_self_reference_is_rejected_atomically(self):
        self.standard_check()
        self.reject(1, SELF)

    def test_retired_standard_is_rejected_atomically(self):
        self.standard_check()
        self.assertEqual(302, self.client.post('/equipos/2/editar', data=MASTER | {
            'codigo': 'STD-2', 'retirado': 'y'}).status_code)
        self.reject(2, RETIRED)

    def test_latest_failure_on_check_date_is_rejected_atomically(self):
        self.standard_check()
        self.standard_check(**FAIL)
        self.reject(2, UNFIT)

    def test_no_check_on_or_before_date_is_rejected_atomically(self):
        self.reject(2, UNFIT)

    def test_later_success_does_not_validate_an_earlier_check(self):
        self.standard_check(**FAIL)
        self.standard_check(fecha='2020-01-02')
        self.reject(2, UNFIT)
        self.assertEqual(302, self.client.post(NEW, data=CHECK | {
            'fecha': '2020-01-02', 'patron_id': '2'}).status_code)

    def test_unknown_standard_is_rejected_atomically(self):
        self.reject(999, UNKNOWN)

    def test_historical_success_is_used_even_after_a_later_failure(self):
        self.standard_check()
        self.standard_check(fecha='2020-01-02', **FAIL)
        self.assertEqual(302, self.client.post(NEW, data=CHECK | {'patron_id': '2'}).status_code)

    def test_deletion_is_refused_and_withdrawal_preserves_the_citation(self):
        self.standard_check()
        self.assertEqual(302, self.client.post(NEW, data=CHECK | {'patron_id': '2'}).status_code)
        before = self.state()
        response = self.client.post('/equipos/2/eliminar', follow_redirects=True)
        self.assertEqual(200, response.status_code)
        self.assertIn('No se puede eliminar un equipo con comprobaciones', response.get_data(as_text=True))
        self.assertEqual(before, self.state())
        self.assertEqual(302, self.client.post('/equipos/2/editar', data=MASTER | {
            'codigo': 'STD-2', 'retirado': 'y'}).status_code)
        self.assertIn('STD-2', self.client.get('/equipos/1').get_data(as_text=True))
        self.assertIn('Utilizado como patrón en', self.client.get('/equipos/2').get_data(as_text=True))
        self.reject(2, RETIRED)


class StandardMcpTests(McpDbCase):
    async def create(self, **changes):
        return await self.call(mcp_actor(), 'qms_create', {'module': 'comprobaciones_equipo',
            'data': SEEDS['comprobaciones_equipo'] | changes})

    async def test_optional_standard_preserves_mcp_create_and_list(self):
        self.seed('equipos_medicion')
        result = await self.create()
        self.assertFalse(result.is_error, result.content)
        self.assertIsNone(result.structured_content['patron_id'])
        listed = await self.call(mcp_actor(), 'qms_list', {'module': 'comprobaciones_equipo',
            'filters': {'equipo_id': 1}})
        self.assertFalse(listed.is_error, listed.content)
        self.assertEqual(1, listed.structured_content['total'])
        row, = listed.structured_content['items']
        for key in ('equipo_id', 'fecha', 'referencia', 'patron_id', 'certificate'):
            self.assertEqual(result.structured_content[key], row[key])
        explicit_null = await self.create(patron_id=None)
        self.assertFalse(explicit_null.is_error, explicit_null.content)
        self.assertIsNone(explicit_null.structured_content['patron_id'])

    async def test_mcp_create_get_list_standard_filters_and_immutability(self):
        self.seed('equipos_medicion')
        self.seed('equipos_medicion', codigo='STD-2')
        self.seed('comprobaciones_equipo', equipo_id=2)
        result = await self.create(patron_id=2)
        self.assertFalse(result.is_error, result.content)
        identity = result.structured_content['id']
        for tool, args in (('qms_get', {'id': identity}), ('qms_list', {
                'filters': {'patron_id': 2, 'equipo_id': 1}})):
            result = await self.call(mcp_actor(), tool, {'module': 'comprobaciones_equipo'} | args)
            self.assertFalse(result.is_error, result.content)
            row = result.structured_content if tool == 'qms_get' else result.structured_content['items'][0]
            self.assertEqual(2, row['patron_id'])
        for key in ('patron_id', 'equipo_id'):
            for value in (999, 0, -1, 2**80):
                result = await self.call(mcp_actor(), 'qms_list', {'module': 'comprobaciones_equipo',
                    'filters': {key: value}})
                self.assertFalse(result.is_error, result.content)
                self.assertEqual(([], 0), (result.structured_content['items'], result.structured_content['total']))
        before = hashes()
        result = await self.call(mcp_actor(), 'qms_update', {'module': 'comprobaciones_equipo',
            'id': identity, 'data': {'patron_id': None}})
        self.assertTrue(result.is_error)
        self.assertEqual('Error executing tool qms_update: Las comprobaciones no se modifican ni se eliminan; registra una nueva.', result.content[0].text)
        self.assertEqual(before, hashes())

    async def test_mcp_validation_errors_are_exact_and_atomic(self):
        self.seed('equipos_medicion')
        self.seed('equipos_medicion', codigo='STD-2')
        self.seed('equipos_medicion', codigo='STD-3', retirado=True)
        self.seed('equipos_medicion', codigo='STD-4')
        failed = await self.create(equipo_id=4, resultado='no_apto', fecha_proxima=None,
                                   evaluacion_impacto='Reviewed', acciones='Recheck')
        self.assertFalse(failed.is_error, failed.content)
        self.seed('comprobaciones_equipo', equipo_id=4, fecha='2020-01-02')
        for value, message in ((1, SELF), (999, UNKNOWN), (0, UNKNOWN), (2**80, UNKNOWN),
                               (3, RETIRED), (2, UNFIT), (4, UNFIT)):
            with self.subTest(value=value):
                before = hashes()
                result = await self.create(patron_id=value)
                self.assertTrue(result.is_error, result.content)
                self.assertEqual('Error executing tool qms_create: ' + message, result.content[0].text)
                self.assertEqual(before, hashes())


class StandardMigrationTests(TestCase):
    def test_additive_upgrade_constraints_and_round_trip(self):
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/a4c6e8f0b2d5_equipment_standard.py'
        spec = importlib.util.spec_from_file_location('standard_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('f3b5d7e9a1c4', migration.down_revision)
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql('PRAGMA foreign_keys=ON')
            connection.exec_driver_sql('CREATE TABLE equipos_medicion (id INTEGER PRIMARY KEY)')
            connection.exec_driver_sql('CREATE TABLE comprobaciones_equipo (id INTEGER PRIMARY KEY, equipo_id INTEGER NOT NULL)')
            connection.exec_driver_sql('INSERT INTO equipos_medicion VALUES (1), (2)')
            connection.exec_driver_sql('INSERT INTO comprobaciones_equipo VALUES (1, 1)')
            connection.exec_driver_sql('CREATE TABLE certificates (check_id INTEGER REFERENCES comprobaciones_equipo(id) ON DELETE RESTRICT)')
            connection.exec_driver_sql('INSERT INTO certificates VALUES (1)')
            with patch.object(migration, 'op', Operations(MigrationContext.configure(connection))):
                migration.upgrade()
                self.assertEqual([(1, 1, None)], connection.exec_driver_sql('SELECT * FROM comprobaciones_equipo').fetchall())
                fk, = connection.exec_driver_sql('PRAGMA foreign_key_list(comprobaciones_equipo)').fetchall()
                self.assertEqual('RESTRICT', fk[6])
                self.assertEqual([(1,)], connection.exec_driver_sql('SELECT * FROM certificates').fetchall())
                for sql in ('INSERT INTO comprobaciones_equipo VALUES (2, 1, 1)',
                            'INSERT INTO comprobaciones_equipo VALUES (2, 1, 999)'):
                    with self.assertRaises(IntegrityError), connection.begin_nested():
                        connection.exec_driver_sql(sql)
                connection.exec_driver_sql('INSERT INTO comprobaciones_equipo VALUES (2, 1, 2)')
                with self.assertRaises(IntegrityError), connection.begin_nested():
                    connection.exec_driver_sql('DELETE FROM equipos_medicion WHERE id=2')
                migration.downgrade()
                self.assertEqual([(1, 1), (2, 1)], connection.exec_driver_sql('SELECT * FROM comprobaciones_equipo').fetchall())
                migration.upgrade()
