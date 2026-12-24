"""Independent T1 probes: S1 leadership scope, S2, S3 and refined S5."""
import importlib.util
import json
from datetime import date
from pathlib import Path
from unittest.mock import patch
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from register_routes import RegisterRoutesBase
from mcp_support import McpDbCase, mcp_actor
from test_communication_independent import BrowserForm, hashes
from app.extensions import db
from app.models import AuditLog, LeadershipEvidence, RoleEnum
from app.services import leadership, people, roles_responsibilities
from app.services.actor import Actor
from app.services.errors import PermissionDenied

PAYLOAD = dict(date='2020-01-02', person_id=1, subclause='5.1.1 a', description='Original')
ADMIN = RoleEnum.ADMINISTRADOR


class IndependentWeb(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.seed_with(roles_responsibilities, {'rol': 'Director', 'alta_direccion': True})
        self.seed_with(people, {'nombre': 'Leader', 'rol_ids': [1]})
        self.login(ADMIN)
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=PAYLOAD).status_code)

    def state(self):
        with self.app.app_context():
            return hashes()

    def test_s5_anonymous_routes_and_csrf_both_forms(self):
        before = self.state()
        for path in ('/liderazgo/', '/liderazgo/1', '/liderazgo/alta-direccion',
                     '/liderazgo/cobertura', '/liderazgo/nueva', '/liderazgo/1/anular'):
            response = self.app.test_client().get(path)
            self.assertEqual(302, response.status_code)
            self.assertIn('/login', response.location)
            self.assertEqual(before, self.state())
        for path, data in (('/liderazgo/nueva', PAYLOAD), ('/liderazgo/1/anular', {'reason': 'Duplicate'})):
            response = self.app.test_client().post(path, data=data)
            self.assertEqual(302, response.status_code)
            self.assertIn('/login', response.location)
            self.assertEqual(before, self.state())
        self.app.config['WTF_CSRF_ENABLED'] = True
        for path, data in (('/liderazgo/nueva', PAYLOAD), ('/liderazgo/1/anular', {'reason': 'Duplicate'})):
            for token in ({}, {'csrf_token': 'forged'}):
                before = self.state()
                response = self.client.post(path, data=data | token)
                self.assertEqual(400, response.status_code)
                self.assertEqual({'message': 'Solicitud inválida'}, response.get_json())
                self.assertEqual(before, self.state())
            parser = BrowserForm()
            parser.feed(self.client.get(path).get_data(as_text=True))
            self.assertTrue(parser.values.get('csrf_token'))
            self.assertEqual(302, self.client.post(path, data=data | {
                'csrf_token': parser.values['csrf_token']}).status_code)

    def test_s2_s3_multiple_roles_freeze_annulled_reads_audit(self):
        self.seed_with(roles_responsibilities, {'rol': 'Other director', 'alta_direccion': True})
        self.seed_with(people, {'nombre': 'Inactive', 'activo': False, 'rol_ids': [1, 2]})
        self.seed_with(people, {'nombre': 'Not management'})
        with self.app.app_context():
            who = Actor(1, 'probe', ADMIN, 'web', reason="Motivo de prueba")
            people.update(db.session, who, 1, {'rol_ids': [1, 2]})
            db.session.commit()
            self.assertEqual([1], [p.id for p in leadership.top_management(db.session, who)])
            original = leadership.audit.snapshot(db.session.get(LeadershipEvidence, 1))
            people.update(db.session, who, 1, {'activo': False, 'rol_ids': []})
            roles_responsibilities.update(db.session, who, 1, {'alta_direccion': False})
            db.session.commit()
            self.assertEqual([], leadership.top_management(db.session, who))
            self.assertEqual(original, leadership.audit.snapshot(db.session.get(LeadershipEvidence, 1)))
        self.assertEqual(302, self.client.post('/liderazgo/1/anular', data={'reason': 'Duplicate'}).status_code)
        with self.app.app_context():
            evidence = AuditLog.query.filter_by(entity_type='leadership_evidence').one()
            annulment = AuditLog.query.filter_by(entity_type='leadership_annulments').one()
            self.assertEqual(('create', 'web', 1), (evidence.action, evidence.channel, evidence.actor_user_id))
            self.assertEqual([], evidence.after['review_ids'])
            self.assertEqual('Duplicate', annulment.after['reason'])
            self.assertEqual(original, leadership.audit.snapshot(db.session.get(LeadershipEvidence, 1)))
            for channel in ('mcp', 'cli', 'system'):
                before = hashes()
                with self.assertRaises(PermissionDenied):
                    leadership.annul(db.session, Actor(1, 'probe', ADMIN, channel, reason="Motivo de prueba"), 1, 'No')
                self.assertEqual(before, hashes())
        for role in RoleEnum:
            self.login(role)
            for path in ('/liderazgo/', '/liderazgo/1'):
                html = self.client.get(path)
                self.assertEqual(200, html.status_code)
                self.assertIn('Anulada', html.get_data(as_text=True))
                self.assertIn('Original', html.get_data(as_text=True))

    def test_s3_existing_deletes_cannot_break_citations(self):
        from app.services import management_reviews, quality_objectives
        self.seed_with(management_reviews.reviews, {'fecha': date(2020, 1, 2),
            'periodo_desde': date(2020, 1, 1), 'periodo_hasta': date(2020, 1, 2)})
        self.seed_with(quality_objectives.objectives, {'titulo': 'Target', 'indicador': '%',
            'meta': 95, 'sentido': 'mayor_igual', 'responsable_id': 1, 'fecha_inicio': date(2020, 1, 1),
            'fecha_limite': date(2020, 12, 31), 'frecuencia': 'mensual'})
        with self.app.app_context():
            db.session.execute(db.text('PRAGMA foreign_keys=ON'))
            db.session.commit()
        self.assertEqual(302, self.client.post('/liderazgo/nueva', data=PAYLOAD | {
            'review_ids': ['1'], 'objective_ids': ['1']}).status_code)
        for annul in (False, True):
            if annul:
                self.assertEqual(302, self.client.post('/liderazgo/2/anular', data={'reason': 'Duplicate'}).status_code)
            for path in ('/revisiones-direccion/1/eliminar', '/objetivos-calidad/1/eliminar', '/personas/1/eliminar'):
                before = self.state()
                response = self.client.post(path)
                self.assertEqual(302, response.status_code)
                self.assertEqual(before, self.state())
            html = self.client.get('/liderazgo/2').get_data(as_text=True)
            self.assertIn('href="/revisiones-direccion/1"', html)
            self.assertIn('href="/objetivos-calidad/1"', html)

    def test_s3_sqlite_migration_defaults_checks_restrict_roundtrip(self):
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            'leadership_migration', root / 'migrations/versions/d1f3a5c7e9b2_add_leadership.py')
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual('c0e2f4a6b8d1', migration.down_revision)
        engine = create_engine('sqlite:///:memory:')
        with engine.begin() as conn:
            conn.exec_driver_sql('PRAGMA foreign_keys=ON')
            for table, pk in (('users', 'id'), ('roles_responsabilidades', 'id_rol'), ('personas', 'id'),
                              ('revisiones_direccion', 'id'), ('communication_log', 'id'), ('objetivos_calidad', 'id')):
                conn.exec_driver_sql(f'CREATE TABLE {table} ({pk} INTEGER PRIMARY KEY, label TEXT)')
                conn.exec_driver_sql(f"INSERT INTO {table} VALUES (1,'legacy')")
            raw = conn.connection.driver_connection

            def state():
                import hashlib
                return hashlib.sha256('\n'.join(raw.iterdump()).encode()).hexdigest()

            before = state()
            with patch.object(migration, 'op', Operations(MigrationContext.configure(conn))):
                migration.upgrade()
                self.assertEqual([(0,)], conn.exec_driver_sql('SELECT alta_direccion FROM roles_responsabilidades').all())
                checks = inspect(conn).get_check_constraints('leadership_evidence')
                self.assertTrue(any('CAST(subclause AS TEXT)' in c['sqltext'] for c in checks))
                for table in ('leadership_reviews', 'leadership_communications', 'leadership_objectives'):
                    for fk in inspect(conn).get_foreign_keys(table):
                        self.assertEqual('RESTRICT', fk['options']['ondelete'])
                        self.assertEqual('RESTRICT', fk['options']['onupdate'])
                conn.exec_driver_sql("INSERT INTO leadership_evidence (id,date,person_id,subclause,description) "
                                     "VALUES (1,'2020-01-02',1,'5.1.1 a','Original')")
                for table in ('leadership_reviews', 'leadership_communications', 'leadership_objectives'):
                    conn.exec_driver_sql(f'INSERT INTO {table} VALUES (1,1)')
                conn.exec_driver_sql("INSERT INTO leadership_annulments (evidence_id,reason) VALUES (1,'Duplicate')")
                for sql in ("UPDATE leadership_evidence SET subclause='5.1.1 k'",
                            "UPDATE leadership_evidence SET description=' '",
                            "UPDATE leadership_annulments SET reason=' '",
                            "INSERT INTO leadership_annulments (evidence_id,reason) VALUES (1,'Again')",
                            'DELETE FROM personas', 'DELETE FROM revisiones_direccion',
                            'DELETE FROM communication_log', 'DELETE FROM objetivos_calidad',
                            'DELETE FROM leadership_evidence'):
                    preserved = state()
                    with self.assertRaises(IntegrityError):
                        with conn.begin_nested():
                            conn.exec_driver_sql(sql)
                    self.assertEqual(preserved, state())
                migration.downgrade()
                self.assertEqual(before, state())
        engine.dispose()


