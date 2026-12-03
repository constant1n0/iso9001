"""Independent T2 (S1/S3/S6) boundary and lock-order regressions; SQLite."""
from datetime import date
import unittest
from unittest.mock import patch

from sqlalchemy import event

from app.extensions import db
from app.models import EquipoMedicion, RoleEnum
from app.services import equipment
from app.services.errors import ValidationError
from mcp_support import McpDbCase, SEEDS, mcp_actor
from register_routes import RegisterRoutesBase
from test_communication_independent import hashes
from test_equipment_screens import CHECK, MASTER

SELF = 'El equipo patrón no puede ser el mismo equipo que se comprueba.'
UNKNOWN = 'El campo «patron_id» no corresponde a ningún equipo.'
RETIRED = 'El equipo patrón está retirado.'
UNFIT = 'El equipo patrón debe tener una última comprobación apta en la fecha indicada o anterior.'
FAILED = dict(resultado='no_apto', fecha_proxima=None, evaluacion_impacto='Lote revisado', acciones='Recomprobar')


class IndependentT2(McpDbCase):
    def setUp(self):
        super().setUp()
        for n in range(1, 4):
            self.seed('equipos_medicion', codigo=f'EQ-{n}')

    async def create(self, **kw):
        return await self.call(mcp_actor(), 'qms_create', {
            'module': 'comprobaciones_equipo', 'data': SEEDS['comprobaciones_equipo'] | kw})

    async def reject(self, expected, **kw):
        before = hashes()
        result = await self.create(**kw)
        self.assertTrue(result.is_error, result.content)
        self.assertEqual('Error executing tool qms_create: ' + expected, result.content[0].text)
        self.assertEqual(before, hashes())

    async def test_temporal_chain_and_exact_rejections(self):
        for standard, message in ((1, SELF), (999, UNKNOWN), (0, UNKNOWN), (-1, UNKNOWN), (2, UNFIT)):
            await self.reject(message, patron_id=standard)
        for value in (True, '2', 2.5, [], {}):
            await self.reject('El campo «patron_id» debe ser un número entero.', patron_id=value)
        self.seed('comprobaciones_equipo', equipo_id=2, fecha='2020-01-02')
        await self.reject(UNFIT, patron_id=2)
        result = await self.create(patron_id=2, fecha='2020-01-02')
        self.assertFalse(result.is_error, result.content)
        # A failure on the same day takes priority over the earlier success.
        self.assertFalse((await self.create(equipo_id=2, fecha='2020-01-02', **FAILED)).is_error)
        await self.reject(UNFIT, patron_id=2, fecha='2020-01-02')
        self.seed('comprobaciones_equipo', equipo_id=2, fecha='2020-01-03', referencia='Nueva referencia')
        await self.reject(UNFIT, patron_id=2, fecha='2020-01-02')
        self.assertFalse((await self.create(patron_id=2, fecha='2020-01-03')).is_error)
        # A traceable standard may itself cite a standard.
        self.assertFalse((await self.create(equipo_id=3, patron_id=1, fecha='2020-01-03')).is_error)
        equipment.equipment.update(db.session, self.cli(), 2, {'retirado': True})
        db.session.commit()
        await self.reject(RETIRED, patron_id=2, fecha='2020-01-03')
        row = await self.call(mcp_actor(), 'qms_get', {'module': 'comprobaciones_equipo', 'id': 1})
        self.assertFalse(row.is_error)
        for filters in ({'patron_id': 999}, {'equipo_id': 999}, {'patron_id': 2, 'equipo_id': 3},
                        {'patron_id': 0}, {'equipo_id': -1}):
            result = await self.call(mcp_actor(), 'qms_list',
                                     {'module': 'comprobaciones_equipo', 'filters': filters})
            self.assertFalse(result.is_error, result.content)
            self.assertEqual(([], 0), (result.structured_content['items'], result.structured_content['total']))

    async def test_lock_order_and_history_reads_follow_both_locks(self):
        self.seed('comprobaciones_equipo', equipo_id=1)
        self.seed('comprobaciones_equipo', equipo_id=2)
        lock = equipment._lock
        latest = equipment.latest
        for checked, standard in ((1, 2), (2, 1)):
            trace = []

            def locking(session, identity):
                trace.append(('lock', identity))
                return lock(session, identity)

            def reading(session, identity, **kw):
                trace.append(('read', identity, kw.get('on_or_before')))
                return latest(session, identity, **kw)

            with patch.object(equipment, '_lock', side_effect=locking), \
                    patch.object(equipment, 'latest', side_effect=reading):
                result = await self.create(equipo_id=checked, patron_id=standard)
            self.assertFalse(result.is_error, result.content)
            self.assertEqual([('lock', 1), ('lock', 2), ('read', standard, date(2020, 1, 1)),
                              ('read', checked, None)], trace)
        # A real ORM call must ask the database for a refreshed, exclusive row lock.
        statements = []

        def observe(state):
            if state.is_select and state.statement._for_update_arg is not None:
                statements.append((state.statement, state.execution_options))

        session = db.session()
        event.listen(session, 'do_orm_execute', observe)
        try:
            equipment._lock(session, 2)
            equipment.equipment.update(session, self.cli(), 2, {'retirado': True})
        finally:
            event.remove(session, 'do_orm_execute', observe)
        self.assertEqual(2, len(statements))
        for statement, options in statements:
            self.assertFalse(statement._for_update_arg.read)
            self.assertTrue(options['populate_existing'])
        db.session.commit()

    async def test_stale_identity_map_does_not_hide_retirement(self):
        self.seed('comprobaciones_equipo', equipo_id=2)
        stale = db.session.get(EquipoMedicion, 2)
        self.assertFalse(stale.retirado)
        db.session.execute(EquipoMedicion.__table__.update().where(EquipoMedicion.id == 2).values(retirado=True))
        # Core UPDATE models another writer; populate_existing must overwrite the cached object.
        before = hashes()
        with self.assertRaises(ValidationError) as caught:
            equipment.checks.create(db.session, self.cli(), SEEDS['comprobaciones_equipo'] | {
                'fecha': date(2020, 1, 1), 'fecha_proxima': date(2099, 1, 1), 'patron_id': 2},
                today=date(2020, 1, 1))
        self.assertEqual(RETIRED, caught.exception.message)
        self.assertEqual(before, hashes())
        self.assertTrue(stale.retirado)
        db.session.rollback()


class IndependentT2Web(RegisterRoutesBase):
    def test_bad_values_and_optional_browser_roundtrip(self):
        self.login(RoleEnum.ADMINISTRADOR)
        for code in ('EQ-1', 'EQ-2'):
            self.assertEqual(302, self.client.post('/equipos/nuevo', data=MASTER | {'codigo': code}).status_code)
        for value, message in (('1', SELF), ('999', UNKNOWN), ('0', UNKNOWN), ('-1', UNKNOWN),
                               ('2', UNFIT), ('bad', 'Invalid Choice')):
            with self.app.app_context():
                before = hashes()
            response = self.client.post('/equipos/1/comprobaciones/nueva', data=CHECK | {'patron_id': value})
            self.assertEqual(200, response.status_code)
            if value != 'bad':
                self.assertIn(message, response.get_data(as_text=True))
            with self.app.app_context():
                self.assertEqual(before, hashes())
        # An explicit empty selection is not a request for an unknown equipment.
        self.assertEqual(302, self.client.post('/equipos/1/comprobaciones/nueva',
                                               data=CHECK | {'patron_id': ''}).status_code)


class IndependentT2Migration(unittest.TestCase):
    def test_real_legacy_schema_constraints_and_data_survive_roundtrip(self):
        import hashlib
        import importlib.util
        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        from sqlalchemy import create_engine, inspect
        from sqlalchemy.exc import IntegrityError
        import test_auth_bootstrap as bootstrap
        root = bootstrap.PROJECT_ROOT / 'migrations/versions'

        def load(name):
            spec = importlib.util.spec_from_file_location(name, root / name)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        equipment_migration = load('d7f9a1b3c5e7_add_equipment_calibration.py')
        certificate = load('f3b5d7e9a1c4_equipment_certificates.py')
        standard = load('a4c6e8f0b2d5_equipment_standard.py')
        self.assertEqual('f3b5d7e9a1c4', standard.down_revision)
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        with engine.begin() as conn:
            conn.exec_driver_sql('PRAGMA foreign_keys=ON')
            for table in ('users', 'personas'):
                conn.exec_driver_sql(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY)')
            ops = Operations(MigrationContext.configure(conn))
            for module in (equipment_migration, certificate):
                with patch.object(module, 'op', ops):
                    module.upgrade()
            conn.exec_driver_sql("INSERT INTO equipos_medicion(id,codigo,nombre) "
                                 "VALUES (1,'E-1','Balanza'),(2,'P-2','Patrón')")
            conn.exec_driver_sql("INSERT INTO comprobaciones_equipo(id,equipo_id,fecha,tipo,resultado,"
                                 "realizado_por,referencia,certificado,fecha_proxima) VALUES "
                                 "(1,1,'2020-01-01','calibracion','apto','Lab','R-1','C-1','2099-01-01')")
            conn.exec_driver_sql("INSERT INTO equipment_check_certificates(id,check_id,attachment_path,"
                                 "attachment_name,attachment_size,attachment_sha256,attachment_mime) VALUES "
                                 "(1,1,'" + 'a' * 32 + "','cert.pdf',10,'" + 'b' * 64 + "','application/pdf')")
            tables = inspect(conn).get_table_names()
            columns = {t: [c['name'] for c in inspect(conn).get_columns(t)] for t in tables}

            def rows():
                return [(t, conn.exec_driver_sql('SELECT ' + ','.join(columns[t]) + ' FROM ' + t
                                                 + ' ORDER BY id').fetchall()) for t in tables]

            def dump():
                return hashlib.sha256('\n'.join(conn.connection.driver_connection.iterdump()).encode()).hexdigest()

            before = rows()
            with patch.object(standard, 'op', ops):
                standard.upgrade()
                self.assertEqual(before, rows())
                self.assertEqual([(None,)], conn.exec_driver_sql(
                    'SELECT patron_id FROM comprobaciones_equipo').fetchall())
                col = next(c for c in inspect(conn).get_columns('comprobaciones_equipo')
                           if c['name'] == 'patron_id')
                self.assertTrue(col['nullable'])
                self.assertIn(['patron_id'], [i['column_names']
                                              for i in inspect(conn).get_indexes('comprobaciones_equipo')])
                fk = [r for r in conn.exec_driver_sql('PRAGMA foreign_key_list(comprobaciones_equipo)')
                      if r[3] == 'patron_id']
                self.assertEqual(1, len(fk))
                self.assertEqual('RESTRICT', fk[0][6])
                for sql in ('UPDATE comprobaciones_equipo SET patron_id=1',
                            'UPDATE comprobaciones_equipo SET patron_id=999'):
                    old = dump()
                    with self.assertRaises(IntegrityError), conn.begin_nested():
                        conn.exec_driver_sql(sql)
                    self.assertEqual(old, dump())
                conn.exec_driver_sql('UPDATE comprobaciones_equipo SET patron_id=2')
                old = dump()
                with self.assertRaises(IntegrityError), conn.begin_nested():
                    conn.exec_driver_sql('DELETE FROM equipos_medicion WHERE id=2')
                self.assertEqual(old, dump())
                conn.exec_driver_sql('UPDATE comprobaciones_equipo SET patron_id=NULL')
                self.assertEqual(before, rows())
                standard.downgrade()
                self.assertEqual(before, rows())
                self.assertEqual(columns, {t: [c['name'] for c in inspect(conn).get_columns(t)] for t in tables})
                standard.upgrade()
                self.assertEqual(before, rows())