class IndependentMcp(McpDbCase):
    async def test_s3_s5_exact_documented_example_and_citation_boundaries(self):
        self.prepare_leadership()
        self.seed('revisiones_direccion')
        text = (Path(__file__).resolve().parents[1] / 'docs/mcp.md').read_text()
        example = json.loads(text.split('Ejemplo de `qms_create`:', 1)[1].split('```json', 1)[1].split('```', 1)[0])
        result = await self.call(mcp_actor(RoleEnum.AUDITOR), 'qms_create', example)
        self.assertFalse(result.is_error, result.content)
        self.assertEqual('Seguimiento del desempeño del SGC', result.structured_content['description'])
        self.assertEqual([1], result.structured_content['review_ids'])
        for key in ('review_ids', 'communication_ids', 'objective_ids'):
            for bad, detail in ((None, 'debe ser una lista de identificadores.'),
                                ('1', 'debe ser una lista de identificadores.'),
                                ([True], 'debe ser una lista de identificadores.'),
                                ([1, '1'], 'debe ser una lista de identificadores.'),
                                ([0, -1], 'contiene identificadores desconocidos: -1, 0.'),
                                ([999], 'contiene identificadores desconocidos: 999.')):
                before = hashes()
                result = await self.call(mcp_actor(), 'qms_create',
                                         {'module': 'leadership_evidence', 'data': PAYLOAD | {key: bad}})
                self.assertTrue(result.is_error)
                self.assertEqual('Error executing tool qms_create: El campo «' + key + '» ' + detail,
                                 result.content[0].text)
                self.assertEqual(before, hashes())
        for who in (None, mcp_actor(RoleEnum.OPERATIVO), mcp_actor(scopes=('read',))):
            before = hashes()
            result = await self.call(who, 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
            self.assertTrue(result.is_error)
            self.assertEqual(before, hashes())
        for role in RoleEnum:
            who = mcp_actor(role, scopes=('read',))
            for tool, args in (('qms_list', {}), ('qms_get', {'id': 1})):
                result = await self.call(who, tool, {'module': 'leadership_evidence'} | args)
                self.assertFalse(result.is_error, result.content)
        for field in ('reason', 'annulled', 'annulment', 'description', 'date'):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_update', {
                'module': 'leadership_evidence', 'id': 1,
                'data': {field: '2020-01-03' if field == 'date' else 'Changed'}})
            self.assertEqual('Error executing tool qms_update: Las evidencias de liderazgo no se modifican '
                             'ni se eliminan; registra una nueva.', result.content[0].text)
            self.assertTrue(result.is_error)
            self.assertEqual(before, hashes())

    async def test_s3_s5_exact_validation_annulled_mcp_coverage_and_no_writes(self):
        from app.audit_notifications import local_today
        from datetime import timedelta
        self.prepare_leadership()
        for change, message in (({'date': (local_today() + timedelta(days=1)).isoformat()},
                                 'La fecha de evidencia no puede ser futura.'),
                                ({'subclause': '5.1.1 k'}, 'El apartado debe ser 5.1.1 a–j, 5.1.1 cultura o 5.1.2 a–c.'),
                                ({'subclause': '5.1.2 d'}, 'El apartado debe ser 5.1.1 a–j, 5.1.1 cultura o 5.1.2 a–c.'),
                                ({'person_id': 0}, 'El campo «person_id» no corresponde a ninguna persona.'),
                                ({'description': ''}, 'El campo «description» es obligatorio.'),
                                ({'annulled': True}, 'Campos no permitidos: annulled.')):
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_create',
                                     {'module': 'leadership_evidence', 'data': PAYLOAD | change})
            self.assertTrue(result.is_error)
            self.assertEqual('Error executing tool qms_create: ' + message, result.content[0].text)
            self.assertEqual(before, hashes())
        for data in ({'activo': False}, {'activo': True, 'rol_ids': []}):
            people.update(db.session, self.cli(), 1, data)
            db.session.commit()
            before = hashes()
            result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
            self.assertTrue(result.is_error)
            self.assertEqual('Error executing tool qms_create: La persona debe estar activa y desempeñar '
                             'un rol de alta dirección.', result.content[0].text)
            self.assertEqual(before, hashes())
        people.update(db.session, self.cli(), 1, {'activo': True, 'rol_ids': [1]})
        db.session.commit()
        result = await self.call(mcp_actor(), 'qms_create', {'module': 'leadership_evidence', 'data': PAYLOAD})
        self.assertFalse(result.is_error)
        leadership.annul(db.session, Actor(1, 'probe', ADMIN, 'web', reason="Motivo de prueba"), 1, 'Duplicate')
        db.session.commit()
        before = hashes()
        for role in RoleEnum:
            result = await self.call(mcp_actor(role, scopes=('read',)), 'qms_get',
                                     {'module': 'leadership_evidence', 'id': 1})
            self.assertFalse(result.is_error)
            self.assertTrue(result.structured_content['annulled'])
            self.assertEqual('Duplicate', result.structured_content['annulment']['reason'])
        rows = leadership.coverage(db.session, self.cli())
        self.assertEqual(14, len(rows))
        self.assertTrue(all(count == 0 and latest is None for code, count, latest in rows))
        self.assertEqual(before, hashes())
