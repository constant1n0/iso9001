"""Check that Alembic migrations build the schema the models describe.

The migrations use PostgreSQL-only DDL, so these tests need a disposable
PostgreSQL database in ``TEST_POSTGRES_URI``. CI provides one; locally they
are skipped when the variable is absent. The database is wiped.
"""

from __future__ import annotations

import contextlib
import io
import os
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import test_auth_bootstrap as bootstrap
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DataError, IntegrityError

from app.extensions import db


POSTGRES_URI = os.environ.get("TEST_POSTGRES_URI")
MIGRATIONS_DIR = str(bootstrap.PROJECT_ROOT / "migrations")
# Audited tables created after the record-metadata migration (c4d8e1f2a9b7).
LATER_AUDITED_TABLES = frozenset(
    {'read_confirmation_annulments', 'leadership_evidence', 'leadership_annulments', 'awareness_sessions', 'awareness_attendees',
     "personas", "competencias_requeridas", "competencias_acreditadas",
     "acciones_correctivas", "document_revisions", "programas_auditoria",
     "hallazgos_auditoria", "objetivos_calidad", "mediciones_objetivo",
     "revisiones_direccion", "acciones_revision", "riesgos", "oportunidades",
     "acciones_riesgo", "proveedores", "evaluaciones_proveedor", "cuestiones_contexto", "historial_pertinencia", "acciones_objetivo", "historial_fecha_prevista", "competencias_certificados", "verificaciones_proveedor", "historial_estado_proveedor",
     'infraestructura', 'mantenimientos_infraestructura',
     'condiciones_ambiente', 'comprobaciones_ambiente',
     'controles_operacionales', 'ejecuciones_control', 'metas_satisfaccion',
     "equipos_medicion", "comprobaciones_equipo", "equipment_check_certificates", "alcances_sgc", "clientes", "reclamaciones", "cambios_sgc", "tareas_cambio",
     "confirmaciones_lectura", "knowledge_items", "communication_plan", "communication_log",
     'design_projects', 'design_stages', 'design_inputs', 'design_outputs',
     'design_planned_controls', 'design_control_records',
     'design_changes', 'design_output_versions', 'production_orders',
     'production_control_records', 'production_preservation_records', 'production_changes',
     'customer_property', 'property_incidents', 'post_delivery_activities',
     'product_releases', 'release_verifications', 'customer_orders', 'customer_order_revisions',
     'stakeholder_requirements', 'programa_procesos', 'disposiciones_revision',
     'configuracion_organizacion'}
)


# In CI a missing database must fail loudly instead of skipping silently.
@unittest.skipUnless(
    POSTGRES_URI or os.environ.get("CI"), "TEST_POSTGRES_URI is not set"
)
class MigrationsTestCase(unittest.TestCase):
    """Run the real migration chain against an empty PostgreSQL database."""

    def setUp(self) -> None:
        self.assertTrue(POSTGRES_URI, "CI must provide TEST_POSTGRES_URI")
        self.app = bootstrap.build_app(SQLALCHEMY_DATABASE_URI=POSTGRES_URI)
        self._reset_database()

    def tearDown(self) -> None:
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self._reset_database()

    @staticmethod
    def _reset_database() -> None:
        engine = create_engine(POSTGRES_URI)
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        engine.dispose()

    def _schema_differences(self) -> list:
        with db.engine.connect() as connection:
            context = MigrationContext.configure(
                connection, opts={"compare_type": True}
            )
            return compare_metadata(context, db.metadata)

    def test_equipment_standard_upgrade_preserves_certificates_and_restricts_citations(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f3b5d7e9a1c4')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO equipos_medicion (codigo, nombre) VALUES ('EQ-1', 'Gauge'), ('STD-2', 'Standard')"))
                connection.execute(text("INSERT INTO comprobaciones_equipo (equipo_id, fecha, tipo, resultado, "
                    "realizado_por, referencia, fecha_proxima) VALUES "
                    "(1, '2020-01-01', 'calibracion', 'apto', 'Lab', 'Reference', '2099-01-01')"))
                connection.execute(text("INSERT INTO equipment_check_certificates "
                    "(check_id, attachment_path, attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                    "VALUES (1, 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'certificate.pdf', 27, "
                    "'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb', 'application/pdf')"))
            checks = self._rows('SELECT * FROM comprobaciones_equipo')
            certificates = self._rows('SELECT * FROM equipment_check_certificates')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([row + (None,) * 4 for row in checks], self._rows('SELECT * FROM comprobaciones_equipo'))
            self.assertEqual(certificates, self._rows('SELECT * FROM equipment_check_certificates'))
            for standard in (1, 999):
                with self.subTest(standard=standard), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text('UPDATE comprobaciones_equipo SET patron_id=:id'), {'id': standard})
            with db.engine.begin() as connection:
                connection.execute(text('UPDATE comprobaciones_equipo SET patron_id=2'))
            with self.assertRaises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text('DELETE FROM equipos_medicion WHERE id=2'))
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='f3b5d7e9a1c4')
            self.assertEqual(checks, self._rows('SELECT * FROM comprobaciones_equipo'))
            self.assertEqual(certificates, self._rows('SELECT * FROM equipment_check_certificates'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_equipment_identification_upgrade_keeps_history_and_enforces_the_answers(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a4c6e8f0b2d5')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO equipos_medicion (codigo, nombre) VALUES ('EQ-1', 'Gauge')"))
                connection.execute(text("INSERT INTO comprobaciones_equipo (equipo_id, fecha, tipo, resultado, "
                    "realizado_por, referencia, fecha_proxima) VALUES "
                    "(1, '2020-01-01', 'calibracion', 'apto', 'Lab', 'Reference', '2099-01-01')"))
            before = self._rows('SELECT * FROM comprobaciones_equipo')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([row + (None,) * 3 for row in before],
                             self._rows('SELECT * FROM comprobaciones_equipo'))
            self.assertEqual([], self._schema_differences())
            insert = ("INSERT INTO comprobaciones_equipo (equipo_id, fecha, tipo, resultado, "
                      "realizado_por, referencia, fecha_proxima, etiqueta_actualizada, "
                      "proteccion_intacta, observacion_proteccion) VALUES "
                      "(1, '2020-02-01', 'calibracion', 'apto', 'Lab', 'Reference', '2099-01-01', ")
            for values in ("true, NULL, NULL)", "NULL, true, NULL)", "NULL, NULL, 'x')",
                           "true, false, NULL)", "false, true, ' ')"):
                with self.subTest(values=values), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(insert + values))
            with db.engine.begin() as connection:
                connection.execute(text(insert + "true, true, NULL)"))
                connection.execute(text(insert + "false, true, 'Etiqueta ilegible')"))
                connection.execute(text('DELETE FROM comprobaciones_equipo WHERE id > 1'))
            downgrade(directory=MIGRATIONS_DIR, revision='a4c6e8f0b2d5')
            self.assertEqual(before, self._rows('SELECT * FROM comprobaciones_equipo'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_audit_objectives_upgrade_keeps_audits_and_downgrade_drops_the_column(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='b7d9f1a3c5e8')
            self.assertNotIn('objetivos', {c['name'] for c in inspect(db.engine).get_columns('auditorias')})
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO auditorias (area_auditada, fecha, auditor, resultado, estado, "
                    "alcance, criterios) VALUES ('Compras', '2026-10-01', 'Ana', 'OK', 'PENDIENTE', "
                    "'Compras', 'ISO 9001:2026')"))
            before = self._named_rows('SELECT * FROM auditorias')
            upgrade(directory=MIGRATIONS_DIR)
            self._assert_rows_kept([row | {'objetivos': None} for row in before],
                                   'SELECT * FROM auditorias')
            column = {c['name']: c for c in inspect(db.engine).get_columns('auditorias')}['objetivos']
            self.assertTrue(column['nullable'])
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text("UPDATE auditorias SET objetivos = 'Verificar compras'"))
            downgrade(directory=MIGRATIONS_DIR, revision='b7d9f1a3c5e8')
            self.assertEqual(before, self._named_rows('SELECT * FROM auditorias'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_quality_culture_upgrade_keeps_records_accepts_the_new_values_and_refuses_lossy_downgrade(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='c8e0a2b4d6f1')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (nombre) VALUES ('Leader')"))
                connection.execute(text("INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                                        "VALUES ('2020-01-02', 1, '5.1.1 a', 'Minutes')"))
                connection.execute(text("INSERT INTO awareness_sessions (fecha, presenter_id, topic_a, topic_d) "
                                        "VALUES ('2020-01-02', 1, true, true)"))
            sessions = self._rows('SELECT * FROM awareness_sessions')
            evidence = self._rows('SELECT * FROM leadership_evidence')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())
            columns = {c['name']: c for c in inspect(db.engine).get_columns('awareness_sessions')}
            self.assertFalse(columns['topic_culture']['nullable'])
            self.assertEqual(20, {c['name']: c for c in inspect(db.engine).get_columns(
                'leadership_evidence')}['subclause']['type'].length)
            # Existing records are untouched: the new topic is false and nothing is backfilled.
            self.assertEqual([row + (False,) for row in sessions],
                             self._rows('SELECT * FROM awareness_sessions'))
            self.assertEqual([(False,)], self._rows('SELECT topic_culture FROM awareness_sessions'))
            self.assertEqual(evidence, self._rows('SELECT * FROM leadership_evidence'))
            insert_session = "INSERT INTO awareness_sessions (fecha, presenter_id, {}) VALUES ('2020-02-01', 1, {})"
            with db.engine.begin() as connection:
                connection.execute(text(insert_session.format('topic_culture', 'true')))
                connection.execute(text("INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                                        "VALUES ('2020-02-01', 1, '5.1.1 cultura', 'Ethics')"))
            for sql in (insert_session.format('topic_a', 'false'),
                        "INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                        "VALUES ('2020-02-01', 1, '5.1.1 k', 'x')",
                        "INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                        "VALUES ('2020-02-01', 1, '5.1.1 Cultura', 'x')"):
                with self.subTest(sql=sql), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(sql))
            # The downgrade refuses while any row uses a new value, and then changes nothing.
            # Flask-Migrate logs the migration's RuntimeError to stderr and exits with 1.
            with contextlib.redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as exited:
                downgrade(directory=MIGRATIONS_DIR, revision='c8e0a2b4d6f1')
            self.assertEqual(1, exited.exception.code)
            self.assertIn('Cannot downgrade', stderr.getvalue())
            self.assertEqual([(False,), (True,)], self._rows('SELECT topic_culture FROM awareness_sessions ORDER BY id'))
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM awareness_sessions WHERE id = 2"))
            # Flask-Migrate logs the migration's RuntimeError to stderr and exits with 1.
            with contextlib.redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as exited:
                downgrade(directory=MIGRATIONS_DIR, revision='c8e0a2b4d6f1')
            self.assertEqual(1, exited.exception.code)
            self.assertIn('Cannot downgrade', stderr.getvalue())
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM leadership_evidence WHERE id = 2"))
            downgrade(directory=MIGRATIONS_DIR, revision='c8e0a2b4d6f1')
            self.assertNotIn('topic_culture', {c['name'] for c in inspect(db.engine).get_columns('awareness_sessions')})
            columns = {c['name']: c['type'] for c in inspect(db.engine).get_columns('leadership_evidence')}
            self.assertEqual(10, columns['subclause'].length)
            self.assertEqual(sessions, self._rows('SELECT * FROM awareness_sessions'))
            self.assertEqual(evidence, self._rows('SELECT * FROM leadership_evidence'))
            for sql in ("INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                        "VALUES ('2020-02-01', 1, '5.1.1 cultura', 'x')",
                        "INSERT INTO awareness_sessions (fecha, presenter_id) VALUES ('2020-02-01', 1)"):
                # The restored 10-character column refuses the new code before its CHECK does.
                with self.subTest(sql=sql), self.assertRaises((IntegrityError, DataError)):
                    with db.engine.begin() as connection:
                        connection.execute(text(sql))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_contingency_mark_upgrade_keeps_plans_unmarked_and_downgrade_drops_the_column(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('e2c4a6b8d0f1', scripts.get_revision('f4a6c8e0b2d3').down_revision)
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e2c4a6b8d0f1')
            self.assertNotIn('contingency', {c['name'] for c in inspect(db.engine).get_columns('communication_plan')})
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (nombre) VALUES ('Owner')"))
                connection.execute(text(
                    "INSERT INTO communication_plan (title, content, scope, channel, owner_id, "
                    "frequency, next_date, audience_text) VALUES ('Results', 'Explain', 'ambas', "
                    "'correo', 1, 'Monthly', '2020-02-01', 'Staff')"))
            before = self._rows('SELECT * FROM communication_plan')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([row + (False,) for row in before],
                             self._rows('SELECT * FROM communication_plan'))
            column = {c['name']: c for c in inspect(db.engine).get_columns('communication_plan')}['contingency']
            self.assertFalse(column['nullable'])
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO communication_plan (title, content, scope, channel, owner_id, "
                    "frequency, next_date, audience_text, contingency) VALUES ('Crisis', 'Warn', "
                    "'externa', 'correo', 1, 'On demand', '2020-03-01', 'Customers', true)"))
            self.assertEqual([(1, False), (2, True)],
                             self._rows('SELECT id, contingency FROM communication_plan ORDER BY id'))
            downgrade(directory=MIGRATIONS_DIR, revision='e2c4a6b8d0f1')
            self.assertNotIn('contingency', {c['name'] for c in inspect(db.engine).get_columns('communication_plan')})
            # The plans survive; only the marks are lost.
            self.assertEqual([(1, 'Results'), (2, 'Crisis')],
                             self._rows('SELECT id, title FROM communication_plan ORDER BY id'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_equipment_certificate_upgrade_preserves_checks_and_downgrades(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e2a4c6e8f0b3')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO equipos_medicion (codigo, nombre) VALUES ('EQ-1', 'Gauge')"))
                connection.execute(text("INSERT INTO comprobaciones_equipo (equipo_id, fecha, tipo, resultado, "
                    "realizado_por, referencia, certificado, fecha_proxima) VALUES "
                    "(1, '2020-01-01', 'calibracion', 'apto', 'Lab', 'Reference', 'C-1', '2099-01-01')"))
            before = self._rows('SELECT * FROM comprobaciones_equipo')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([row + (None,) * 4 for row in before],
                             self._rows('SELECT * FROM comprobaciones_equipo'))
            self.assertEqual([], self._rows('SELECT * FROM equipment_check_certificates'))
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO equipment_check_certificates "
                    "(check_id, attachment_path, attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                    "VALUES (1, 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'certificate.pdf', 27, "
                    "'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb', 'application/pdf')"))
            for sql in (
                'DELETE FROM comprobaciones_equipo WHERE id=1',
                "UPDATE equipment_check_certificates SET attachment_size=0",
                "UPDATE equipment_check_certificates SET attachment_mime='text/html'",
                "INSERT INTO equipment_check_certificates (check_id, attachment_path, attachment_name, "
                "attachment_size, attachment_sha256, attachment_mime) SELECT check_id, "
                "'cccccccccccccccccccccccccccccccc', attachment_name, attachment_size, attachment_sha256, "
                "attachment_mime FROM equipment_check_certificates",
            ):
                with self.subTest(sql=sql), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(sql))
            downgrade(directory=MIGRATIONS_DIR, revision='e2a4c6e8f0b3')
            self.assertEqual(before, self._rows('SELECT * FROM comprobaciones_equipo'))
            self.assertNotIn('equipment_check_certificates', inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_read_confirmation_upgrade_preserves_legacy_duplicates_and_drafts(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='d1f3a5c7e9b2')
            with db.engine.begin() as connection:
                for sql in (
                    "INSERT INTO personas (nombre) VALUES ('Reader')",
                    "INSERT INTO documents (title, code, category) VALUES ('Ethics', 'ETH-1', 'OTRO')",
                    "INSERT INTO document_revisions (document_id, numero, content) VALUES (1, 1, 'Draft')",
                    "INSERT INTO confirmaciones_lectura (persona_id, tipo, document_revision_id, fecha_confirmacion) "
                    "VALUES (1, 'documento', 1, '2020-01-01'), (1, 'documento', 1, '2020-01-01')",
                ):
                    connection.execute(text(sql))
            before = self._named_rows('SELECT * FROM confirmaciones_lectura ORDER BY id')
            upgrade(directory=MIGRATIONS_DIR)
            self._assert_rows_kept(before, 'SELECT * FROM confirmaciones_lectura ORDER BY id')
            self.assertEqual([(False,)], self._rows('SELECT requires_read_confirmation FROM documents'))
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO read_confirmation_annulments (confirmation_id, reason) VALUES (1, 'Wrong')"))
            for sql in (
                "UPDATE read_confirmation_annulments SET reason=' '",
                "INSERT INTO read_confirmation_annulments (confirmation_id, reason) VALUES (1, 'Again')",
                "DELETE FROM confirmaciones_lectura WHERE id=1",
            ):
                with self.subTest(sql=sql), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(sql))
            downgrade(directory=MIGRATIONS_DIR, revision='d1f3a5c7e9b2')
            self._assert_rows_kept(before, 'SELECT * FROM confirmaciones_lectura ORDER BY id')
            self.assertNotIn('read_confirmation_annulments', inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_leadership_upgrade_downgrade_defaults_checks_and_restricted_citations(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='c0e2f4a6b8d1')
            self._insert_legacy_user_and_nc(estado='abierta')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO roles_responsabilidades (rol) VALUES ('Director')"))
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([(False,)], self._rows('SELECT alta_direccion FROM roles_responsabilidades'))
            info = inspect(db.engine)
            tables = ('leadership_evidence', 'leadership_annulments', 'leadership_reviews',
                      'leadership_communications', 'leadership_objectives')
            for table in tables:
                self.assertIn(table, info.get_table_names())
                for fk in info.get_foreign_keys(table):
                    self.assertTrue(fk['name'])
                    self.assertEqual('SET NULL' if fk['referred_table'] == 'users' else 'RESTRICT',
                                     fk['options']['ondelete'])
            with db.engine.begin() as connection:
                for sql in (
                    "INSERT INTO personas (nombre) VALUES ('Leader')",
                    "INSERT INTO leadership_evidence (date, person_id, subclause, description) "
                    "VALUES ('2020-01-02', 1, '5.1.1 a', 'Minutes L-1')",
                    "INSERT INTO revisiones_direccion (fecha, periodo_desde, periodo_hasta) "
                    "VALUES ('2020-01-02', '2020-01-01', '2020-01-02')",
                    "INSERT INTO objetivos_calidad (titulo, indicador, meta, sentido, responsable_id, "
                    "anio, fecha_inicio, fecha_limite, frecuencia) VALUES ('Target', '%', 95, "
                    "'mayor_igual', 1, 2020, '2020-01-01', '2020-12-31', 'mensual')",
                    "INSERT INTO communication_plan (title, content, scope, channel, owner_id, "
                    "frequency, next_date, audience_text) VALUES ('Results', 'Explain', 'ambas', "
                    "'correo', 1, 'Monthly', '2020-02-01', 'Staff')",
                    "INSERT INTO communication_log (plan_id, date, communicator_id, channel, evidence, "
                    "next_date) VALUES (1, '2020-01-02', 1, 'correo', 'Email', '2020-02-01')",
                    "INSERT INTO leadership_reviews VALUES (1, 1)",
                    "INSERT INTO leadership_communications VALUES (1, 1)",
                    "INSERT INTO leadership_objectives VALUES (1, 1)",
                    "INSERT INTO leadership_annulments (evidence_id, reason) VALUES (1, 'Duplicate')",
                ):
                    connection.execute(text(sql))
            for sql in (
                "UPDATE leadership_evidence SET subclause='5.1.2 d'",
                "UPDATE leadership_evidence SET description=' '",
                "UPDATE leadership_annulments SET reason=' '",
                "INSERT INTO leadership_annulments (evidence_id, reason) VALUES (1, 'Again')",
                "DELETE FROM revisiones_direccion", "DELETE FROM communication_log",
                "DELETE FROM objetivos_calidad", "DELETE FROM personas", "DELETE FROM leadership_evidence",
            ):
                with self.subTest(sql=sql), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(sql))
            self.assertEqual([], self._schema_differences())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            downgrade(directory=MIGRATIONS_DIR, revision='c0e2f4a6b8d1')
            self.assertFalse(set(tables) & set(inspect(db.engine).get_table_names()))
            self.assertNotIn('alta_direccion', {c['name'] for c in inspect(db.engine).get_columns(
                'roles_responsabilidades')})
            self.assertEqual([('Director',)], self._rows('SELECT rol FROM roles_responsabilidades'))
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_policy_dissemination_upgrade_downgrade_preserves_existing_log(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='b9d1f3a5c7e0')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (nombre) VALUES ('Owner')"))
                connection.execute(text("INSERT INTO communication_plan "
                    "(title, content, scope, channel, owner_id, frequency, next_date, audience_text) "
                    "VALUES ('Policy', 'Explain', 'externa', 'correo', 1, 'On revision', '2020-02-01', 'Council')"))
                connection.execute(text("INSERT INTO communication_log "
                    "(plan_id, date, communicator_id, channel, evidence, next_date) "
                    "VALUES (1, '2020-01-02', 1, 'correo', 'Email', '2020-02-01')"))
            before = self._rows('SELECT id, evidence, next_date FROM communication_log')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([(None,)], self._rows('SELECT policy_revision_id FROM communication_log'))
            self.assertEqual([], self._rows('SELECT * FROM communication_log_stakeholders'))
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='b9d1f3a5c7e0')
            self.assertEqual(before, self._rows('SELECT id, evidence, next_date FROM communication_log'))
            self.assertNotIn('communication_log_stakeholders', inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_public_policy_upgrade_downgrade_preserves_documents(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a8c0e2f4b6d9')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO documents (title, code, category) VALUES "
                                        "('Policy', 'P-1', 'POLITICA_CALIDAD'), "
                                        "('Manual', 'M-1', 'MANUAL_CALIDAD')"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([(False,), (False,)], self._rows(
                'SELECT public_policy FROM documents ORDER BY id'))
            with db.engine.begin() as connection:
                connection.execute(text("UPDATE documents SET public_policy=true WHERE code='P-1'"))
            with self.assertRaises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text("UPDATE documents SET public_policy=true WHERE code='M-1'"))
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='a8c0e2f4b6d9')
            self.assertNotIn('public_policy', {c['name'] for c in inspect(db.engine).get_columns('documents')})
            self.assertEqual([('P-1',), ('M-1',)], self._rows('SELECT code FROM documents ORDER BY id'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_awareness_upgrade_downgrade_preserves_existing_records(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f7b9c1d3e5a8')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            info = inspect(db.engine)
            for table in ('awareness_sessions', 'awareness_attendees', 'awareness_revisions'):
                self.assertIn(table, info.get_table_names())
                for fk in info.get_foreign_keys(table):
                    self.assertTrue(fk['name'])
                    self.assertEqual('SET NULL' if fk['referred_table'] == 'users' else 'RESTRICT',
                                     fk['options']['ondelete'])
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='f7b9c1d3e5a8')
            self.assertNotIn('awareness_sessions', inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_satisfaction_targets_upgrade_downgrade_preserves_existing_records(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e6a8b0c2d4f7')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            info = inspect(db.engine)
            table = 'metas_satisfaccion'
            self.assertIn(table, info.get_table_names())
            keys = {fk['name']: (fk['referred_table'], fk['options'].get('ondelete'))
                    for fk in info.get_foreign_keys(table)}
            self.assertEqual(('personas', 'RESTRICT'), keys['fk_metas_satisfaccion_responsable_id_personas'])
            self.assertEqual(('users', 'SET NULL'), keys['fk_metas_satisfaccion_created_by_id_users'])
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO metas_satisfaccion (periodo_desde, periodo_hasta, "
                    "indicador, valor_objetivo, sentido) VALUES "
                    "('2026-01-01','2026-12-31','media_encuestas',8,'minimo')"))
            self.assertEqual([(False,)], self._rows('SELECT retirada FROM metas_satisfaccion'))
            for statement in ("UPDATE metas_satisfaccion SET periodo_hasta='2025-01-01'",
                              "UPDATE metas_satisfaccion SET valor_objetivo=11",
                              "UPDATE metas_satisfaccion SET indicador='unknown'",
                              "UPDATE metas_satisfaccion SET sentido='unknown'",
                              "UPDATE metas_satisfaccion SET indicador='numero_reclamaciones', valor_objetivo=1.5",
                              "UPDATE metas_satisfaccion SET indicador='plazo_respuesta', valor_objetivo=-1"):
                with self.subTest(statement=statement), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(statement))
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='e6a8b0c2d4f7')
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_migrations_at_head_match_the_models(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_read_confirmations_and_category_reconciliation_downgrade(self) -> None:
        from app.models import DocumentCategory

        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            table = 'confirmaciones_lectura'
            foreign_keys = {fk['name']: (fk['referred_table'], fk['options'].get('ondelete'))
                            for fk in inspector.get_foreign_keys(table)}
            self.assertEqual(('personas', 'RESTRICT'),
                             foreign_keys['fk_confirmaciones_lectura_persona_id_personas'])
            self.assertEqual(('document_revisions', 'RESTRICT'),
                             foreign_keys['fk_confirmaciones_lectura_document_revision_id'])
            self.assertEqual({'ix_confirmaciones_lectura_persona_id',
                              'ix_confirmaciones_lectura_document_revision_id'},
                             {index['name'] for index in inspector.get_indexes(table)})
            with db.engine.begin() as connection:
                values = {row[0] for row in connection.execute(text(
                    "SELECT unnest(enum_range(NULL::documentcategory))::text"))}
                self.assertEqual(set(DocumentCategory.__members__) | {'PLAN_ACCION'}, values)
                for category in DocumentCategory:
                    connection.execute(text('INSERT INTO documents (title, code, category) '
                                            'VALUES (:name, :name, :name)'), {'name': category.name})
            downgrade(directory=MIGRATIONS_DIR, revision='9a2c4e6f8b10')
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_improvements_links_checks_and_downgrade(self):
        from app.models import MEJORA_LINKS

        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            columns = {c['name'] for c in inspector.get_columns('mejoras')}
            self.assertLessEqual({'descripcion', 'fecha_identificacion', 'beneficio', 'estado'}, columns)
            self.assertFalse({'no_conformidad', 'accion_correctiva', 'accion_preventiva'} & columns)
            keys = {fk['name']: (fk['referred_table'], fk['options'].get('ondelete'))
                    for fk in inspector.get_foreign_keys('mejoras')}
            checks = {check['name'] for check in inspector.get_check_constraints('mejoras')}
            for column, (_, target) in MEJORA_LINKS.items():
                table = target.split('.')[0]
                self.assertEqual((table, 'RESTRICT'), keys[f'fk_mejoras_{column}_{table}'])
                self.assertIn(f'ck_mejoras_{column.removesuffix("_id")}', checks)
            self.assertLessEqual({f'ck_mejoras_{name}' for name in (
                'aprobacion', 'implantacion', 'revision_eficacia', 'comentario_eficacia',
                'revisor_eficacia', 'cancelacion', 'origen', 'estado', 'eficacia')}, checks)
            downgrade(directory=MIGRATIONS_DIR, revision='ab4c6e8f0a12')
            self.assertIn('no_conformidad', {c['name'] for c in inspect(db.engine).get_columns('mejoras')})
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_equipment_check_migration_preserves_other_records_and_downgrades(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='c6e8f0a2b4d6')
            self._insert_legacy_user_and_nc(estado='abierta')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            self.assertIn('equipos_medicion', inspector.get_table_names())
            self.assertIn('comprobaciones_equipo', inspector.get_table_names())
            checks = {row['name'] for row in inspector.get_check_constraints('comprobaciones_equipo')}
            self.assertLessEqual({'ck_comprobaciones_equipo_impacto',
                                  'ck_comprobaciones_equipo_proxima',
                                  'ck_comprobaciones_equipo_tipo',
                                  'ck_comprobaciones_equipo_resultado'}, checks)
            with db.engine.connect() as connection:
                self.assertEqual(1, connection.scalar(text('SELECT count(*) FROM no_conformidades')))
            downgrade(directory=MIGRATIONS_DIR, revision='c6e8f0a2b4d6')
            self.assertNotIn('equipos_medicion', inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_operational_controls_upgrade_downgrade_preserves_existing_records(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='d5f7a9b1c3e6')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table in ('controles_operacionales', 'ejecuciones_control'):
                self.assertIn(table, inspector.get_table_names())
                for fk in inspector.get_foreign_keys(table):
                    self.assertTrue(fk['name'])
                    if fk['referred_table'] != 'users':
                        self.assertEqual('RESTRICT', fk['options']['ondelete'])
            checks = {c['name'] for c in inspector.get_check_constraints('ejecuciones_control')}
            self.assertLessEqual({'ck_ejec_control_resultado', 'ck_ejec_control_evidencia',
                                  'ck_ejec_control_acciones', 'ck_ejec_control_proxima'}, checks)
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='d5f7a9b1c3e6')
            self.assertNotIn('controles_operacionales', inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_environment_upgrade_downgrade_preserves_existing_records(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='c4e6f8a0b2d5')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table in ('condiciones_ambiente', 'comprobaciones_ambiente'):
                self.assertIn(table, inspector.get_table_names())
                for fk in inspector.get_foreign_keys(table):
                    self.assertTrue(fk['name'])
                    if fk['referred_table'] != 'users':
                        self.assertEqual('RESTRICT', fk['options']['ondelete'])
            checks = {c['name'] for c in inspector.get_check_constraints('comprobaciones_ambiente')}
            self.assertLessEqual({'ck_comp_ambiente_resultado', 'ck_comp_ambiente_evidencia',
                                  'ck_comp_ambiente_acciones', 'ck_comp_ambiente_proxima'}, checks)
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='c4e6f8a0b2d5')
            self.assertNotIn('condiciones_ambiente', inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_infrastructure_upgrade_downgrade_preserves_existing_records(self):
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='b3d5f7a9c1e4')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table in ('infraestructura', 'infraestructura_procesos', 'mantenimientos_infraestructura'):
                self.assertIn(table, inspector.get_table_names())
                for fk in inspector.get_foreign_keys(table):
                    self.assertTrue(fk['name'])
                    if fk['referred_table'] != 'users':
                        self.assertEqual('RESTRICT', fk['options']['ondelete'])
            checks = {c['name'] for c in inspector.get_check_constraints('mantenimientos_infraestructura')}
            self.assertLessEqual({'ck_mant_infra_tipo', 'ck_mant_infra_resultado',
                                  'ck_mant_infra_evidencia', 'ck_mant_infra_acciones',
                                  'ck_mant_infra_proxima'}, checks)
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='b3d5f7a9c1e4')
            self.assertNotIn('infraestructura', inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_knowledge_upgrade_downgrade_preserves_existing_records(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='d7f9a1b3c5e7')
            self._insert_legacy_user_and_nc(estado='abierta')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            self.assertIn('knowledge_items', inspector.get_table_names())
            keys = {fk['name']: fk for fk in inspector.get_foreign_keys('knowledge_items')}
            owner = keys['fk_knowledge_items_owner_id_personas']
            self.assertEqual(('personas', 'RESTRICT'),
                             (owner['referred_table'], owner['options'].get('ondelete')))
            self.assertEqual({'ix_knowledge_items_owner_id',
                              'ix_knowledge_items_no_conformidad_id',
                              'ix_knowledge_items_hallazgo_id',
                              'ix_knowledge_items_mejora_id',
                              'ix_knowledge_items_accion_revision_id'},
                             {i['name'] for i in inspector.get_indexes('knowledge_items')})
            self.assertLessEqual({'ck_knowledge_items_kind', 'ck_knowledge_items_title',
                                  'ck_knowledge_items_summary'},
                                 {c['name'] for c in inspector.get_check_constraints('knowledge_items')})
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='d7f9a1b3c5e7')
            self.assertNotIn('knowledge_items', inspect(db.engine).get_table_names())
            with db.engine.connect() as connection:
                self.assertEqual(1, connection.scalar(text('SELECT count(*) FROM no_conformidades')))
                self.assertEqual('legacy', connection.scalar(text('SELECT username FROM users')))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_knowledge_links_upgrade_downgrade_preserves_existing_knowledge(self) -> None:
        from app.models import KNOWLEDGE_ASSOCIATIONS, KNOWLEDGE_ORIGINS

        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e8a0c2d4f6b8')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (id,nombre) VALUES (1,'Owner')"))
                connection.execute(text("INSERT INTO knowledge_items (kind,title,summary,owner_id) "
                                        "VALUES ('leccion','Preserved','Evidence',1)"))
                before = connection.execute(text('SELECT * FROM knowledge_items')).all()
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table in KNOWLEDGE_ASSOCIATIONS.values():
                self.assertIn(table.name, inspector.get_table_names())
                for key in inspector.get_foreign_keys(table.name):
                    self.assertEqual('RESTRICT', key['options']['ondelete'])
                    self.assertEqual('RESTRICT', key['options']['onupdate'])
            with db.engine.connect() as connection:
                row = connection.execute(text('SELECT * FROM knowledge_items')).one()
                self.assertEqual(before[0], row[:len(before[0])])
                self.assertTrue(all(row._mapping[key] is None for key in KNOWLEDGE_ORIGINS))
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='e8a0c2d4f6b8')
            with db.engine.connect() as connection:
                self.assertEqual(before, connection.execute(text('SELECT * FROM knowledge_items')).all())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_communication_upgrade_downgrade_preserves_existing_data(self) -> None:
        from app.models import COMMUNICATION_ASSOCIATIONS

        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f9b1d3e5a7c9')
            self._insert_legacy_user_and_nc(estado='abierta')
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table in COMMUNICATION_ASSOCIATIONS.values():
                self.assertIn(table.name, inspector.get_table_names())
                for key in inspector.get_foreign_keys(table.name):
                    self.assertEqual('RESTRICT', key['options']['ondelete'])
                    self.assertEqual('RESTRICT', key['options']['onupdate'])
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='f9b1d3e5a7c9')
            self.assertNotIn('communication_plan', inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_communication_log_upgrade_downgrade_preserves_existing_plan(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a0c2e4f6b8d0')
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (id,nombre) VALUES (1,'Owner')"))
                connection.execute(text(
                    "INSERT INTO communication_plan "
                    "(title,content,scope,channel,owner_id,frequency,next_date,audience_text) "
                    "VALUES ('Results','Explain results','ambas','web',1,'Monthly',"
                    "'2026-12-01','Staff')"))
            before = self._rows('SELECT * FROM communication_plan')
            upgrade(directory=MIGRATIONS_DIR)
            info = inspect(db.engine)
            self.assertIn('communication_log', info.get_table_names())
            for fk in info.get_foreign_keys('communication_log'):
                self.assertTrue(fk['name'])
                if fk['referred_table'] != 'users':
                    self.assertEqual('RESTRICT', fk['options']['ondelete'])
                    self.assertEqual('RESTRICT', fk['options']['onupdate'])
            # Later revisions add the unmarked contingency flag (f4a6c8e0b2d3).
            self.assertEqual([row + (False,) for row in before],
                             self._rows('SELECT * FROM communication_plan'))
            self.assertEqual([], self._schema_differences())
            downgrade(directory=MIGRATIONS_DIR, revision='a0c2e4f6b8d0')
            self.assertNotIn('communication_log', inspect(db.engine).get_table_names())
            self.assertEqual(before, self._rows('SELECT * FROM communication_plan'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_password_column_fits_the_model_length(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            columns = {
                column["name"]: column
                for column in inspect(db.engine).get_columns("users")
            }
            self.assertEqual(256, columns["password"]["type"].length)

    def test_latest_migration_downgrades_and_upgrades_again(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            downgrade(directory=MIGRATIONS_DIR, revision="-1")
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_audit_logs_uses_jsonb_and_downgrade_drops_it(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            columns = {c["name"]: c for c in inspector.get_columns("audit_logs")}
            self.assertEqual("JSONB", type(columns["before"]["type"]).__name__)
            self.assertEqual("JSONB", type(columns["after"]["type"]).__name__)
            with self.assertRaises(IntegrityError) as raised:
                with db.engine.begin() as connection:
                    connection.execute(
                        text(
                            "INSERT INTO audit_logs "
                            "(entity_type, action, actor_label, channel) "
                            "VALUES ('x', 'create', 'a', 'bogus')"
                        )
                    )
            self.assertIn("ck_audit_logs_channel", str(raised.exception))
            downgrade(directory=MIGRATIONS_DIR, revision="b7e2c9d41f03")
            self.assertNotIn("audit_logs", inspect(db.engine).get_table_names())

    def _insert_legacy_user_and_nc(self, estado: str = "Abierta") -> None:
        """A user and a nonconformity; ``estado`` is free text before e7a9c1d3f5b8."""
        with db.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (username, password, role) "
                    "VALUES ('legacy', 'x', 'OPERATIVO')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO no_conformidades "
                    "(descripcion, fecha_detectada, estado) "
                    "VALUES ('vieja', '2026-01-01', :estado)"
                ),
                {"estado": estado},
            )

    def test_metadata_migration_keeps_legacy_rows_null_and_downgrades(self) -> None:
        from app.services.audit import AUDITED_MODELS

        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="c4d8e1f2a9b7")
            self._insert_legacy_user_and_nc()
            upgrade(directory=MIGRATIONS_DIR)
            with db.engine.connect() as connection:
                row = connection.execute(
                    text(
                        "SELECT created_at, created_by_id, updated_at, "
                        "updated_by_id FROM no_conformidades"
                    )
                ).one()
            self.assertEqual((None, None, None, None), tuple(row))
            inspector = inspect(db.engine)
            for model in AUDITED_MODELS:
                names = {c["name"] for c in inspector.get_columns(model.__tablename__)}
                self.assertLessEqual(
                    {"created_at", "created_by_id", "updated_at", "updated_by_id"},
                    names,
                    model.__tablename__,
                )
            downgrade(directory=MIGRATIONS_DIR, revision="c4d8e1f2a9b7")
            inspector = inspect(db.engine)
            self.assertFalse(LATER_AUDITED_TABLES & set(inspector.get_table_names()))
            for model in AUDITED_MODELS:
                if model.__tablename__ in LATER_AUDITED_TABLES:
                    continue
                names = {c["name"] for c in inspector.get_columns(model.__tablename__)}
                self.assertFalse(
                    names & {"created_at", "created_by_id", "updated_at", "updated_by_id"},
                    model.__tablename__,
                )
                self.assertFalse(
                    [
                        fk
                        for fk in inspector.get_foreign_keys(model.__tablename__)
                        if fk["name"] and fk["name"].endswith("_users")
                    ],
                    model.__tablename__,
                )

    def test_deleting_a_user_nulls_the_attribution_ids(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            self._insert_legacy_user_and_nc(estado="abierta")
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE no_conformidades SET created_by_id = "
                        "(SELECT id FROM users), updated_by_id = "
                        "(SELECT id FROM users)"
                    )
                )
                connection.execute(text("DELETE FROM users"))
                row = connection.execute(
                    text(
                        "SELECT created_by_id, updated_by_id FROM no_conformidades"
                    )
                ).one()
            self.assertEqual((None, None), tuple(row))


    def test_api_tokens_table_cascades_with_its_user_and_downgrades(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            self.assertIn("api_tokens", inspector.get_table_names())
            (fk,) = inspector.get_foreign_keys("api_tokens")
            self.assertEqual("fk_api_tokens_user_id_users", fk["name"])
            self.assertEqual("CASCADE", fk["options"]["ondelete"])
            self.assertEqual(
                ["uq_api_tokens_prefix"],
                [u["name"] for u in inspector.get_unique_constraints("api_tokens")],
            )
            self.assertIn(
                "ix_api_tokens_user_id",
                {i["name"] for i in inspector.get_indexes("api_tokens")},
            )
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO users (username, password, role) "
                        "VALUES ('owner', 'x', 'OPERATIVO')"
                    )
                )
                connection.execute(
                    text(
                        "INSERT INTO api_tokens (user_id, name, prefix, "
                        "token_hash, scopes, created_at, expires_at) "
                        "SELECT id, 'n', 'a1b2c3d4', repeat('0', 64), 'read', "
                        "now(), now() + interval '1 day' FROM users"
                    )
                )
                connection.execute(text("DELETE FROM users"))
                remaining = connection.execute(
                    text("SELECT count(*) FROM api_tokens")
                ).scalar_one()
            self.assertEqual(0, remaining)
            downgrade(directory=MIGRATIONS_DIR, revision="d5a9f3b7c1e2")
            self.assertNotIn("api_tokens", inspect(db.engine).get_table_names())

    def test_users_active_keeps_existing_users_active_and_downgrades(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="e6b1a4c8d3f7")
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO users (username, password, role) "
                        "VALUES ('legacy', 'x', 'OPERATIVO')"
                    )
                )
            upgrade(directory=MIGRATIONS_DIR)
            columns = {c["name"]: c for c in inspect(db.engine).get_columns("users")}
            self.assertFalse(columns["active"]["nullable"])
            with db.engine.begin() as connection:
                # Writers outside the ORM rely on the server default.
                connection.execute(
                    text(
                        "INSERT INTO users (username, password, role) "
                        "VALUES ('raw', 'x', 'OPERATIVO')"
                    )
                )
            with db.engine.connect() as connection:
                active = dict(
                    connection.execute(
                        text("SELECT username, active FROM users")
                    ).all()
                )
            self.assertEqual({"legacy": True, "raw": True}, active)
            downgrade(directory=MIGRATIONS_DIR, revision="e6b1a4c8d3f7")
            self.assertNotIn(
                "active", {c["name"] for c in inspect(db.engine).get_columns("users")}
            )

    def test_people_tables_link_users_and_roles_and_downgrade(self) -> None:
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {
                fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                for table in ("personas", "persona_roles")
                for fk in inspector.get_foreign_keys(table)
            }
            self.assertEqual(("users", "SET NULL"), foreign_keys["fk_personas_user_id_users"])
            self.assertEqual(("personas", "CASCADE"),
                             foreign_keys["fk_persona_roles_persona_id_personas"])
            self.assertEqual(("roles_responsabilidades", "CASCADE"),
                             foreign_keys["fk_persona_roles_rol_id_roles_responsabilidades"])
            self.assertEqual(
                ["persona_id", "rol_id"],
                inspector.get_pk_constraint("persona_roles")["constrained_columns"],
            )
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO users (username, password, role) VALUES ('ana', 'x', 'OPERATIVO')"
                ))
                connection.execute(text(
                    "INSERT INTO roles_responsabilidades (rol) VALUES ('Calidad')"
                ))
                # Writers outside the ORM rely on the server default for ``activo``.
                connection.execute(text(
                    "INSERT INTO personas (nombre, user_id) SELECT 'Ana', id FROM users"
                ))
                connection.execute(text(
                    "INSERT INTO persona_roles (persona_id, rol_id) "
                    "SELECT p.id, r.id_rol FROM personas p, roles_responsabilidades r"
                ))
                self.assertIs(True, connection.execute(
                    text("SELECT activo FROM personas")).scalar_one())
            with self.assertRaises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text(
                        "INSERT INTO personas (nombre, user_id) SELECT 'Otra', id FROM users"
                    ))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM users"))
                connection.execute(text("DELETE FROM roles_responsabilidades"))
                row = connection.execute(text(
                    "SELECT user_id, (SELECT count(*) FROM persona_roles) FROM personas"
                )).one()
            self.assertEqual((None, 0), tuple(row))
            downgrade(directory=MIGRATIONS_DIR, revision="f2c7a9e4b1d6")
            remaining = set(inspect(db.engine).get_table_names())
            self.assertFalse({"personas", "persona_roles"} & remaining)

    def test_person_links_restrict_deleting_a_cited_person_and_downgrade(self) -> None:
        links = {"capacitaciones": "persona_id", "no_conformidades": "responsable_id",
                 "auditorias": "auditor_id"}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            for table, column in links.items():
                with self.subTest(table=table):
                    columns = {c["name"]: c for c in inspector.get_columns(table)}
                    self.assertTrue(columns[column]["nullable"])
                    fk = {fk["name"]: fk for fk in inspector.get_foreign_keys(table)}[
                        f"fk_{table}_{column}_personas"]
                    self.assertEqual(
                        ("personas", [column], ["id"], "RESTRICT"),
                        (fk["referred_table"], fk["constrained_columns"],
                         fk["referred_columns"], fk["options"].get("ondelete")),
                    )
                    self.assertIn(f"ix_{table}_{column}",
                                  {i["name"] for i in inspector.get_indexes(table)})
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (nombre) VALUES ('Ana')"))
                connection.execute(text(
                    "INSERT INTO capacitaciones (tema, fecha, personal, persona_id) "
                    "SELECT 'Seguridad', '2026-10-01', 'Ana', id FROM personas"
                ))
                connection.execute(text(
                    "INSERT INTO no_conformidades "
                    "(descripcion, fecha_detectada, estado, responsable_id) "
                    "SELECT 'Fallo', '2026-10-01', 'abierta', id FROM personas"
                ))
                connection.execute(text(
                    "INSERT INTO auditorias "
                    "(area_auditada, fecha, auditor, resultado, estado, auditor_id) "
                    "SELECT 'Compras', '2026-10-01', 'Ana', 'OK', 'PENDIENTE', id FROM personas"
                ))
            # Each table on its own keeps the person: release them one at a time.
            for release in ("DELETE FROM capacitaciones", "DELETE FROM no_conformidades",
                            "DELETE FROM auditorias"):
                with self.subTest(still_cited_before=release):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text("DELETE FROM personas"))
                with db.engine.begin() as connection:
                    connection.execute(text(release))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM personas"))
            downgrade(directory=MIGRATIONS_DIR, revision="a3c5e7f9b2d4")
            inspector = inspect(db.engine)
            for table, column in links.items():
                self.assertNotIn(column, {c["name"] for c in inspector.get_columns(table)})
            self.assertIn("personas", inspector.get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_competence_tables_guard_their_links_and_downgrade(self) -> None:
        expected = {
            "fk_competencias_requeridas_rol_id_roles_responsabilidades":
                ("roles_responsabilidades", "RESTRICT"),
            "fk_competencias_acreditadas_persona_id_personas": ("personas", "RESTRICT"),
            "fk_competencias_acreditadas_requisito_id": ("competencias_requeridas", "RESTRICT"),
            "fk_competencias_acreditadas_capacitacion_id_capacitaciones":
                ("capacitaciones", "SET NULL"),
            "fk_competencias_acreditadas_evaluador_id_personas": ("personas", "RESTRICT"),
        }
        indexed = {"competencias_requeridas": {"rol_id"},
                   "competencias_acreditadas": {"persona_id", "requisito_id",
                                                "capacitacion_id", "evaluador_id"}}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {
                fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                for table in indexed for fk in inspector.get_foreign_keys(table)
            }
            self.assertLessEqual(expected.items(), foreign_keys.items())
            for table, columns in indexed.items():
                self.assertEqual({f"ix_{table}_{column}" for column in columns},
                                 {i["name"] for i in inspector.get_indexes(table)})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO roles_responsabilidades (rol) VALUES ('Calidad')",
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO capacitaciones (tema, fecha, personal) "
                    "VALUES ('Seguridad', '2026-03-01', 'Ana')",
                    "INSERT INTO competencias_requeridas (rol_id, tipo, descripcion) "
                    "SELECT id_rol, 'formacion', 'Curso' FROM roles_responsabilidades",
                    # Writers outside the ORM rely on the server default for the evaluation.
                    "INSERT INTO competencias_acreditadas (persona_id, requisito_id, evidencia, "
                    "capacitacion_id, fecha_obtencion, evaluador_id) "
                    "SELECT p.id, r.id, 'Certificado', c.id, '2026-03-10', p.id "
                    "FROM personas p, competencias_requeridas r, capacitaciones c",
                ):
                    connection.execute(text(statement))
                self.assertEqual("pendiente", connection.execute(text(
                    "SELECT evaluacion_eficacia FROM competencias_acreditadas")).scalar_one())
            refused = (
                "UPDATE competencias_requeridas SET tipo = 'Formación'",
                "UPDATE competencias_acreditadas SET evaluacion_eficacia = 'otra'",
                "DELETE FROM roles_responsabilidades",
                "DELETE FROM competencias_requeridas",
                "DELETE FROM personas",
            )
            for statement in refused:
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM capacitaciones"))
                self.assertIsNone(connection.execute(text(
                    "SELECT capacitacion_id FROM competencias_acreditadas")).scalar_one())
            downgrade(directory=MIGRATIONS_DIR, revision="b8d2f4a6c1e3")
            self.assertFalse(set(indexed) & set(inspect(db.engine).get_table_names()))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def _nc_states(self) -> dict:
        with db.engine.connect() as connection:
            return dict(connection.execute(
                text("SELECT descripcion, estado FROM no_conformidades")).all())

    def test_nonconformity_states_convert_both_ways(self) -> None:
        legacy = {"a": "Abierta", "b": "En proceso", "c": "Cerrada", "d": "Pendiente revisión"}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="c9e3a5b7d1f4")
            with db.engine.begin() as connection:
                for descripcion, estado in legacy.items():
                    connection.execute(text(
                        "INSERT INTO no_conformidades (descripcion, fecha_detectada, estado) "
                        "VALUES (:d, '2026-01-01', :e)"), {"d": descripcion, "e": estado})
            # env.py reconfigures logging on every run; keep the capture handler.
            with patch("logging.config.fileConfig"), \
                    self.assertLogs("alembic.runtime.migration", "INFO") as logs:
                upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual({"a": "abierta", "b": "accion_planificada", "c": "cerrada",
                              "d": "abierta"}, self._nc_states())
            self.assertTrue(any("4 nonconformity states" in line and "1 unrecognised" in line
                                for line in logs.output), logs.output)
            columns = {c["name"]: c for c in inspect(db.engine).get_columns("no_conformidades")}
            for name in ("origen", "gravedad", "contencion", "causa_raiz",
                         "motivo_cancelacion"):
                self.assertTrue(columns[name]["nullable"], name)
            with db.engine.begin() as connection:
                self.assertEqual((None, None), tuple(connection.execute(text(
                    "SELECT origen, gravedad FROM no_conformidades WHERE descripcion = 'a'"
                )).one()))
                # Writers outside the ORM get the opening state by default.
                connection.execute(text(
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada, origen, "
                    "gravedad) VALUES ('e', '2026-02-01', 'cliente', 'observacion')"))
            self.assertEqual("abierta", self._nc_states()["e"])
            for statement in (
                "UPDATE no_conformidades SET estado = 'Abierta'",
                "UPDATE no_conformidades SET origen = 'Cliente'",
                "UPDATE no_conformidades SET gravedad = 'critica'",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                for descripcion, estado in (("a", "en_verificacion"), ("d", "cancelada")):
                    connection.execute(text(
                        "UPDATE no_conformidades SET estado = :e WHERE descripcion = :d"),
                        {"d": descripcion, "e": estado})
            downgrade(directory=MIGRATIONS_DIR, revision="c9e3a5b7d1f4")
            self.assertEqual({"a": "En proceso", "b": "En proceso", "c": "Cerrada",
                              "d": "Cerrada", "e": "Abierta"}, self._nc_states())
            names = {c["name"] for c in inspect(db.engine).get_columns("no_conformidades")}
            self.assertFalse(names & {"origen", "gravedad", "contencion", "causa_raiz",
                                      "motivo_cancelacion"})
            with db.engine.begin() as connection:  # free text again
                connection.execute(text("UPDATE no_conformidades SET estado = 'Pendiente'"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual({"abierta"}, set(self._nc_states().values()))
            self.assertEqual([], self._schema_differences())


    def test_corrective_actions_table_guards_its_links_and_downgrade(self) -> None:
        table = "acciones_correctivas"
        expected = {
            "fk_acciones_correctivas_no_conformidad_id_no_conformidades":
                ("no_conformidades", "CASCADE"),
            "fk_acciones_correctivas_responsable_id_personas": ("personas", "RESTRICT"),
            "fk_acciones_correctivas_verificador_id_personas": ("personas", "RESTRICT"),
        }
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertEqual(
                {f"ix_{table}_{column}"
                 for column in ("no_conformidad_id", "responsable_id", "verificador_id")},
                {index["name"] for index in inspector.get_indexes(table)})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada) "
                    "VALUES ('Fallo', '2026-10-01')",
                    "INSERT INTO acciones_correctivas (no_conformidad_id, descripcion, "
                    "responsable_id, fecha_prevista, verificador_id) "
                    "SELECT n.id, 'Reajustar', p.id, '2026-10-20', p.id "
                    "FROM no_conformidades n, personas p",
                ):
                    connection.execute(text(statement))
            for statement in (
                "UPDATE acciones_correctivas SET resultado_verificacion = 'Eficaz'",
                "UPDATE acciones_correctivas SET descripcion = NULL",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text(
                    "UPDATE acciones_correctivas SET resultado_verificacion = 'no_eficaz'"))
                connection.execute(text("DELETE FROM no_conformidades"))  # cascades
                self.assertEqual(0, connection.execute(text(
                    "SELECT count(*) FROM acciones_correctivas")).scalar_one())
            downgrade(directory=MIGRATIONS_DIR, revision="e7a9c1d3f5b8")
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def _rows(self, sql: str) -> list[tuple]:
        with db.engine.connect() as connection:
            return [tuple(row) for row in connection.execute(text(sql))]

    def _named_rows(self, sql: str) -> list[dict]:
        """The rows as column-to-value maps, for ``_assert_rows_kept``."""
        with db.engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(text(sql))]

    def _assert_rows_kept(self, before: list[dict], sql: str) -> None:
        """Every row of ``before`` is still there with the same values in its columns.

        Columns that later migrations add to the table are left out, so a test of an older
        step keeps passing when the head grows the table.
        """
        after = self._named_rows(sql)
        self.assertEqual(before, [{column: row[column] for column in before[0]}
                                  for row in after] if before else after)

    def test_documents_become_effective_revisions_and_convert_back(self) -> None:
        moved = {"content", "version", "approved_by", "signature", "issued_date"}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="f8b2d4a6c9e1")
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO documents (title, code, category, version, issued_date, "
                    "approved_by, signature, content, created_at) VALUES "
                    "('Manual', 'MC-1', 'MANUAL_CALIDAD', '2.1', '2026-03-01', 'Dirección', "
                    "'firma', 'Texto A', '2026-01-05 12:00+00'), "
                    "('Proc', 'PO-1', 'OTRO', '1.0', NULL, NULL, NULL, 'Texto B', "
                    "'2026-02-07 12:00+00'), "
                    "('Antiguo', 'AN-1', 'OTRO', '1', NULL, NULL, NULL, 'Texto C', NULL)"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([
                ("MC-1", 1, "vigente", "Texto A", "2.1", "Dirección", "firma", date(2026, 3, 1)),
                ("PO-1", 1, "vigente", "Texto B", "1.0", None, None, date(2026, 2, 7)),
                ("AN-1", 1, "vigente", "Texto C", "1", None, None, None),
            ], self._rows(
                "SELECT d.code, r.numero, r.estado, r.content, r.legacy_version, "
                "r.legacy_approved_by, r.legacy_signature, r.effective_from "
                "FROM document_revisions r JOIN documents d ON d.id = r.document_id "
                "ORDER BY d.id"))
            columns = {c["name"]: c for c in inspect(db.engine).get_columns("documents")}
            self.assertFalse(moved & set(columns))
            for name in ("owner_id", "next_review_date", "withdrawn_at", "withdrawn_reason",
                         "withdrawn_by_id"):
                self.assertTrue(columns[name]["nullable"], name)
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    # MC-1 gets a draft; PO-1 a second revision in force, approved by Ana.
                    "INSERT INTO document_revisions (document_id, numero, estado, content) "
                    "SELECT id, 2, 'borrador', 'Borrador A' FROM documents WHERE code = 'MC-1'",
                    "UPDATE document_revisions SET estado = 'obsoleto' WHERE document_id = "
                    "(SELECT id FROM documents WHERE code = 'PO-1')",
                    "INSERT INTO document_revisions (document_id, numero, estado, content, "
                    "approver_id, effective_from) SELECT d.id, 2, 'vigente', 'Texto B2', p.id, "
                    "'2026-10-01' FROM documents d, personas p WHERE d.code = 'PO-1'",
                    "INSERT INTO documents (title, code, category) VALUES ('Nuevo', 'NU-1', 'OTRO')",
                    "INSERT INTO document_revisions (document_id, numero, estado, content) "
                    "SELECT id, 1, 'borrador', 'Borrador D' FROM documents WHERE code = 'NU-1'",
                ):
                    connection.execute(text(statement))
            for statement in (
                "INSERT INTO document_revisions (document_id, numero, estado, content) "
                "SELECT id, 3, 'vigente', 'x' FROM documents WHERE code = 'PO-1'",
                "INSERT INTO document_revisions (document_id, numero, estado, content) "
                "SELECT id, 3, 'en_revision', 'x' FROM documents WHERE code = 'MC-1'",
                "INSERT INTO document_revisions (document_id, numero, estado, content) "
                "SELECT id, 2, 'obsoleto', 'x' FROM documents WHERE code = 'MC-1'",
                "UPDATE document_revisions SET estado = 'Vigente'",
                "DELETE FROM documents WHERE code = 'AN-1'",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="f8b2d4a6c9e1")
            self.assertNotIn("document_revisions", inspect(db.engine).get_table_names())
            self.assertEqual([
                ("MC-1", "Texto A", "2.1", "Dirección", "firma", date(2026, 3, 1)),
                ("PO-1", "Texto B2", "2", "Ana", None, date(2026, 10, 1)),
                ("AN-1", "Texto C", "1", None, None, None),
                ("NU-1", "Borrador D", "1", None, None, None),
            ], self._rows("SELECT code, content, version, approved_by, signature, issued_date "
                          "FROM documents ORDER BY id"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual(4, self._rows("SELECT count(*) FROM document_revisions")[0][0])
            self.assertEqual([], self._schema_differences())

    def test_revision_attachments_are_complete_unique_and_downgrade(self) -> None:
        attachment = ("attachment_name", "attachment_path", "attachment_size",
                      "attachment_sha256", "attachment_mime")
        insert = ("INSERT INTO document_revisions (document_id, numero, estado, content, "
                  + ", ".join(attachment) + ") SELECT id, 1, 'borrador', 'x', 'a.pdf', '"
                  + "a" * 32 + "', 10, '" + "f" * 64 + "', 'application/pdf' FROM documents "
                  "WHERE code = '{code}'")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO documents (title, code, category) "
                                        "VALUES ('M', 'M-1', 'OTRO'), ('N', 'N-1', 'OTRO')"))
                connection.execute(text(insert.format(code="M-1")))
            for statement in (
                insert.format(code="N-1"),  # two revisions sharing one stored file
                "UPDATE document_revisions SET attachment_sha256 = NULL",
                "UPDATE document_revisions SET attachment_name = NULL",
                "UPDATE document_revisions SET attachment_size = 0",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text("UPDATE document_revisions SET "
                                        + ", ".join(f"{c} = NULL" for c in attachment)))
            downgrade(directory=MIGRATIONS_DIR, revision="a7d3f5b9c2e4")
            columns = {c["name"] for c in inspect(db.engine).get_columns("document_revisions")}
            self.assertFalse(set(attachment) & columns)
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_audit_programmes_and_planning_fields_guard_their_links_and_downgrade(self) -> None:
        planning = {"programa_id", "alcance", "criterios", "responsable_area_id"}
        expected = {
            "fk_auditorias_programa_id_programas_auditoria": ("programas_auditoria", "RESTRICT"),
            "fk_auditorias_responsable_area_id_personas": ("personas", "RESTRICT"),
            "fk_programas_auditoria_aprobado_por_id_personas": ("personas", "RESTRICT"),
            "fk_auditoria_equipo_auditoria_id_auditorias": ("auditorias", "CASCADE"),
            "fk_auditoria_equipo_persona_id_personas": ("personas", "RESTRICT"),
        }
        programme = ("INSERT INTO programas_auditoria (anio, objetivos, alcance) "
                     "VALUES ({anio}, 'Objetivos', 'Alcance')")
        team = ("INSERT INTO auditoria_equipo (auditoria_id, persona_id) "
                "SELECT a.id, p.id FROM auditorias a, personas p")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="c3e8a1f6d4b2")
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO auditorias (area_auditada, fecha, auditor, resultado, estado) "
                    "VALUES ('Compras', '2026-03-01', 'Luis', 'OK', 'PENDIENTE')"))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            columns = {c["name"]: c for c in inspector.get_columns("auditorias")}
            for name in planning:
                self.assertTrue(columns[name]["nullable"], name)
            self.assertEqual([(None, None, None, None)], self._rows(
                "SELECT programa_id, alcance, criterios, responsable_area_id FROM auditorias"))
            foreign_keys = {
                fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                for table in ("auditorias", "programas_auditoria", "auditoria_equipo")
                for fk in inspector.get_foreign_keys(table)
            }
            self.assertLessEqual(expected.items(), foreign_keys.items())
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    programme.format(anio=2026),
                    "UPDATE auditorias SET programa_id = (SELECT id FROM programas_auditoria), "
                    "responsable_area_id = (SELECT id FROM personas)",
                    team,
                ):
                    connection.execute(text(statement))
            self.assertEqual([("borrador",)], self._rows("SELECT estado FROM programas_auditoria"))
            for statement in (
                programme.format(anio=2026),  # one programme per year
                programme.format(anio=1999),
                programme.format(anio=2101),
                "UPDATE programas_auditoria SET estado = 'Aprobado'",
                "UPDATE programas_auditoria SET estado = 'aprobado'",  # no date nor approver
                "UPDATE programas_auditoria SET objetivos = NULL",
                team,  # the same person twice in one team
                "DELETE FROM programas_auditoria",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text(
                    "UPDATE programas_auditoria SET estado = 'aprobado', "
                    "aprobado_en = '2026-01-15', aprobado_por_id = (SELECT id FROM personas)"))
                connection.execute(text("DELETE FROM auditorias"))  # cascades to the team
                self.assertEqual(0, connection.execute(text(
                    "SELECT count(*) FROM auditoria_equipo")).scalar_one())
            downgrade(directory=MIGRATIONS_DIR, revision="c3e8a1f6d4b2")
            inspector = inspect(db.engine)
            self.assertFalse({"programas_auditoria", "auditoria_equipo"}
                             & set(inspector.get_table_names()))
            self.assertFalse(planning & {c["name"] for c in inspector.get_columns("auditorias")})
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_audit_findings_guard_their_links_and_downgrade(self) -> None:
        table = "hallazgos_auditoria"
        expected = {
            "fk_hallazgos_auditoria_auditoria_id_auditorias": ("auditorias", "RESTRICT"),
            "fk_hallazgos_auditoria_no_conformidad_id_no_conformidades":
                ("no_conformidades", "SET NULL"),
        }
        finding = ("INSERT INTO hallazgos_auditoria (auditoria_id, tipo, descripcion, "
                   "no_conformidad_id) SELECT a.id, '{tipo}', 'Firma ausente', {link} "
                   "FROM auditorias a")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="d7f1b3a5c9e2")
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO auditorias (area_auditada, fecha, auditor, resultado, estado) "
                    "VALUES ('Compras', '2026-03-01', 'Luis', 'OK', 'PENDIENTE')"))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertIn(f"ix_{table}_auditoria_id",
                          {index["name"] for index in inspector.get_indexes(table)})
            self.assertEqual([["no_conformidad_id"]],
                             [u["column_names"] for u in inspector.get_unique_constraints(table)])
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada) "
                    "VALUES ('Firma ausente', '2026-03-01')"))
                connection.execute(text(finding.format(
                    tipo="nc_mayor", link="(SELECT id FROM no_conformidades)")))
                connection.execute(text(finding.format(tipo="observacion", link="NULL")))
            for statement in (
                finding.format(tipo="nc_mayor", link="(SELECT id FROM no_conformidades)"),
                finding.format(tipo="No conformidad mayor", link="NULL"),
                "UPDATE hallazgos_auditoria SET descripcion = NULL",
                "UPDATE hallazgos_auditoria SET auditoria_id = NULL",
                "DELETE FROM auditorias",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM no_conformidades"))  # clears the link
            self.assertEqual([(None,), (None,)], self._rows(
                "SELECT no_conformidad_id FROM hallazgos_auditoria ORDER BY id"))
            downgrade(directory=MIGRATIONS_DIR, revision="d7f1b3a5c9e2")
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_quality_objectives_guard_their_links_and_downgrade(self) -> None:
        objectives, measurements = "objetivos_calidad", "mediciones_objetivo"
        expected = {
            "fk_objetivos_calidad_proceso_id_procesos_operacion":
                ("procesos_operacion", "RESTRICT"),
            "fk_objetivos_calidad_responsable_id_personas": ("personas", "RESTRICT"),
            "fk_mediciones_objetivo_objetivo_id_objetivos_calidad":
                ("objetivos_calidad", "RESTRICT"),
            "fk_mediciones_objetivo_registrado_por_id_personas": ("personas", "RESTRICT"),
        }
        objective = ("INSERT INTO objetivos_calidad (titulo, indicador, meta, sentido, "
                     "responsable_id, anio, fecha_inicio, fecha_limite, frecuencia) "
                     "SELECT 'Entregas', '% a tiempo', 95, '{sentido}', p.id, {anio}, "
                     "'2026-01-01', '{limite}', 'mensual' FROM personas p")
        measurement = ("INSERT INTO mediciones_objetivo (objetivo_id, fecha, valor) "
                       "SELECT id, '2026-01-31', 96.5 FROM objetivos_calidad")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="e9c2a4f6b8d1")
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (objectives, measurements)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertIn(f"ix_{measurements}_objetivo_id",
                          {index["name"] for index in inspector.get_indexes(measurements)})
            self.assertEqual([["objetivo_id", "fecha"]], [
                u["column_names"] for u in inspector.get_unique_constraints(measurements)])
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    objective.format(sentido="mayor_igual", anio=2026, limite="2026-12-31"),
                    "UPDATE objetivos_calidad SET proceso_id = "
                    "(SELECT id_proceso FROM procesos_operacion)",
                    measurement,
                ):
                    connection.execute(text(statement))
            self.assertEqual([("activo", Decimal("95.0000"), Decimal("96.5000"))], self._rows(
                "SELECT o.estado, o.meta, m.valor FROM objetivos_calidad o "
                "JOIN mediciones_objetivo m ON m.objetivo_id = o.id"))
            for statement in (
                measurement,  # one measurement per objective and date
                objective.format(sentido="≥", anio=2026, limite="2026-12-31"),
                objective.format(sentido="mayor_igual", anio=1999, limite="2026-12-31"),
                objective.format(sentido="mayor_igual", anio=2026, limite="2025-12-31"),
                "UPDATE objetivos_calidad SET estado = 'Activo'",
                "UPDATE objetivos_calidad SET frecuencia = 'semanal'",
                "UPDATE objetivos_calidad SET meta = NULL",
                "DELETE FROM objetivos_calidad",
                "DELETE FROM procesos_operacion",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="e9c2a4f6b8d1")
            self.assertFalse({objectives, measurements}
                             & set(inspect(db.engine).get_table_names()))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_management_reviews_guard_their_links_and_downgrade(self) -> None:
        reviews, actions, attendees = (
            "revisiones_direccion", "acciones_revision", "revision_asistentes")
        expected = {
            "fk_revisiones_direccion_celebrada_por_id_personas": ("personas", "RESTRICT"),
            "fk_revision_asistentes_revision_id_revisiones_direccion": (reviews, "CASCADE"),
            "fk_revision_asistentes_persona_id_personas": ("personas", "RESTRICT"),
            "fk_acciones_revision_revision_id_revisiones_direccion": (reviews, "RESTRICT"),
            "fk_acciones_revision_responsable_id_personas": ("personas", "RESTRICT"),
        }
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="b4d6f8a1c3e5")
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (reviews, actions, attendees)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertLessEqual(
                {f"ix_{actions}_revision_id", f"ix_{actions}_responsable_id"},
                {index["name"] for index in inspector.get_indexes(actions)})
            self.assertIn(f"ix_{attendees}_persona_id",
                          {index["name"] for index in inspector.get_indexes(attendees)})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO revisiones_direccion (fecha, periodo_desde, periodo_hasta) "
                    "VALUES ('2026-07-10', '2026-04-01', '2026-06-30')",
                    "INSERT INTO revision_asistentes (revision_id, persona_id) "
                    "SELECT r.id, p.id FROM revisiones_direccion r, personas p",
                    "INSERT INTO acciones_revision (revision_id, tipo, descripcion, "
                    "responsable_id, fecha_limite) SELECT r.id, 'mejora', 'Automatizar', p.id, "
                    "'2026-12-31' FROM revisiones_direccion r, personas p",
                ):
                    connection.execute(text(statement))
            self.assertEqual([("borrador", None, "pendiente")], self._rows(
                "SELECT r.estado, r.datos_entrada, a.estado FROM revisiones_direccion r "
                "JOIN acciones_revision a ON a.revision_id = r.id"))
            for statement in (
                "UPDATE revisiones_direccion SET estado = 'celebrada'",  # without its inputs
                "UPDATE revisiones_direccion SET datos_entrada = '{}'",  # a draft has none
                "UPDATE revisiones_direccion SET estado = 'Borrador'",
                "UPDATE revisiones_direccion SET periodo_hasta = '2026-07-11'",
                "UPDATE revisiones_direccion SET fecha_cierre = '2026-10-12'",
                "UPDATE acciones_revision SET estado = 'completada'",  # without its date
                "UPDATE acciones_revision SET tipo = 'otra'",
                "DELETE FROM revisiones_direccion",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM acciones_revision"))
                connection.execute(text("DELETE FROM revisiones_direccion"))  # and its attendees
            self.assertEqual([(0,)], self._rows(f"SELECT count(*) FROM {attendees}"))
            downgrade(directory=MIGRATIONS_DIR, revision="b4d6f8a1c3e5")
            self.assertFalse({reviews, actions, attendees}
                             & set(inspect(db.engine).get_table_names()))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_risks_and_opportunities_move_to_their_registers_and_downgrade(self) -> None:
        old, risks, opportunities, actions = (
            "riesgos_oportunidades", "riesgos", "oportunidades", "acciones_riesgo")
        expected = {
            **{f"fk_{table}_{column}_{target}": (target, "RESTRICT")
               for table in (risks, opportunities)
               for column, target in (("parte_interesada_id", "partes_interesadas"),
                                      ("proceso_id", "procesos_operacion"),
                                      ("responsable_id", "personas"))},
            f"fk_{actions}_riesgo_id_{risks}": (risks, "RESTRICT"),
            f"fk_{actions}_oportunidad_id_{opportunities}": (opportunities, "RESTRICT"),
            f"fk_{actions}_responsable_id_personas": ("personas", "RESTRICT"),
        }
        legacy = ("SELECT id_riesgo, tipo, descripcion, objetivo_calidad, plan_accion, "
                  f"created_at, created_by_id FROM {old} ORDER BY id_riesgo")
        moved = ("SELECT id, titulo, descripcion, origen, estado, fecha_identificacion, notas, "
                 "fecha_revision, responsable_id, created_at, updated_at, created_by_id "
                 "FROM {} ORDER BY id")
        long_line = "Dependencia de un único proveedor de acero " * 6  # over 200 characters
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="a9c1e3f5d7b2")
            with db.engine.begin() as connection:
                user_id = connection.execute(text(
                    "INSERT INTO users (username, password, role) "
                    "VALUES ('legacy', 'x', 'OPERATIVO') RETURNING id")).scalar_one()
                connection.execute(text(
                    f"INSERT INTO {old} (tipo, descripcion, objetivo_calidad, plan_accion, "
                    "created_at, updated_at, created_by_id, updated_by_id) VALUES "
                    "('Riesgo', :one, 'Retener talento', 'Plan de carrera', "
                    " '2026-03-31 12:00+00', '2026-04-02 12:00+00', :user, :user), "
                    "('Oportunidad', 'Nuevo mercado', NULL, 'Estudio de mercado', "
                    " NULL, NULL, NULL, NULL), "
                    "('Riesgo', :three, NULL, NULL, '2026-02-01 12:00+00', NULL, NULL, NULL), "
                    "('Oportunidad', :four, 'Mejorar la imagen', '  ', "
                    " '2026-04-15 12:00+00', NULL, NULL, NULL), "
                    "('Riesgo', '  ', '', NULL, NULL, NULL, NULL, NULL)"
                ), {"one": "Rotación de personal\nSalida de técnicos clave", "user": user_id,
                    "three": f"{long_line}\nSegunda línea",
                    "four": "\n  Certificar ISO 14001  \r\nAmpliar el alcance"})
            before = self._rows(legacy)
            upgrade(directory=MIGRATIONS_DIR, revision="c6e8a2f4b1d9")  # RO-2 drops the old table
            (today,) = self._rows("SELECT CURRENT_DATE")[0]
            created = {row[0]: row[5:] for row in self._rows(
                f"SELECT id_riesgo, tipo, descripcion, objetivo_calidad, plan_accion, "
                f"created_at, updated_at, created_by_id FROM {old}")}
            self.assertEqual([
                (1, "Rotación de personal", "Rotación de personal\nSalida de técnicos clave",
                 "interno", "identificado", date(2026, 3, 31),
                 "Objetivo de la calidad: Retener talento\n\nPlan de acción: Plan de carrera",
                 None, None, *created[1]),
                (3, long_line[:200].rstrip(), f"{long_line}\nSegunda línea", "interno",
                 "identificado", date(2026, 2, 1), None, None, None, *created[3]),
                (5, "Riesgo 5", "  ", "interno", "identificado", today, None, None, None,
                 *created[5]),
            ], self._rows(moved.format(risks)))
            self.assertEqual([
                (2, "Nuevo mercado", "Nuevo mercado", "interno", "identificada", today,
                 "Plan de acción: Estudio de mercado", None, None, *created[2]),
                (4, "Certificar ISO 14001", "\n  Certificar ISO 14001  \r\nAmpliar el alcance",
                 "interno", "identificada", date(2026, 4, 15),
                 "Objetivo de la calidad: Mejorar la imagen", None, None, *created[4]),
            ], self._rows(moved.format(opportunities)))
            self.assertEqual(user_id, created[1][2])
            self.assertEqual(before, self._rows(legacy))  # kept until RO-2 drops it
            self.assertEqual([(None,) * 6], self._rows(
                "SELECT max(probabilidad), max(impacto), max(probabilidad_residual), "
                "max(impacto_residual), max(tratamiento), max(parte_interesada_id) "
                f"FROM {risks}"))
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (risks, opportunities, actions)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            for table, columns in ((risks, ("parte_interesada_id", "proceso_id",
                                            "responsable_id")),
                                   (opportunities, ("parte_interesada_id", "proceso_id",
                                                    "responsable_id")),
                                   (actions, ("riesgo_id", "oportunidad_id",
                                              "responsable_id"))):
                self.assertLessEqual({f"ix_{table}_{column}" for column in columns},
                                     {index["name"] for index in inspector.get_indexes(table)})
            with db.engine.begin() as connection:
                # New rows are numbered after the copied ones.
                self.assertEqual(6, connection.execute(text(
                    f"INSERT INTO {risks} (titulo, descripcion, origen, fecha_identificacion) "
                    "VALUES ('Nuevo', 'Nuevo', 'externo', '2026-10-17') RETURNING id"
                )).scalar_one())
                self.assertEqual(5, connection.execute(text(
                    f"INSERT INTO {opportunities} (titulo, descripcion, origen, "
                    "fecha_identificacion) VALUES ('Nueva', 'Nueva', 'externo', '2026-10-17') "
                    "RETURNING id")).scalar_one())
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    "INSERT INTO partes_interesadas (nombre) VALUES ('Clientes')",
                    f"UPDATE {risks} SET responsable_id = (SELECT id FROM personas), "
                    "proceso_id = (SELECT id_proceso FROM procesos_operacion), "
                    "parte_interesada_id = (SELECT id_interesado FROM partes_interesadas), "
                    "probabilidad = 4, impacto = 5, tratamiento = 'mitigar', "
                    "probabilidad_residual = 2, impacto_residual = 2, estado = 'controlado'",
                    f"UPDATE {opportunities} SET responsable_id = (SELECT id FROM personas), "
                    "beneficio = 3, viabilidad = 5, decision = 'aprovechar'",
                    f"INSERT INTO {actions} (riesgo_id, descripcion, responsable_id, "
                    f"fecha_limite) SELECT r.id, 'Plan de carrera', p.id, '2026-12-31' "
                    f"FROM {risks} r, personas p WHERE r.id = 1",
                    f"INSERT INTO {actions} (oportunidad_id, descripcion, responsable_id, "
                    f"fecha_limite, estado, fecha_completada, eficacia, fecha_evaluacion) "
                    f"SELECT o.id, 'Estudio', p.id, '2026-12-31', 'completada', '2026-11-30', "
                    f"'eficaz', '2027-01-15' FROM {opportunities} o, personas p WHERE o.id = 2",
                ):
                    connection.execute(text(statement))
            for statement in (
                f"UPDATE {risks} SET probabilidad = NULL",  # half an assessment
                f"UPDATE {risks} SET impacto = 6",
                f"UPDATE {risks} SET impacto_residual = NULL",
                f"UPDATE {risks} SET probabilidad_residual = 0",
                f"UPDATE {risks} SET origen = 'Interno'",
                f"UPDATE {risks} SET tratamiento = 'compartir'",
                f"UPDATE {risks} SET estado = 'Identificado'",
                f"UPDATE {opportunities} SET viabilidad = NULL",
                f"UPDATE {opportunities} SET beneficio = 0",
                f"UPDATE {opportunities} SET decision = 'Aprovechar'",
                f"UPDATE {opportunities} SET estado = 'identificado'",
                f"UPDATE {actions} SET riesgo_id = 1, oportunidad_id = 2",
                f"UPDATE {actions} SET riesgo_id = NULL, oportunidad_id = NULL",
                f"UPDATE {actions} SET estado = 'completada' WHERE riesgo_id = 1",
                f"UPDATE {actions} SET fecha_completada = '2026-11-30' WHERE riesgo_id = 1",
                f"UPDATE {actions} SET eficacia = 'eficaz', fecha_evaluacion = '2027-01-15' "
                "WHERE riesgo_id = 1",
                f"UPDATE {actions} SET fecha_evaluacion = NULL",
                f"UPDATE {actions} SET estado = 'Pendiente'",
                f"UPDATE {actions} SET eficacia = 'Eficaz'",
                f"DELETE FROM {risks} WHERE id = 1",
                f"DELETE FROM {opportunities} WHERE id = 2",
                "DELETE FROM personas",
                "DELETE FROM procesos_operacion",
                "DELETE FROM partes_interesadas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="a9c1e3f5d7b2")
            self.assertFalse({risks, opportunities, actions}
                             & set(inspect(db.engine).get_table_names()))
            self.assertEqual(before, self._rows(legacy))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([(3, 2, 0)], self._rows(
                f"SELECT (SELECT count(*) FROM {risks}), (SELECT count(*) FROM "
                f"{opportunities}), (SELECT count(*) FROM {actions})"))
            self.assertEqual([], self._schema_differences())

    def test_rows_written_after_the_copy_reach_the_registers_and_move_back(self) -> None:
        """RO-2 (e3b5d7f9a1c4) re-syncs the old table into the registers, then drops it."""
        old, risks, opportunities, actions = (
            "riesgos_oportunidades", "riesgos", "oportunidades", "acciones_riesgo")
        legacy = ("SELECT id_riesgo, tipo, descripcion, objetivo_calidad, plan_accion, "
                  f"created_at, updated_at, created_by_id FROM {old} ORDER BY id_riesgo")
        moved = "SELECT id, titulo, descripcion, notas, updated_at FROM {} ORDER BY id"
        insert = (f"INSERT INTO {old} (tipo, descripcion, objetivo_calidad, plan_accion, "
                  "created_at, updated_at) VALUES (:tipo, :descripcion, :objetivo, :plan, "
                  ":created, :created)")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="a9c1e3f5d7b2")
            with db.engine.begin() as connection:
                for tipo, descripcion, objetivo, plan in (
                    ("Riesgo", "Rotación de personal", None, "Plan de carrera"),
                    ("Oportunidad", "Nuevo mercado", "Crecer un 10 %", None),
                    ("Riesgo", "Riesgo que se elimina", None, None),
                    ("Oportunidad", "Cambia de tipo", None, None),
                ):
                    connection.execute(text(insert), {
                        "tipo": tipo, "descripcion": descripcion, "objetivo": objetivo,
                        "plan": plan, "created": "2026-03-01 12:00+00"})
            upgrade(directory=MIGRATIONS_DIR, revision="c6e8a2f4b1d9")
            with db.engine.begin() as connection:  # the old service keeps writing until RO-2
                connection.execute(text(insert), {
                    "tipo": "Riesgo", "descripcion": "Corte de suministro\nProveedor único",
                    "objetivo": "Entregas a tiempo", "plan": "Segundo proveedor",
                    "created": "2026-10-01 12:00+00"})
                for statement in (
                    f"UPDATE {old} SET descripcion = 'Rotación de técnicos', "
                    "plan_accion = 'Plan de carrera y salario', "
                    "updated_at = '2026-10-02 12:00+00' WHERE id_riesgo = 1",
                    f"DELETE FROM {old} WHERE id_riesgo = 3",
                    f"UPDATE {old} SET tipo = 'Riesgo' WHERE id_riesgo = 4",
                ):
                    connection.execute(text(statement))
            upgrade(directory=MIGRATIONS_DIR)
            tables = set(inspect(db.engine).get_table_names())
            self.assertNotIn(old, tables)
            self.assertEqual([(0,)], self._rows(
                "SELECT count(*) FROM pg_type WHERE typname = 'tipoenum'"))
            stamp = self._rows(f"SELECT updated_at FROM {risks} WHERE id = 1")[0][0]
            self.assertEqual("2026-10-02", stamp.date().isoformat())
            self.assertEqual([
                (1, "Rotación de técnicos", "Rotación de técnicos",
                 "Plan de acción: Plan de carrera y salario"),
                (4, "Cambia de tipo", "Cambia de tipo", None),
                (5, "Corte de suministro", "Corte de suministro\nProveedor único",
                 "Objetivo de la calidad: Entregas a tiempo\n\n"
                 "Plan de acción: Segundo proveedor"),
            ], [row[:4] for row in self._rows(moved.format(risks))])
            self.assertEqual([(2, "Nuevo mercado", "Nuevo mercado",
                               "Objetivo de la calidad: Crecer un 10 %")],
                             [row[:4] for row in self._rows(moved.format(opportunities))])
            with db.engine.begin() as connection:
                self.assertEqual(6, connection.execute(text(
                    f"INSERT INTO {risks} (titulo, descripcion, origen, fecha_identificacion, "
                    "notas) VALUES ('Nuevo', 'Riesgo nuevo', 'externo', '2026-10-17', "
                    "'Nota libre') RETURNING id")).scalar_one())
                self.assertEqual(3, connection.execute(text(
                    f"INSERT INTO {opportunities} (titulo, descripcion, origen, "
                    "fecha_identificacion) VALUES ('Nueva', 'Oportunidad nueva', 'interno', "
                    "'2026-10-17') RETURNING id")).scalar_one())
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    f"UPDATE {risks} SET probabilidad = 4, impacto = 4, "
                    "responsable_id = (SELECT id FROM personas) WHERE id = 1",
                    f"INSERT INTO {actions} (riesgo_id, descripcion, responsable_id, "
                    f"fecha_limite) SELECT 1, 'Plan', id, '2026-12-31' FROM personas",
                ):
                    connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="c6e8a2f4b1d9")
            # Risks come back first, then opportunities, each in id order, with new ids.
            self.assertEqual([
                (1, "Riesgo", "Rotación de técnicos", None, "Plan de carrera y salario"),
                (2, "Riesgo", "Cambia de tipo", None, None),
                (3, "Riesgo", "Corte de suministro\nProveedor único", "Entregas a tiempo",
                 "Segundo proveedor"),
                (4, "Riesgo", "Riesgo nuevo", None, "Nota libre"),
                (5, "Oportunidad", "Nuevo mercado", "Crecer un 10 %", None),
                (6, "Oportunidad", "Oportunidad nueva", None, None),
            ], [row[:5] for row in self._rows(legacy)])
            self.assertEqual(stamp, self._rows(legacy)[0][6])
            # The registers are rebuilt from it, as RO-1 left them: keyed by the old ids.
            ids = "SELECT id FROM {} ORDER BY id"
            self.assertEqual([(1,), (2,), (3,), (4,)], self._rows(ids.format(risks)))
            self.assertEqual([(5,), (6,)], self._rows(ids.format(opportunities)))
            self.assertEqual([(0, None)], self._rows(
                f"SELECT (SELECT count(*) FROM {actions}), max(probabilidad) FROM {risks}"))
            with db.engine.begin() as connection:
                self.assertEqual(7, connection.execute(text(
                    f"INSERT INTO {old} (tipo, descripcion) VALUES ('Riesgo', 'Otro') "
                    "RETURNING id_riesgo")).scalar_one())
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([(1,), (2,), (3,), (4,), (7,)], self._rows(ids.format(risks)))
            self.assertEqual([], self._schema_differences())

    def test_process_and_role_registers_guard_their_links_and_downgrade(self) -> None:
        """RG-1 (f5a7c9e1b3d6): process owner, type and relations; the roles' reporting line."""
        processes, roles, relations = "procesos_operacion", "roles_responsabilidades", \
            "proceso_relaciones"
        expected = {
            "fk_procesos_operacion_responsable_id_personas": ("personas", "RESTRICT"),
            "fk_proceso_relaciones_proceso_id_procesos_operacion": (processes, "RESTRICT"),
            "fk_proceso_relaciones_relacionado_id_procesos_operacion": (processes, "RESTRICT"),
            "fk_roles_responsabilidades_reporta_a_id_roles_responsabilidades":
                (roles, "RESTRICT"),
        }
        added = {processes: {"tipo", "responsable_id", "entradas", "salidas", "recursos",
                             "criterios_aceptacion"},
                 roles: {"responsabilidades", "autoridades", "reporta_a_id"}}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="e3b5d7f9a1c4")
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO procesos_operacion (proceso, criterio_calidad) "
                    "VALUES ('Compras', 'Homologados'), ('Ventas', NULL)",
                    "INSERT INTO roles_responsabilidades (rol) VALUES ('Dirección'), ('Calidad')",
                ):
                    connection.execute(text(statement))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (processes, roles, relations)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertEqual(["proceso_id", "relacionado_id"],
                             inspector.get_pk_constraint(relations)["constrained_columns"])
            self.assertLessEqual(
                {f"ix_{processes}_responsable_id", f"ix_{roles}_reporta_a_id",
                 f"ix_{relations}_relacionado_id"},
                {index["name"] for table in (processes, roles, relations)
                 for index in inspector.get_indexes(table)})
            # Rows that predate the columns keep their values and NULL in the new ones.
            self.assertEqual([("Compras", "Homologados", None, None, None),
                              ("Ventas", None, None, None, None)], self._rows(
                "SELECT proceso, criterio_calidad, tipo, responsable_id, criterios_aceptacion "
                "FROM procesos_operacion ORDER BY id_proceso"))
            self.assertEqual([("Dirección", None, None)], self._rows(
                "SELECT rol, responsabilidades, reporta_a_id FROM roles_responsabilidades "
                "WHERE id_rol = 1"))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "UPDATE procesos_operacion SET tipo = 'operativo', responsable_id = "
                    "(SELECT id FROM personas)",
                    "INSERT INTO proceso_relaciones (proceso_id, relacionado_id) VALUES (1, 2)",
                    "UPDATE roles_responsabilidades SET reporta_a_id = 1 WHERE id_rol = 2",
                ):
                    connection.execute(text(statement))
            for statement in (
                "INSERT INTO proceso_relaciones (proceso_id, relacionado_id) VALUES (1, 1)",
                "INSERT INTO proceso_relaciones (proceso_id, relacionado_id) VALUES (2, 1)",
                "INSERT INTO proceso_relaciones (proceso_id, relacionado_id) VALUES (1, 2)",
                "INSERT INTO proceso_relaciones (proceso_id, relacionado_id) VALUES (1, 99)",
                "UPDATE procesos_operacion SET tipo = 'Operativo'",
                "UPDATE procesos_operacion SET responsable_id = 99",
                "UPDATE roles_responsabilidades SET reporta_a_id = id_rol WHERE id_rol = 1",
                "DELETE FROM procesos_operacion WHERE id_proceso = 2",
                "DELETE FROM roles_responsabilidades WHERE id_rol = 1",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="e3b5d7f9a1c4")
            inspector = inspect(db.engine)
            self.assertNotIn(relations, inspector.get_table_names())
            for table, columns in added.items():
                with self.subTest(downgraded=table):
                    self.assertFalse(columns & {c["name"] for c in inspector.get_columns(table)})
            self.assertEqual([("Compras", "Homologados"), ("Ventas", None)], self._rows(
                "SELECT proceso, criterio_calidad FROM procesos_operacion ORDER BY id_proceso"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_external_providers_guard_their_links_and_downgrade(self) -> None:
        """EP-1 (d2f4a6c8e1b3): providers, their processes and evaluations; the NC link."""
        providers, links, evaluations, ncs = ("proveedores", "proveedor_procesos",
                                              "evaluaciones_proveedor", "no_conformidades")
        expected = {
            "fk_proveedores_decidido_por_id_personas": ("personas", "RESTRICT"),
            "fk_proveedor_procesos_proveedor_id_proveedores": (providers, "RESTRICT"),
            "fk_proveedor_procesos_proceso_id_procesos_operacion":
                ("procesos_operacion", "RESTRICT"),
            "fk_evaluaciones_proveedor_proveedor_id_proveedores": (providers, "RESTRICT"),
            "fk_evaluaciones_proveedor_evaluador_id_personas": ("personas", "RESTRICT"),
            "fk_no_conformidades_proveedor_id_proveedores": (providers, "RESTRICT"),
        }
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="f5a7c9e1b3d6")
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada, estado, origen) "
                    "VALUES ('Lote defectuoso', '2026-09-01', 'abierta', 'proveedor')",
                ):
                    connection.execute(text(statement))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (providers, links, evaluations, ncs)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertEqual(["proveedor_id", "proceso_id"],
                             inspector.get_pk_constraint(links)["constrained_columns"])
            self.assertLessEqual(
                {f"ix_{providers}_decidido_por_id", f"ix_{links}_proceso_id",
                 f"ix_{evaluations}_proveedor_id", f"ix_{evaluations}_evaluador_id",
                 f"ix_{ncs}_proveedor_id"},
                {index["name"] for table in (providers, links, evaluations, ncs)
                 for index in inspector.get_indexes(table)})
            self.assertEqual({f"uq_{providers}_nombre", f"uq_{providers}_nif"},
                             {c["name"] for c in inspector.get_unique_constraints(providers)})
            # The nonconformity that predates the link keeps its values and no provider.
            self.assertEqual([("Lote defectuoso", "proveedor", None)], self._rows(
                "SELECT descripcion, origen, proveedor_id FROM no_conformidades"))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO proveedores (nombre, nif, tipo_suministro) "
                    "VALUES ('Aceros', 'B12345678', 'proceso_externalizado')",
                    "INSERT INTO proveedores (nombre, tipo_suministro, estado, fecha_estado, "
                    "decidido_por_id, motivo_estado) VALUES ('Pinturas', 'producto', "
                    "'bloqueado', '2026-10-01', 1, 'Calidad')",
                    "INSERT INTO proveedores (nombre, tipo_suministro, estado, fecha_estado) "
                    "VALUES ('Cartón', 'servicio', 'aprobado', '2026-10-01')",
                    "INSERT INTO proveedor_procesos (proveedor_id, proceso_id) VALUES (1, 1)",
                    "INSERT INTO evaluaciones_proveedor (proveedor_id, fecha, evaluador_id, "
                    "calidad, plazo, servicio, documentacion, fecha_proxima) "
                    "VALUES (1, '2026-10-01', 1, 1, 5, 3, 4, '2027-04-01')",
                    "UPDATE no_conformidades SET proveedor_id = 2",
                ):
                    connection.execute(text(statement))
            self.assertEqual([("Aceros", "pendiente", None)], self._rows(
                "SELECT nombre, estado, fecha_estado FROM proveedores WHERE id = 1"))
            for statement in (
                "INSERT INTO proveedores (nombre, tipo_suministro) VALUES ('Aceros', 'producto')",
                "INSERT INTO proveedores (nombre, nif, tipo_suministro) "
                "VALUES ('Otro', 'B12345678', 'producto')",
                "INSERT INTO proveedores (nombre, tipo_suministro) VALUES ('Otro', 'material')",
                "UPDATE proveedores SET fecha_estado = '2026-10-01' WHERE id = 1",
                "UPDATE proveedores SET estado = 'aprobado' WHERE id = 1",
                "UPDATE proveedores SET estado = 'condicionado', fecha_estado = '2026-10-01' "
                "WHERE id = 1",
                "UPDATE proveedores SET motivo_estado = NULL WHERE id = 2",
                "UPDATE proveedores SET decidido_por_id = 99 WHERE id = 2",
                "INSERT INTO proveedor_procesos (proveedor_id, proceso_id) VALUES (1, 1)",
                "INSERT INTO proveedor_procesos (proveedor_id, proceso_id) VALUES (1, 99)",
                "UPDATE evaluaciones_proveedor SET calidad = 0",
                "UPDATE evaluaciones_proveedor SET plazo = 6",
                "UPDATE evaluaciones_proveedor SET fecha_proxima = fecha",
                "UPDATE evaluaciones_proveedor SET evaluador_id = 99",
                "UPDATE no_conformidades SET origen = 'cliente'",
                "UPDATE no_conformidades SET proveedor_id = 99",
                "DELETE FROM proveedores WHERE id = 1",  # evaluated and linked to a process
                "DELETE FROM proveedores WHERE id = 2",  # named by a nonconformity
                "DELETE FROM procesos_operacion",
                "DELETE FROM personas",
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="f5a7c9e1b3d6")
            inspector = inspect(db.engine)
            self.assertFalse({providers, links, evaluations} & set(inspector.get_table_names()))
            self.assertNotIn("proveedor_id", {c["name"] for c in inspector.get_columns(ncs)})
            self.assertEqual([("Lote defectuoso", "proveedor")], self._rows(
                "SELECT descripcion, origen FROM no_conformidades"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_stakeholder_requirements_upgrade_keeps_parties_and_downgrade_drops_the_table(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('f4a6c8e0b2d3', scripts.get_revision('a6c8e0b2d4f5').down_revision)
        table = 'stakeholder_requirements'
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f4a6c8e0b2d3')
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO partes_interesadas (nombre, requisitos_identificados) "
                    "VALUES ('Clientes', 'Plazos')"))
            before = self._named_rows('SELECT * FROM partes_interesadas')
            upgrade(directory=MIGRATIONS_DIR)
            self._assert_rows_kept(before, 'SELECT * FROM partes_interesadas')
            inspector = inspect(db.engine)
            columns = {c['name']: c for c in inspector.get_columns(table)}
            self.assertEqual(
                {'id', 'stakeholder_id', 'requirement', 'addressed', 'how_addressed',
                 'created_at', 'updated_at', 'created_by_id', 'updated_by_id'}, set(columns))
            for name in ('stakeholder_id', 'requirement', 'addressed', 'how_addressed'):
                self.assertFalse(columns[name]['nullable'], name)
                self.assertIsNone(columns[name]['default'], name)
            fk = next(f for f in inspector.get_foreign_keys(table)
                      if f['name'] == 'fk_stakeholder_requirements_stakeholder_id')
            self.assertEqual(('partes_interesadas', 'RESTRICT'),
                             (fk['referred_table'], fk['options'].get('ondelete')))
            self.assertIn('ix_stakeholder_requirements_stakeholder_id',
                          {i['name'] for i in inspector.get_indexes(table)})
            self.assertLessEqual({'ck_stakeholder_requirements_requirement',
                                  'ck_stakeholder_requirements_how_addressed'},
                                 {c['name'] for c in inspector.get_check_constraints(table)})
            self.assertEqual([], self._schema_differences())
            insert = ("INSERT INTO stakeholder_requirements "
                      "(stakeholder_id, requirement, addressed, how_addressed) VALUES ")
            with db.engine.begin() as connection:
                connection.execute(text(insert + "(1, 'Plazos', true, 'Objetivo OTD')"))
            for refused in (
                insert + "(1, 'Plazos', NULL, 'Objetivo OTD')",  # no "undecided"
                insert + "(1, '  ', true, 'Objetivo OTD')",
                insert + "(1, 'Plazos', true, '')",
                insert + "(1, NULL, true, 'Objetivo OTD')",
                insert + "(1, 'Plazos', true, NULL)",
                insert + "(99, 'Plazos', true, 'Objetivo OTD')",  # unknown party
                "DELETE FROM partes_interesadas",  # it has a requirement
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='f4a6c8e0b2d3')
            self.assertNotIn(table, inspect(db.engine).get_table_names())
            self._assert_rows_kept(before, 'SELECT * FROM partes_interesadas')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_role_citations_upgrade_keeps_sessions_and_changes_and_downgrade_drops_the_tables(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('a6c8e0b2d4f5', scripts.get_revision('b8d0f2a4c6e1').down_revision)
        tables = {'awareness_roles': ('session_id', 'awareness_sessions'),
                  'cambio_roles': ('cambio_id', 'cambios_sgc')}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a6c8e0b2d4f5')
            self.assertFalse(set(tables) & set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO roles_responsabilidades (rol) VALUES ('Calidad')",
                    "INSERT INTO awareness_sessions (fecha, presenter_id, state, topic_a) "
                    "VALUES ('2026-10-01', 1, 'borrador', true)",
                    "INSERT INTO cambios_sgc (titulo, descripcion, origen, proposito, "
                    "responsable_id, fecha_propuesta, estado) VALUES ('ERP', 'd', 'otro', 'p', "
                    "1, '2026-10-01', 'propuesto')",
                ):
                    connection.execute(text(statement))
            before = {name: self._rows(f'SELECT * FROM {name}') for name in (
                'awareness_sessions', 'cambios_sgc', 'roles_responsabilidades')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():
                self.assertEqual(rows, self._rows(f'SELECT * FROM {name}'), name)
            inspector = inspect(db.engine)
            for table, (parent_column, parent) in tables.items():
                with self.subTest(table=table):
                    self.assertEqual({parent_column, 'rol_id'},
                                     {c['name'] for c in inspector.get_columns(table)})
                    self.assertEqual(
                        {parent_column, 'rol_id'},
                        set(inspector.get_pk_constraint(table)['constrained_columns']))
                    foreign_keys = {f['constrained_columns'][0]: (f['referred_table'],
                                                                  f['options'].get('ondelete'))
                                    for f in inspector.get_foreign_keys(table)}
                    self.assertEqual({parent_column: (parent, 'RESTRICT'),
                                      'rol_id': ('roles_responsabilidades', 'RESTRICT')},
                                     foreign_keys)
                    self.assertIn(f'ix_{table}_rol_id',
                                  {i['name'] for i in inspector.get_indexes(table)})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO awareness_roles (session_id, rol_id) VALUES (1, 1)"))
                connection.execute(text(
                    "INSERT INTO cambio_roles (cambio_id, rol_id) VALUES (1, 1)"))
            for refused in (
                "INSERT INTO awareness_roles (session_id, rol_id) VALUES (1, 1)",  # once
                "INSERT INTO cambio_roles (cambio_id, rol_id) VALUES (1, 1)",
                "INSERT INTO awareness_roles (session_id, rol_id) VALUES (1, 99)",  # unknown role
                "INSERT INTO cambio_roles (cambio_id, rol_id) VALUES (99, 1)",  # unknown change
                "DELETE FROM roles_responsabilidades",  # cited by both
                "DELETE FROM awareness_sessions",
                "DELETE FROM cambios_sgc",
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='a6c8e0b2d4f5')
            self.assertFalse(set(tables) & set(inspect(db.engine).get_table_names()))
            for name, rows in before.items():
                self.assertEqual(rows, self._rows(f'SELECT * FROM {name}'), name)
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_design_stakeholders_upgrade_keeps_data_and_downgrade_refuses_new_outputs(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('b8d0f2a4c6e1', scripts.get_revision('f4b6d8a0c2e3').down_revision)
        new_output = ("INSERT INTO design_outputs (project_id, kind, text, acceptance_criteria) "
                      "VALUES (1, 'intended_use_information', 'Instructions', 'Legible')")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='b8d0f2a4c6e1')
            self.assertNotIn('design_stakeholders', inspect(db.engine).get_table_names())
            self.assertNotIn('stakeholder_participation', {
                c['name'] for c in inspect(db.engine).get_columns('design_projects')})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO partes_interesadas (nombre) VALUES ('Clientes')",
                    "INSERT INTO design_projects (title, description, owner_id) "
                    "VALUES ('Envase', 'Contenedor', 1)",
                    "INSERT INTO design_outputs (project_id, kind, text, acceptance_criteria) "
                    "VALUES (1, 'specification', 'Drawing', 'Tolerance')",
                ):
                    connection.execute(text(statement))
            with self.assertRaises(IntegrityError), db.engine.begin() as connection:
                connection.execute(text(new_output))  # the old CHECK refuses the new type
            projects = self._rows('SELECT * FROM design_projects')
            outputs = self._rows('SELECT * FROM design_outputs')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([row + (None,) for row in projects],
                             self._rows('SELECT * FROM design_projects'))  # nothing backfilled
            self.assertEqual(outputs, self._rows('SELECT * FROM design_outputs'))
            inspector = inspect(db.engine)
            self.assertEqual({'project_id', 'stakeholder_id'},
                             {c['name'] for c in inspector.get_columns('design_stakeholders')})
            pk = inspector.get_pk_constraint('design_stakeholders')
            self.assertEqual(('pk_design_stakeholders', {'project_id', 'stakeholder_id'}),
                             (pk['name'], set(pk['constrained_columns'])))
            self.assertEqual(
                {'fk_design_stakeholders_project_id': ('design_projects', 'RESTRICT'),
                 'fk_design_stakeholders_stakeholder_id': ('partes_interesadas', 'RESTRICT')},
                {f['name']: (f['referred_table'], f['options'].get('ondelete'))
                 for f in inspector.get_foreign_keys('design_stakeholders')})
            self.assertIn('ix_design_stakeholders_stakeholder_id',
                          {i['name'] for i in inspector.get_indexes('design_stakeholders')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text(new_output))
                connection.execute(text(
                    "INSERT INTO design_stakeholders (project_id, stakeholder_id) VALUES (1, 1)"))
            for refused in (
                "INSERT INTO design_stakeholders (project_id, stakeholder_id) VALUES (1, 1)",
                "INSERT INTO design_stakeholders (project_id, stakeholder_id) VALUES (1, 99)",
                "INSERT INTO design_stakeholders (project_id, stakeholder_id) VALUES (99, 1)",
                "DELETE FROM partes_interesadas",  # cited by a project
                "DELETE FROM design_projects",
                "INSERT INTO design_outputs (project_id, kind, text, acceptance_criteria) "
                "VALUES (1, 'Información', 'x', 'y')",
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            # The downgrade refuses while an output uses the new type, and changes nothing.
            # Flask-Migrate logs the migration's RuntimeError to stderr and exits with 1.
            with contextlib.redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as exited:
                downgrade(directory=MIGRATIONS_DIR, revision='b8d0f2a4c6e1')
            self.assertEqual(1, exited.exception.code)
            self.assertIn('Cannot downgrade', stderr.getvalue())
            self.assertIn('intended_use_information', stderr.getvalue())
            self.assertEqual([], self._schema_differences())
            self.assertEqual([(1, 1)], self._rows('SELECT * FROM design_stakeholders'))
            with db.engine.begin() as connection:
                connection.execute(text(
                    "DELETE FROM design_outputs WHERE kind = 'intended_use_information'"))
            downgrade(directory=MIGRATIONS_DIR, revision='b8d0f2a4c6e1')
            self.assertNotIn('design_stakeholders', inspect(db.engine).get_table_names())
            self.assertNotIn('stakeholder_participation', {
                c['name'] for c in inspect(db.engine).get_columns('design_projects')})
            self.assertEqual(projects, self._rows('SELECT * FROM design_projects'))
            self.assertEqual(outputs, self._rows('SELECT * FROM design_outputs'))
            with self.assertRaises(IntegrityError), db.engine.begin() as connection:
                connection.execute(text(new_output))  # the previous CHECK is back
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_nonconformity_links_upgrade_keeps_data_guards_the_links_and_downgrade_drops_them(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('f4b6d8a0c2e3', scripts.get_revision('c2e4a6b8d0f1').down_revision)
        tables = {'nc_riesgos': ('riesgo_id', 'riesgos'),
                  'nc_oportunidades': ('oportunidad_id', 'oportunidades'),
                  'nc_similares': ('similar_id', 'no_conformidades')}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f4b6d8a0c2e3')
            self.assertFalse(set(tables) & set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada, estado) "
                    "VALUES ('Pieza', '2026-10-01', 'abierta'), ('Otra', '2026-10-02', 'abierta')",
                    "INSERT INTO riesgos (titulo, descripcion, origen, estado, "
                    "fecha_identificacion) VALUES ('R', 'd', 'interno', 'identificado', "
                    "'2026-10-01')",
                    "INSERT INTO oportunidades (titulo, descripcion, origen, estado, "
                    "fecha_identificacion) VALUES ('O', 'd', 'externo', 'identificada', "
                    "'2026-10-01')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'no_conformidades', 'riesgos', 'oportunidades')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            inspector = inspect(db.engine)
            for table, (target_column, target) in tables.items():
                with self.subTest(table=table):
                    self.assertEqual({'nc_id', target_column},
                                     {c['name'] for c in inspector.get_columns(table)})
                    pk = inspector.get_pk_constraint(table)
                    self.assertEqual((f'pk_{table}', {'nc_id', target_column}),
                                     (pk['name'], set(pk['constrained_columns'])))
                    self.assertEqual(
                        {f'fk_{table}_nc_id_no_conformidades': ('no_conformidades', 'RESTRICT'),
                         f'fk_{table}_{target_column}_{target}': (target, 'RESTRICT')},
                        {f['name']: (f['referred_table'], f['options'].get('ondelete'))
                         for f in inspector.get_foreign_keys(table)})
                    self.assertIn(f'ix_{table}_{target_column}',
                                  {i['name'] for i in inspector.get_indexes(table)})
            self.assertIn('ck_nc_similares_distinct', {
                c['name'] for c in inspector.get_check_constraints('nc_similares')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO nc_riesgos (nc_id, riesgo_id) VALUES (1, 1)"))
                connection.execute(text(
                    "INSERT INTO nc_oportunidades (nc_id, oportunidad_id) VALUES (1, 1)"))
                connection.execute(text("INSERT INTO nc_similares (nc_id, similar_id) VALUES (1, 2)"))
            for refused in (
                "INSERT INTO nc_riesgos (nc_id, riesgo_id) VALUES (1, 1)",  # once
                "INSERT INTO nc_oportunidades (nc_id, oportunidad_id) VALUES (1, 1)",
                "INSERT INTO nc_similares (nc_id, similar_id) VALUES (1, 2)",
                "INSERT INTO nc_similares (nc_id, similar_id) VALUES (1, 1)",  # itself
                "INSERT INTO nc_riesgos (nc_id, riesgo_id) VALUES (1, 99)",  # unknown risk
                "INSERT INTO nc_riesgos (nc_id, riesgo_id) VALUES (99, 1)",  # unknown nonconformity
                "INSERT INTO nc_similares (nc_id, similar_id) VALUES (1, 99)",
                "DELETE FROM riesgos",  # cited
                "DELETE FROM oportunidades",
                "DELETE FROM no_conformidades WHERE id = 2",  # cited as similar
                "DELETE FROM no_conformidades WHERE id = 1",  # its citations come first
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='f4b6d8a0c2e3')
            self.assertFalse(set(tables) & set(inspect(db.engine).get_table_names()))
            for name, rows in before.items():  # the records themselves are kept
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_nonconformity_product_upgrade_keeps_data_and_guards_the_quantity_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('c2e4a6b8d0f1', scripts.get_revision('d4f6a8c0e2b5').down_revision)
        columns = {'producto_servicio', 'lote', 'cantidad'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='c2e4a6b8d0f1')
            self.assertFalse(columns & {
                c['name'] for c in inspect(db.engine).get_columns('no_conformidades')})
            with db.engine.begin() as connection:
                connection.execute(text(
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada, estado, "
                    "accion_correctiva) VALUES ('Pieza', '2026-10-01', 'abierta', 'Texto heredado')"))
            before = self._named_rows('SELECT * FROM no_conformidades')
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            found = {c['name']: c for c in inspector.get_columns('no_conformidades')}
            self.assertLessEqual(columns, found.keys())
            self.assertEqual((200, 100, 12, 3), (
                found['producto_servicio']['type'].length, found['lote']['type'].length,
                found['cantidad']['type'].precision, found['cantidad']['type'].scale))
            self.assertTrue(all(found[name]['nullable'] for name in columns))
            self.assertIn('ck_no_conformidades_cantidad', {
                c['name'] for c in inspector.get_check_constraints('no_conformidades')})
            # Nothing is touched or backfilled; the legacy text is kept.
            self._assert_rows_kept(before, 'SELECT * FROM no_conformidades')
            self.assertEqual([(None, None, None)], self._rows(
                'SELECT producto_servicio, lote, cantidad FROM no_conformidades'))
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text(
                    "UPDATE no_conformidades SET producto_servicio = 'Tornillo', lote = 'L-1', "
                    "cantidad = 12.5"))
            for refused in ("UPDATE no_conformidades SET cantidad = 0",
                            "UPDATE no_conformidades SET cantidad = -1"):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            with db.engine.begin() as connection:  # none is allowed
                connection.execute(text("UPDATE no_conformidades SET cantidad = NULL"))
            downgrade(directory=MIGRATIONS_DIR, revision='c2e4a6b8d0f1')
            self.assertFalse(columns & {
                c['name'] for c in inspect(db.engine).get_columns('no_conformidades')})
            self.assertEqual(before, self._named_rows('SELECT * FROM no_conformidades'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_audit_report_and_programme_processes_upgrade_keeps_data_guards_them_and_downgrade_drops_them(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('d4f6a8c0e2b5', scripts.get_revision('e6a8c0d2f4b7').down_revision)
        columns = {'conclusion', 'fecha_informe', 'informado_a_id'}
        tables = {'auditoria_procesos', 'programa_procesos'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='d4f6a8c0e2b5')
            self.assertFalse(columns & {c['name'] for c in inspect(db.engine).get_columns('auditorias')})
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    "INSERT INTO programas_auditoria (anio, objetivos, alcance) "
                    "VALUES (2026, 'Todo', 'SGC')",
                    "INSERT INTO auditorias (area_auditada, fecha, auditor, resultado, estado) "
                    "VALUES ('Compras', '2026-03-01', 'Luis', 'Cerrada', 'COMPLETADA')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'personas', 'procesos_operacion', 'programas_auditoria', 'auditorias')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([(None, None, None)], self._rows(
                'SELECT conclusion, fecha_informe, informado_a_id FROM auditorias'))
            inspector = inspect(db.engine)
            found = {c['name']: c for c in inspector.get_columns('auditorias')}
            self.assertLessEqual(columns, found.keys())
            self.assertEqual(20, found['conclusion']['type'].length)
            self.assertTrue(all(found[name]['nullable'] for name in columns))
            self.assertIn('ck_auditorias_conclusion', {
                c['name'] for c in inspector.get_check_constraints('auditorias')})
            self.assertEqual(
                ('personas', 'RESTRICT'),
                next((f['referred_table'], f['options'].get('ondelete'))
                     for f in inspector.get_foreign_keys('auditorias')
                     if f['name'] == 'fk_auditorias_informado_a_id_personas'))
            self.assertIn('ix_auditorias_informado_a_id',
                          {i['name'] for i in inspector.get_indexes('auditorias')})
            pk = inspector.get_pk_constraint('auditoria_procesos')
            self.assertEqual(('pk_auditoria_procesos', {'auditoria_id', 'proceso_id'}),
                             (pk['name'], set(pk['constrained_columns'])))
            self.assertEqual(
                {'fk_auditoria_procesos_auditoria_id_auditorias': ('auditorias', 'RESTRICT'),
                 'fk_auditoria_procesos_proceso_id_procesos_operacion':
                     ('procesos_operacion', 'RESTRICT')},
                {f['name']: (f['referred_table'], f['options'].get('ondelete'))
                 for f in inspector.get_foreign_keys('auditoria_procesos')})
            self.assertEqual(
                {'fk_programa_procesos_programa_id_programas_auditoria':
                     ('programas_auditoria', 'RESTRICT'),
                 'fk_programa_procesos_proceso_id_procesos_operacion':
                     ('procesos_operacion', 'RESTRICT'),
                 'fk_programa_procesos_created_by_id_users': ('users', 'SET NULL'),
                 'fk_programa_procesos_updated_by_id_users': ('users', 'SET NULL')},
                {f['name']: (f['referred_table'], f['options'].get('ondelete'))
                 for f in inspector.get_foreign_keys('programa_procesos')})
            self.assertLessEqual(
                {'ck_programa_procesos_frecuencia', 'ck_programa_procesos_metodo',
                 'ck_programa_procesos_importancia'},
                {c['name'] for c in inspector.get_check_constraints('programa_procesos')})
            self.assertIn('uq_programa_procesos_pair', {
                u['name'] for u in inspector.get_unique_constraints('programa_procesos')})
            self.assertEqual([], self._schema_differences())
            line = ("INSERT INTO programa_procesos (programa_id, proceso_id, frecuencia, metodo, "
                    "importancia) VALUES (1, 1, 'anual', 'mixta', 'Resultados previos')")
            with db.engine.begin() as connection:
                connection.execute(text(line))
                connection.execute(text(
                    "INSERT INTO auditoria_procesos (auditoria_id, proceso_id) VALUES (1, 1)"))
                connection.execute(text(
                    "UPDATE auditorias SET conclusion = 'no_conforme', "
                    "fecha_informe = '2026-03-02', informado_a_id = 1"))
            for refused in (
                line,  # the pair is unique
                line.replace("'anual'", "'diaria'"),
                line.replace("'mixta'", "'En el lugar'"),
                line.replace("'Resultados previos'", "'   '"),
                line.replace("(1, 1,", "(1, 99,"),  # unknown process
                line.replace("(1, 1,", "(99, 1,"),  # unknown programme
                "INSERT INTO auditoria_procesos (auditoria_id, proceso_id) VALUES (1, 1)",  # once
                "INSERT INTO auditoria_procesos (auditoria_id, proceso_id) VALUES (1, 99)",
                "INSERT INTO auditoria_procesos (auditoria_id, proceso_id) VALUES (99, 1)",
                "UPDATE auditorias SET conclusion = 'Conforme'",
                "UPDATE auditorias SET informado_a_id = 99",
                "DELETE FROM personas",  # reported to
                "DELETE FROM procesos_operacion",  # cited and planned
                "DELETE FROM programas_auditoria",  # has lines
                "DELETE FROM auditorias",  # its citations go first
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='d4f6a8c0e2b5')
            self.assertFalse(columns & {c['name'] for c in inspect(db.engine).get_columns('auditorias')})
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            for name, rows in before.items():  # the records themselves are kept
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_document_origin_retention_and_disposition_upgrade_keeps_data_guards_it_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('e6a8c0d2f4b7', scripts.get_revision('f1a3c5e7b9d2').down_revision)
        columns = {'origen_externo', 'emisor_externo', 'conservacion_meses'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e6a8c0d2f4b7')
            self.assertFalse(columns & {c['name'] for c in inspect(db.engine).get_columns('documents')})
            self.assertNotIn('disposiciones_revision', inspect(db.engine).get_table_names())
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO documents (title, code, category) VALUES ('Manual', 'MC-1', 'OTRO')",
                    "INSERT INTO document_revisions (document_id, numero, estado, content, "
                    "effective_from, obsolete_from) VALUES (1, 1, 'obsoleto', 'v1', "
                    "'2024-01-01', '2024-06-30')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}')
                      for name in ('personas', 'documents', 'document_revisions')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([(False, None, None)], self._rows(
                'SELECT origen_externo, emisor_externo, conservacion_meses FROM documents'))
            inspector = inspect(db.engine)
            found = {c['name']: c for c in inspector.get_columns('documents')}
            self.assertLessEqual(columns, found.keys())
            self.assertEqual(200, found['emisor_externo']['type'].length)
            self.assertEqual((False, True, True), tuple(
                found[name]['nullable'] for name in ('origen_externo', 'emisor_externo',
                                                     'conservacion_meses')))
            self.assertLessEqual(
                {'ck_documents_origen_externo', 'ck_documents_conservacion_meses'},
                {c['name'] for c in inspector.get_check_constraints('documents')})
            self.assertEqual(
                {'fk_disposiciones_revision_revision_id_document_revisions':
                     ('document_revisions', 'RESTRICT'),
                 'fk_disposiciones_revision_persona_id_personas': ('personas', 'RESTRICT'),
                 'fk_disposiciones_revision_created_by_id_users': ('users', 'SET NULL'),
                 'fk_disposiciones_revision_updated_by_id_users': ('users', 'SET NULL')},
                {f['name']: (f['referred_table'], f['options'].get('ondelete'))
                 for f in inspector.get_foreign_keys('disposiciones_revision')})
            self.assertIn('ck_disposiciones_revision_metodo', {
                c['name'] for c in inspector.get_check_constraints('disposiciones_revision')})
            self.assertIn('uq_disposiciones_revision_revision_id', {
                u['name'] for u in inspector.get_unique_constraints('disposiciones_revision')})
            self.assertIn('ix_disposiciones_revision_persona_id',
                          {i['name'] for i in inspector.get_indexes('disposiciones_revision')})
            self.assertEqual([], self._schema_differences())
            line = ("INSERT INTO disposiciones_revision (revision_id, metodo, fecha, persona_id) "
                    "VALUES (1, 'destruida', '2025-01-01', 1)")
            with db.engine.begin() as connection:
                connection.execute(text(line))
                connection.execute(text("UPDATE documents SET origen_externo = true, "
                                        "emisor_externo = 'AENOR', conservacion_meses = 12"))
            for refused in (
                line,  # one disposition per revision
                line.replace("'destruida'", "'quemada'"),
                line.replace("(1, 'destruida', '2025-01-01', 1)", "(99, 'archivada', '2025-01-01', 1)"),
                line.replace("'2025-01-01', 1)", "'2025-01-01', 99)"),  # unknown person
                line.replace("'2025-01-01'", "NULL"),
                "UPDATE documents SET emisor_externo = NULL",  # external without an issuer
                "UPDATE documents SET emisor_externo = '  '",
                "UPDATE documents SET origen_externo = false",  # internal with an issuer
                "UPDATE documents SET conservacion_meses = 0",
                "UPDATE documents SET origen_externo = NULL",
                "DELETE FROM document_revisions",  # disposed of
                "DELETE FROM personas",  # did it
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='e6a8c0d2f4b7')
            self.assertFalse(columns & {c['name'] for c in inspect(db.engine).get_columns('documents')})
            self.assertNotIn('disposiciones_revision', inspect(db.engine).get_table_names())
            for name, rows in before.items():  # the records themselves are kept
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_audit_log_deletion_reason_upgrade_keeps_rows_guards_it_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))
        self.assertEqual('f1a3c5e7b9d2', scripts.get_revision('a7c9e1f3b5d4').down_revision)
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f1a3c5e7b9d2')
            self.assertNotIn('motivo', {c['name'] for c in inspect(db.engine).get_columns('audit_logs')})
            with db.engine.begin() as connection:
                for action in ('create', 'delete'):
                    connection.execute(text(
                        "INSERT INTO audit_logs (entity_type, entity_id, action, actor_label, channel) "
                        f"VALUES ('clientes', 1, '{action}', 'Ana', 'web')"))
            before = self._named_rows('SELECT * FROM audit_logs ORDER BY id')
            upgrade(directory=MIGRATIONS_DIR)
            self._assert_rows_kept(before, 'SELECT * FROM audit_logs ORDER BY id')  # none backfilled
            self.assertEqual([(None,), (None,)], self._rows('SELECT motivo FROM audit_logs ORDER BY id'))
            inspector = inspect(db.engine)
            found = {c['name']: c for c in inspector.get_columns('audit_logs')}
            self.assertTrue(found['motivo']['nullable'])
            self.assertIn('ck_audit_logs_motivo',
                          {c['name'] for c in inspector.get_check_constraints('audit_logs')})
            self.assertEqual([], self._schema_differences())
            insert = ("INSERT INTO audit_logs (entity_type, entity_id, action, actor_label, channel, "
                      "motivo) VALUES ('clientes', 2, '{action}', 'Ana', 'web', {motivo})")
            with db.engine.begin() as connection:
                connection.execute(text(insert.format(action='delete', motivo="'Duplicado'")))
                connection.execute(text(insert.format(action='delete', motivo="'" + 'x' * 500 + "'")))
                connection.execute(text(insert.format(action='create', motivo='NULL')))
            for refused in (
                insert.format(action='create', motivo="'Duplicado'"),  # only a delete has a reason
                insert.format(action='update', motivo="'Duplicado'"),
                insert.format(action='delete', motivo="'   '"),
                insert.format(action='delete', motivo="''"),
                insert.format(action='delete', motivo="'" + 'x' * 501 + "'"),
            ):
                with self.subTest(refused=refused[-40:]), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='f1a3c5e7b9d2')
            self.assertNotIn('motivo', {c['name'] for c in inspect(db.engine).get_columns('audit_logs')})
            self.assertNotIn('ck_audit_logs_motivo', {
                c['name'] for c in inspect(db.engine).get_check_constraints('audit_logs')})
            self.assertEqual(5, len(self._rows('SELECT id FROM audit_logs')))  # the rows are kept
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_organization_context_guards_its_links_and_downgrade(self) -> None:
        """OC-1 (c8f2a4e6b0d3): context issues, the parties' context fields, the risk link."""
        issues, parties, risks, opportunities = ("cuestiones_contexto", "partes_interesadas",
                                                 "riesgos", "oportunidades")
        expected = {
            "fk_cuestiones_contexto_responsable_id_personas": ("personas", "RESTRICT"),
            "fk_partes_interesadas_responsable_id_personas": ("personas", "RESTRICT"),
            "fk_riesgos_cuestion_id_cuestiones_contexto": (issues, "RESTRICT"),
            "fk_oportunidades_cuestion_id_cuestiones_contexto": (issues, "RESTRICT"),
        }
        party_columns = {"tipo", "pertinente", "responsable_id", "fecha_revision",
                         "requisitos_climaticos"}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="d2f4a6c8e1b3")
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO partes_interesadas (nombre, necesidades_expectativas) "
                    "VALUES ('Clientes', 'Plazos')",
                    "INSERT INTO riesgos (titulo, descripcion, origen, estado, "
                    "fecha_identificacion) VALUES ('Fallo', 'Proveedor único', 'externo', "
                    "'identificado', '2026-09-01')",
                    "INSERT INTO oportunidades (titulo, descripcion, origen, estado, "
                    "fecha_identificacion) VALUES ('Mercado', 'Naval', 'externo', "
                    "'identificada', '2026-09-01')",
                ):
                    connection.execute(text(statement))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (issues, parties, risks, opportunities)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertLessEqual(
                {f"ix_{issues}_responsable_id", f"ix_{parties}_responsable_id",
                 f"ix_{risks}_cuestion_id", f"ix_{opportunities}_cuestion_id"},
                {index["name"] for table in (issues, parties, risks, opportunities)
                 for index in inspector.get_indexes(table)})
            self.assertLessEqual(
                {f"ck_{issues}_{name}" for name in ("tipo", "categoria", "categoria_tipo",
                                                     "efecto", "estado", "justificacion",
                                                     "fecha_revision")} | {f"ck_{parties}_tipo"},
                {check["name"] for table in (issues, parties)
                 for check in inspector.get_check_constraints(table)})
            # Rows that predate the columns keep their values: "sin evaluar", no owner,
            # no review, no climate-related requirements and no issue.
            self.assertEqual([("Clientes", "Plazos", None, None, None, None, False)], self._rows(
                "SELECT nombre, necesidades_expectativas, tipo, pertinente, responsable_id, "
                "fecha_revision, requisitos_climaticos FROM partes_interesadas"))
            self.assertEqual([(None,)], self._rows("SELECT cuestion_id FROM riesgos"))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO cuestiones_contexto (tipo, categoria, titulo, descripcion, "
                    "efecto, pertinente, responsable_id, fecha_identificacion, fecha_revision) "
                    "VALUES ('externa', 'legal', 'Envases', 'Reglamento', 'negativo', true, 1, "
                    "'2026-09-01', '2027-03-01')",
                    "INSERT INTO cuestiones_contexto (tipo, categoria, titulo, descripcion, "
                    "efecto, pertinente, justificacion_pertinencia, fecha_identificacion) "
                    "VALUES ('interna', 'cultura', 'Cultura', 'Consolidada', 'positivo', false, "
                    "'Sin efecto', '2026-09-01')",
                    "UPDATE partes_interesadas SET tipo = 'externa', pertinente = true, "
                    "responsable_id = 1, fecha_revision = '2027-01-01', "
                    "requisitos_climaticos = true",
                    "UPDATE riesgos SET cuestion_id = 1",
                    "UPDATE oportunidades SET cuestion_id = 2",
                ):
                    connection.execute(text(statement))
            self.assertEqual([("vigente", False)], self._rows(
                "SELECT estado, cambio_climatico FROM cuestiones_contexto WHERE id = 1"))
            for statement in (
                "UPDATE cuestiones_contexto SET categoria = 'cultura' WHERE id = 1",
                "UPDATE cuestiones_contexto SET tipo = 'externa' WHERE id = 2",
                "UPDATE cuestiones_contexto SET categoria = 'Legal' WHERE id = 1",
                "UPDATE cuestiones_contexto SET efecto = 'malo'",
                "UPDATE cuestiones_contexto SET estado = 'cerrada'",
                "UPDATE cuestiones_contexto SET justificacion_pertinencia = NULL WHERE id = 2",
                "UPDATE cuestiones_contexto SET pertinente = NULL",
                "UPDATE cuestiones_contexto SET cambio_climatico = NULL",
                "UPDATE cuestiones_contexto SET fecha_revision = '2026-08-31' WHERE id = 1",
                "UPDATE cuestiones_contexto SET responsable_id = 99",
                "UPDATE partes_interesadas SET tipo = 'Externa'",
                "UPDATE partes_interesadas SET requisitos_climaticos = NULL",
                "UPDATE partes_interesadas SET responsable_id = 99",
                "UPDATE riesgos SET cuestion_id = 99",
                "UPDATE oportunidades SET cuestion_id = 99",
                "DELETE FROM cuestiones_contexto WHERE id = 1",  # cited by the risk
                "DELETE FROM cuestiones_contexto WHERE id = 2",  # cited by the opportunity
                "DELETE FROM personas",  # owns the issue and the party
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="d2f4a6c8e1b3")
            inspector = inspect(db.engine)
            self.assertNotIn(issues, inspector.get_table_names())
            self.assertFalse(party_columns & {c["name"] for c in inspector.get_columns(parties)})
            for table in (risks, opportunities):
                with self.subTest(downgraded=table):
                    self.assertNotIn("cuestion_id",
                                     {c["name"] for c in inspector.get_columns(table)})
            self.assertEqual([("Clientes", "Plazos")], self._rows(
                "SELECT nombre, necesidades_expectativas FROM partes_interesadas"))
            self.assertEqual([("Fallo",)], self._rows("SELECT titulo FROM riesgos"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_qms_scope_keeps_one_draft_one_current_version_and_downgrades(self) -> None:
        """OC-2 (e4a6c8b0d2f5): versioned scope and the applicability of each requirement."""
        scopes, entries = "alcances_sgc", "aplicabilidad_alcance"
        expected = {
            "fk_alcances_sgc_aprobado_por_id_personas": ("personas", "RESTRICT"),
            "fk_aplicabilidad_alcance_alcance_id_alcances_sgc": (scopes, "CASCADE"),
        }
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="c8f2a4e6b0d3")
            with db.engine.begin() as connection:
                connection.execute(text("INSERT INTO personas (nombre) VALUES ('Ana')"))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (scopes, entries)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            indexes = {index["name"]: index for index in inspector.get_indexes(scopes)}
            self.assertLessEqual({f"ix_{scopes}_aprobado_por_id", f"uq_{scopes}_borrador",
                                  f"uq_{scopes}_vigente"}, set(indexes))
            for name in (f"uq_{scopes}_borrador", f"uq_{scopes}_vigente"):
                with self.subTest(partial=name):
                    self.assertTrue(indexes[name]["unique"])
                    self.assertIn("WHERE", self._rows(
                        f"SELECT indexdef FROM pg_indexes WHERE indexname = '{name}'")[0][0])
            self.assertEqual(["alcance_id", "apartado"],
                             inspector.get_pk_constraint(entries)["constrained_columns"])
            self.assertLessEqual(
                {f"ck_{scopes}_{name}" for name in ("estado", "version", "aprobacion",
                                                     "obsolescencia")}
                | {f"ck_{entries}_justificacion"},
                {check["name"] for table in (scopes, entries)
                 for check in inspector.get_check_constraints(table)})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO alcances_sgc (version, estado, declaracion, aprobado_por_id, "
                    "fecha_aprobacion, fecha_obsolescencia) VALUES (1, 'obsoleto', 'Uno', 1, "
                    "'2025-01-01', '2026-01-01')",
                    "INSERT INTO alcances_sgc (version, estado, declaracion, aprobado_por_id, "
                    "fecha_aprobacion) VALUES (2, 'vigente', 'Dos', 1, '2026-01-01')",
                    "INSERT INTO alcances_sgc (version, declaracion) VALUES (3, 'Tres')",
                    "INSERT INTO aplicabilidad_alcance (alcance_id, apartado, aplica) "
                    "VALUES (3, '4.1', true)",
                    "INSERT INTO aplicabilidad_alcance (alcance_id, apartado, aplica, "
                    "justificacion) VALUES (3, '8.3', false, 'No diseñamos')",
                ):
                    connection.execute(text(statement))
            self.assertEqual([("borrador",)], self._rows(
                "SELECT estado FROM alcances_sgc WHERE version = 3"))
            for statement in (
                "INSERT INTO alcances_sgc (version, declaracion) VALUES (4, 'Otro')",
                "INSERT INTO alcances_sgc (version, estado, declaracion, aprobado_por_id, "
                "fecha_aprobacion) VALUES (4, 'vigente', 'Otro', 1, '2026-10-01')",
                "UPDATE alcances_sgc SET version = 2 WHERE version = 3",
                "UPDATE alcances_sgc SET version = 0 WHERE version = 3",
                "UPDATE alcances_sgc SET estado = 'aprobado' WHERE version = 3",
                "UPDATE alcances_sgc SET aprobado_por_id = NULL WHERE version = 2",
                "UPDATE alcances_sgc SET fecha_aprobacion = '2026-10-01' WHERE version = 3",
                "UPDATE alcances_sgc SET fecha_obsolescencia = NULL WHERE version = 1",
                "UPDATE alcances_sgc SET fecha_obsolescencia = '2026-10-01' WHERE version = 2",
                "UPDATE alcances_sgc SET aprobado_por_id = 99 WHERE version = 2",
                "UPDATE aplicabilidad_alcance SET justificacion = ' ' WHERE apartado = '8.3'",
                "INSERT INTO aplicabilidad_alcance (alcance_id, apartado, aplica) "
                "VALUES (3, '4.1', true)",
                "INSERT INTO aplicabilidad_alcance (alcance_id, apartado, aplica) "
                "VALUES (99, '4.2', true)",
                "DELETE FROM personas",  # approved two versions
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            with db.engine.begin() as connection:
                connection.execute(text("DELETE FROM alcances_sgc WHERE version = 3"))
            self.assertEqual([(0,)], self._rows("SELECT count(*) FROM aplicabilidad_alcance"))
            downgrade(directory=MIGRATIONS_DIR, revision="c8f2a4e6b0d3")
            self.assertFalse({scopes, entries} & set(inspect(db.engine).get_table_names()))
            self.assertEqual([("Ana",)], self._rows("SELECT nombre FROM personas"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_qms_changes_guard_their_links_and_downgrade(self) -> None:
        """CP-1 (29637060aaf0): changes to the QMS, their tasks and what they affect."""
        changes, tasks = "cambios_sgc", "tareas_cambio"
        processes, documents = "cambio_procesos", "cambio_documentos"
        links = {"accion_revision_id": "acciones_revision",
                 "no_conformidad_id": "no_conformidades",
                 "auditoria_id": "auditorias", "riesgo_id": "riesgos",
                 "oportunidad_id": "oportunidades", "cuestion_id": "cuestiones_contexto"}
        people = ("responsable_id", "aprobado_por_id", "revisor_eficacia_id")
        expected = {
            **{f"fk_{changes}_{column}_{table}": (table, "RESTRICT")
               for column, table in links.items()},
            **{f"fk_{changes}_{column}_personas": ("personas", "RESTRICT") for column in people},
            f"fk_{changes}_created_by_id_users": ("users", "SET NULL"),
            f"fk_{tasks}_cambio_id_{changes}": (changes, "RESTRICT"),
            f"fk_{tasks}_responsable_id_personas": ("personas", "RESTRICT"),
            f"fk_{processes}_cambio_id_{changes}": (changes, "RESTRICT"),
            f"fk_{processes}_proceso_id_procesos_operacion": ("procesos_operacion", "RESTRICT"),
            f"fk_{documents}_cambio_id_{changes}": (changes, "RESTRICT"),
            f"fk_{documents}_documento_id_documents": ("documents", "RESTRICT"),
        }
        checks = ("origen", "estado", "eficacia", "accion_revision", "no_conformidad",
                  "auditoria", "riesgo", "oportunidad", "cuestion", "aprobacion", "implantacion",
                  "revision_eficacia", "comentario_eficacia", "revisor_eficacia", "cancelacion")
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision="e4a6c8b0d2f5")
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana'), ('Eva')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Ventas')",
                    "INSERT INTO documents (title, code, category) "
                    "VALUES ('Pedidos', 'PR-07', 'OTRO')",
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada) "
                    "VALUES ('Pedido perdido', '2026-09-01')",
                ):
                    connection.execute(text(statement))
            upgrade(directory=MIGRATIONS_DIR)
            inspector = inspect(db.engine)
            foreign_keys = {fk["name"]: (fk["referred_table"], fk["options"].get("ondelete"))
                            for table in (changes, tasks, processes, documents)
                            for fk in inspector.get_foreign_keys(table)}
            self.assertLessEqual(expected.items(), foreign_keys.items())
            self.assertLessEqual({f"ix_{changes}_{column}" for column in (*links, *people)},
                                 {index["name"] for index in inspector.get_indexes(changes)})
            self.assertEqual({f"ix_{tasks}_cambio_id", f"ix_{tasks}_responsable_id"},
                             {index["name"] for index in inspector.get_indexes(tasks)})
            for table, second in ((processes, "proceso_id"), (documents, "documento_id")):
                with self.subTest(link_table=table):
                    self.assertEqual(["cambio_id", second],
                                     inspector.get_pk_constraint(table)["constrained_columns"])
                    # ``cambio_documentos`` gained the index of its revision key later (D14).
                    later = ["ix_cambio_documentos_revision_id"] if table == documents else []
                    self.assertEqual(sorted([f"ix_{table}_{second}", *later]),
                                     sorted(index["name"]
                                            for index in inspector.get_indexes(table)))
            self.assertLessEqual(
                {f"ck_{changes}_{name}" for name in checks}
                | {f"ck_{tasks}_estado", f"ck_{tasks}_completada"},
                {check["name"] for table in (changes, tasks)
                 for check in inspector.get_check_constraints(table)})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO cambios_sgc (titulo, descripcion, origen, no_conformidad_id, "
                    "proposito, responsable_id, fecha_propuesta) VALUES ('ERP', 'Pedidos', "
                    "'no_conformidad', 1, 'Trazabilidad', 1, '2026-10-01')",
                    "INSERT INTO tareas_cambio (cambio_id, descripcion, responsable_id, "
                    "fecha_limite) VALUES (1, 'Migrar', 2, '2026-12-15')",
                    "INSERT INTO cambio_procesos (cambio_id, proceso_id) VALUES (1, 1)",
                    "INSERT INTO cambio_documentos (cambio_id, documento_id) VALUES (1, 1)",
                ):
                    connection.execute(text(statement))
            self.assertEqual([("propuesto", "pendiente")], self._rows(
                "SELECT c.estado, t.estado FROM cambios_sgc c JOIN tareas_cambio t "
                "ON t.cambio_id = c.id"))
            for statement in (
                "UPDATE cambios_sgc SET origen = 'auditoria'",  # keeps the nonconformity
                "UPDATE cambios_sgc SET origen = 'otro'",
                "UPDATE cambios_sgc SET origen = 'riesgo', no_conformidad_id = NULL, "
                "riesgo_id = 99",
                "UPDATE cambios_sgc SET estado = 'aprobado'",  # without its approval
                "UPDATE cambios_sgc SET aprobado_por_id = 2, fecha_aprobacion = '2026-10-10'",
                "UPDATE cambios_sgc SET estado = 'implantado', aprobado_por_id = 2, "
                "fecha_aprobacion = '2026-10-10'",  # without its date
                "UPDATE cambios_sgc SET estado = 'eficacia_revisada', aprobado_por_id = 2, "
                "fecha_aprobacion = '2026-10-10', fecha_implantacion = '2026-11-20', "
                "eficacia = 'no_eficaz', fecha_eficacia = '2027-01-15', "
                "revisor_eficacia_id = 2",  # ineffective without a comment
                "UPDATE cambios_sgc SET estado = 'eficacia_revisada', aprobado_por_id = 2, "
                "fecha_aprobacion = '2026-10-10', fecha_implantacion = '2026-11-20', "
                "eficacia = 'eficaz', fecha_eficacia = '2027-01-15', "
                "revisor_eficacia_id = 1",  # the owner reviews it
                "UPDATE cambios_sgc SET estado = 'cancelado'",  # without its reason
                "UPDATE cambios_sgc SET estado = 'Propuesto'",
                "UPDATE tareas_cambio SET estado = 'completada'",  # without its date
                "UPDATE tareas_cambio SET fecha_completada = '2026-11-15'",
                "INSERT INTO cambio_procesos (cambio_id, proceso_id) VALUES (1, 1)",
                "INSERT INTO cambio_documentos (cambio_id, documento_id) VALUES (1, 99)",
                "DELETE FROM no_conformidades",  # the change names it
                "DELETE FROM procesos_operacion",  # the change affects it
                "DELETE FROM documents",
                "DELETE FROM cambios_sgc",  # it has a task and links
                "DELETE FROM personas",  # they own the change and the task
            ):
                with self.subTest(refused=statement):
                    with self.assertRaises(IntegrityError):
                        with db.engine.begin() as connection:
                            connection.execute(text(statement))
            downgrade(directory=MIGRATIONS_DIR, revision="e4a6c8b0d2f5")
            self.assertFalse({changes, tasks, processes, documents}
                             & set(inspect(db.engine).get_table_names()))
            self.assertEqual([(2, 1, 1)], self._rows(
                "SELECT (SELECT count(*) FROM personas), (SELECT count(*) FROM no_conformidades), "
                "(SELECT count(*) FROM documents)"))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_context_scope_and_process_links_upgrade_keeps_data_guards_them_and_downgrade_drops_them(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('a7c9e1f3b5d4', scripts.get_revision('d9f1b3a5c7e8').down_revision)
        tables = {'historial_pertinencia', 'alcance_procesos', 'alcance_documentos',
                  'alcance_lineas', 'proceso_documentos', 'proceso_secuencia'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a7c9e1f3b5d4')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            self.assertNotIn('superada_en', {
                c['name'] for c in inspect(db.engine).get_columns('cuestiones_contexto')})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Ventas')",
                    "INSERT INTO documents (title, code, category) "
                    "VALUES ('Plan', 'PC-01', 'OTRO')",
                    "INSERT INTO cuestiones_contexto (tipo, categoria, titulo, descripcion, "
                    "efecto, pertinente, fecha_identificacion, estado) VALUES ('externa', "
                    "'legal', 'Antigua', 'x', 'negativo', true, '2026-01-01', 'superada')",
                    "INSERT INTO alcances_sgc (version, estado, declaracion, productos_servicios, "
                    "centros) VALUES (1, 'borrador', 'Envases', 'Latas', 'Burgos')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'personas', 'procesos_operacion', 'documents', 'cuestiones_contexto',
                'alcances_sgc')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([(None,)], self._rows('SELECT superada_en FROM cuestiones_contexto'))
            self.assertEqual([('Latas', 'Burgos')], self._rows(
                'SELECT productos_servicios, centros FROM alcances_sgc'))
            inspector = inspect(db.engine)
            self.assertLessEqual(tables, set(inspector.get_table_names()))
            found = {c['name']: c for c in inspector.get_columns('cuestiones_contexto')}
            self.assertTrue(found['superada_en']['nullable'])
            self.assertIn('ck_cuestiones_contexto_superada_en', {
                c['name'] for c in inspector.get_check_constraints('cuestiones_contexto')})
            expected = {
                'historial_pertinencia': {
                    'fk_historial_pertinencia_cuestion_id_cuestiones_contexto':
                        ('cuestiones_contexto', 'RESTRICT'),
                    'fk_historial_pertinencia_persona_id_personas': ('personas', 'RESTRICT'),
                    'fk_historial_pertinencia_created_by_id_users': ('users', 'SET NULL'),
                    'fk_historial_pertinencia_updated_by_id_users': ('users', 'SET NULL')},
                'alcance_procesos': {
                    'fk_alcance_procesos_alcance_id_alcances_sgc': ('alcances_sgc', 'RESTRICT'),
                    'fk_alcance_procesos_proceso_id_procesos_operacion':
                        ('procesos_operacion', 'RESTRICT')},
                'alcance_documentos': {
                    'fk_alcance_documentos_alcance_id_alcances_sgc': ('alcances_sgc', 'RESTRICT'),
                    'fk_alcance_documentos_documento_id_documents': ('documents', 'RESTRICT')},
                'alcance_lineas': {
                    'fk_alcance_lineas_alcance_id_alcances_sgc': ('alcances_sgc', 'CASCADE')},
                'proceso_documentos': {
                    'fk_proceso_documentos_proceso_id_procesos_operacion':
                        ('procesos_operacion', 'RESTRICT'),
                    'fk_proceso_documentos_documento_id_documents': ('documents', 'RESTRICT')},
                'proceso_secuencia': {
                    'fk_proceso_secuencia_proceso_id_procesos_operacion':
                        ('procesos_operacion', 'RESTRICT'),
                    'fk_proceso_secuencia_siguiente_id_procesos_operacion':
                        ('procesos_operacion', 'RESTRICT')},
            }
            for table, keys in expected.items():
                with self.subTest(table=table):
                    self.assertEqual(keys, {
                        f['name']: (f['referred_table'], f['options'].get('ondelete'))
                        for f in inspector.get_foreign_keys(table)})
            self.assertLessEqual(
                {'ck_alcance_lineas_tipo', 'ck_alcance_lineas_posicion', 'ck_alcance_lineas_nombre'},
                {c['name'] for c in inspector.get_check_constraints('alcance_lineas')})
            self.assertIn('ck_proceso_secuencia_distintos', {
                c['name'] for c in inspector.get_check_constraints('proceso_secuencia')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO historial_pertinencia (cuestion_id, fecha, persona_id, autor, "
                    "pertinente_anterior, pertinente_nueva) VALUES (1, '2026-02-01', 1, 'ana', "
                    "true, false)",
                    "INSERT INTO alcance_procesos (alcance_id, proceso_id) VALUES (1, 1)",
                    "INSERT INTO alcance_documentos (alcance_id, documento_id) VALUES (1, 1)",
                    "INSERT INTO alcance_lineas (alcance_id, tipo, posicion, nombre) "
                    "VALUES (1, 'producto', 1, 'Latas')",
                    "INSERT INTO proceso_documentos (proceso_id, documento_id) VALUES (1, 1)",
                    "INSERT INTO proceso_secuencia (proceso_id, siguiente_id) VALUES (1, 2)",
                    "UPDATE cuestiones_contexto SET superada_en = '2026-03-01'",
                ):
                    connection.execute(text(statement))
            for refused in (
                "UPDATE cuestiones_contexto SET estado = 'vigente'",  # keeps its superseded day
                "INSERT INTO historial_pertinencia (cuestion_id, fecha, autor, "
                "pertinente_anterior, pertinente_nueva) VALUES (99, '2026-02-01', 'x', true, false)",
                "INSERT INTO historial_pertinencia (cuestion_id, fecha, persona_id, autor, "
                "pertinente_anterior, pertinente_nueva) VALUES (1, '2026-02-01', 99, 'x', "
                "true, false)",
                "INSERT INTO alcance_procesos (alcance_id, proceso_id) VALUES (1, 1)",  # once
                "INSERT INTO alcance_procesos (alcance_id, proceso_id) VALUES (1, 99)",
                "INSERT INTO alcance_documentos (alcance_id, documento_id) VALUES (1, 99)",
                "INSERT INTO alcance_lineas (alcance_id, tipo, posicion, nombre) "
                "VALUES (1, 'producto', 1, 'Otra')",  # the position is taken
                "INSERT INTO alcance_lineas (alcance_id, tipo, posicion, nombre) "
                "VALUES (1, 'otro', 2, 'Otra')",
                "INSERT INTO alcance_lineas (alcance_id, tipo, posicion, nombre) "
                "VALUES (1, 'centro', 0, 'Otra')",
                "INSERT INTO alcance_lineas (alcance_id, tipo, posicion, nombre) "
                "VALUES (1, 'centro', 1, '   ')",
                "INSERT INTO proceso_documentos (proceso_id, documento_id) VALUES (1, 99)",
                "INSERT INTO proceso_secuencia (proceso_id, siguiente_id) VALUES (1, 1)",  # itself
                "INSERT INTO proceso_secuencia (proceso_id, siguiente_id) VALUES (1, 2)",  # once
                "INSERT INTO proceso_secuencia (proceso_id, siguiente_id) VALUES (1, 99)",
                "DELETE FROM cuestiones_contexto",  # has history
                "DELETE FROM personas",  # in the history
                "DELETE FROM procesos_operacion",  # covered, cites a document, in a sequence
                "DELETE FROM documents",  # cited by a scope version and a process
                "DELETE FROM alcances_sgc",  # cites processes and documents
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            with db.engine.begin() as connection:  # the lines go with their version
                connection.execute(text("DELETE FROM alcance_procesos"))
                connection.execute(text("DELETE FROM alcance_documentos"))
                connection.execute(text("DELETE FROM alcances_sgc"))
            self.assertEqual([(0,)], self._rows('SELECT count(*) FROM alcance_lineas'))
            downgrade(directory=MIGRATIONS_DIR, revision='a7c9e1f3b5d4')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            self.assertNotIn('superada_en', {
                c['name'] for c in inspect(db.engine).get_columns('cuestiones_contexto')})
            self.assertEqual([(1,)], self._rows('SELECT count(*) FROM cuestiones_contexto'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_roles_objectives_and_changes_upgrade_keeps_data_guards_it_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('d9f1b3a5c7e8', scripts.get_revision('e2a4c6b8d0f3').down_revision)
        tables = {'rol_procesos', 'rol_elementos', 'objetivo_riesgos', 'objetivo_oportunidades',
                  'acciones_objetivo', 'historial_fecha_prevista'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='d9f1b3a5c7e8')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO procesos_operacion (proceso) VALUES ('Compras')",
                    "INSERT INTO roles_responsabilidades (rol, responsabilidades, autoridades) "
                    "VALUES ('Calidad', 'Mantener el SGC', 'Detener envios')",
                    "INSERT INTO documents (title, code, category) "
                    "VALUES ('Politica', 'POL-1', 'POLITICA_CALIDAD')",
                    "INSERT INTO document_revisions (document_id, numero, estado, content) "
                    "VALUES (1, 1, 'vigente', 'c')",
                    "INSERT INTO riesgos (titulo, descripcion, origen, fecha_identificacion, "
                    "responsable_id) VALUES ('R', 'd', 'interno', '2026-01-01', 1)",
                    "INSERT INTO oportunidades (titulo, descripcion, origen, "
                    "fecha_identificacion, responsable_id) VALUES ('O', 'd', 'interno', "
                    "'2026-01-01', 1)",
                    "INSERT INTO objetivos_calidad (titulo, indicador, meta, sentido, "
                    "responsable_id, anio, fecha_inicio, fecha_limite, frecuencia, estado) "
                    "VALUES ('Entregas', '%', 95, 'mayor_igual', 1, 2026, '2026-01-01', "
                    "'2026-12-31', 'mensual', 'activo')",
                    "INSERT INTO cambios_sgc (titulo, descripcion, origen, proposito, "
                    "responsable_id, fecha_propuesta, fecha_prevista, estado) VALUES ('ERP', "
                    "'d', 'otro', 'p', 1, '2026-01-01', '2026-12-31', 'propuesto')",
                    "INSERT INTO cambio_documentos (cambio_id, documento_id) VALUES (1, 1)",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'roles_responsabilidades', 'objetivos_calidad', 'cambios_sgc',
                'cambio_documentos')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([('Mantener el SGC', 'Detener envios')], self._rows(
                'SELECT responsabilidades, autoridades FROM roles_responsabilidades'))
            self.assertEqual([(None,)], self._rows(
                'SELECT politica_revision_id FROM objetivos_calidad'))
            self.assertEqual([(None,)], self._rows('SELECT revision_id FROM cambio_documentos'))
            inspector = inspect(db.engine)
            self.assertLessEqual(tables, set(inspector.get_table_names()))
            expected = {
                'rol_procesos': {
                    'fk_rol_procesos_rol_id_roles_responsabilidades':
                        ('roles_responsabilidades', 'RESTRICT'),
                    'fk_rol_procesos_proceso_id_procesos_operacion':
                        ('procesos_operacion', 'RESTRICT')},
                'rol_elementos': {
                    'fk_rol_elementos_rol_id_roles_responsabilidades':
                        ('roles_responsabilidades', 'CASCADE')},
                'objetivo_riesgos': {
                    'fk_objetivo_riesgos_objetivo_id_objetivos_calidad':
                        ('objetivos_calidad', 'RESTRICT'),
                    'fk_objetivo_riesgos_riesgo_id_riesgos': ('riesgos', 'RESTRICT')},
                'objetivo_oportunidades': {
                    'fk_objetivo_oportunidades_objetivo_id_objetivos_calidad':
                        ('objetivos_calidad', 'RESTRICT'),
                    'fk_objetivo_oportunidades_oportunidad_id_oportunidades':
                        ('oportunidades', 'RESTRICT')},
                'acciones_objetivo': {
                    'fk_acciones_objetivo_objetivo_id_objetivos_calidad':
                        ('objetivos_calidad', 'RESTRICT'),
                    'fk_acciones_objetivo_responsable_id_personas': ('personas', 'RESTRICT'),
                    'fk_acciones_objetivo_created_by_id_users': ('users', 'SET NULL'),
                    'fk_acciones_objetivo_updated_by_id_users': ('users', 'SET NULL')},
                'historial_fecha_prevista': {
                    'fk_historial_fecha_prevista_cambio_id_cambios_sgc':
                        ('cambios_sgc', 'RESTRICT'),
                    'fk_historial_fecha_prevista_persona_id_personas': ('personas', 'RESTRICT'),
                    'fk_historial_fecha_prevista_created_by_id_users': ('users', 'SET NULL'),
                    'fk_historial_fecha_prevista_updated_by_id_users': ('users', 'SET NULL')},
            }
            for table, keys in expected.items():
                with self.subTest(table=table):
                    self.assertEqual(keys, {
                        f['name']: (f['referred_table'], f['options'].get('ondelete'))
                        for f in inspector.get_foreign_keys(table)})
            for table, name in (
                    ('objetivos_calidad', 'fk_objetivos_calidad_politica_revision_id_document_revisions'),
                    ('cambio_documentos', 'fk_cambio_documentos_revision_id_document_revisions')):
                with self.subTest(table=table):
                    self.assertIn(name, {f['name'] for f in inspector.get_foreign_keys(table)})
            self.assertLessEqual(
                {'ck_rol_elementos_tipo', 'ck_rol_elementos_posicion', 'ck_rol_elementos_texto'},
                {c['name'] for c in inspector.get_check_constraints('rol_elementos')})
            self.assertLessEqual(
                {'ck_acciones_objetivo_completada', 'ck_acciones_objetivo_estado'},
                {c['name'] for c in inspector.get_check_constraints('acciones_objetivo')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO rol_procesos (rol_id, proceso_id) VALUES (1, 1)",
                    "INSERT INTO rol_elementos (rol_id, tipo, posicion, texto) "
                    "VALUES (1, 'responsabilidad', 1, 'Auditar')",
                    "UPDATE objetivos_calidad SET politica_revision_id = 1",
                    "INSERT INTO objetivo_riesgos (objetivo_id, riesgo_id) VALUES (1, 1)",
                    "INSERT INTO objetivo_oportunidades (objetivo_id, oportunidad_id) VALUES (1, 1)",
                    "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                    "fecha_limite, estado, fecha_completada, resultado) VALUES (1, 'Contratar', "
                    "1, '2026-11-30', 'completada', '2026-10-01', 'Hecho')",
                    "UPDATE cambio_documentos SET revision_id = 1",
                    "INSERT INTO historial_fecha_prevista (cambio_id, fecha, persona_id, autor, "
                    "fecha_anterior, fecha_nueva, motivo) VALUES (1, '2026-02-01', 1, 'ana', "
                    "'2026-12-31', '2027-01-31', 'Retraso')",
                ):
                    connection.execute(text(statement))
            for refused in (
                "INSERT INTO rol_procesos (rol_id, proceso_id) VALUES (1, 1)",  # once
                "INSERT INTO rol_procesos (rol_id, proceso_id) VALUES (1, 99)",
                "INSERT INTO rol_elementos (rol_id, tipo, posicion, texto) "
                "VALUES (1, 'responsabilidad', 1, 'Otra')",  # the position is taken
                "INSERT INTO rol_elementos (rol_id, tipo, posicion, texto) "
                "VALUES (1, 'otro', 2, 'Otra')",
                "INSERT INTO rol_elementos (rol_id, tipo, posicion, texto) "
                "VALUES (1, 'autoridad', 0, 'Otra')",
                "INSERT INTO rol_elementos (rol_id, tipo, posicion, texto) "
                "VALUES (1, 'autoridad', 1, '   ')",
                "UPDATE objetivos_calidad SET politica_revision_id = 99",
                "INSERT INTO objetivo_riesgos (objetivo_id, riesgo_id) VALUES (1, 1)",  # once
                "INSERT INTO objetivo_riesgos (objetivo_id, riesgo_id) VALUES (1, 99)",
                "INSERT INTO objetivo_oportunidades (objetivo_id, oportunidad_id) VALUES (1, 99)",
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite) VALUES (99, 'x', 1, '2026-11-30')",
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite, estado) VALUES (1, 'x', 99, '2026-11-30', 'pendiente')",
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite, estado) VALUES (1, 'x', 1, '2026-11-30', 'cerrada')",
                # completed without a date, or without a result; a date without completion
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite, estado, resultado) VALUES (1, 'x', 1, '2026-11-30', 'completada', "
                "'Hecho')",
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite, estado, fecha_completada) VALUES (1, 'x', 1, '2026-11-30', "
                "'completada', '2026-10-01')",
                "INSERT INTO acciones_objetivo (objetivo_id, descripcion, responsable_id, "
                "fecha_limite, estado, fecha_completada) VALUES (1, 'x', 1, '2026-11-30', "
                "'pendiente', '2026-10-01')",
                "UPDATE cambio_documentos SET revision_id = 99",
                "INSERT INTO historial_fecha_prevista (cambio_id, fecha, autor) "
                "VALUES (99, '2026-02-01', 'x')",
                "INSERT INTO historial_fecha_prevista (cambio_id, fecha, persona_id, autor) "
                "VALUES (1, '2026-02-01', 99, 'x')",
                "DELETE FROM roles_responsabilidades",  # cites a process
                "DELETE FROM procesos_operacion",  # cited by a role
                "DELETE FROM riesgos",  # addressed by an objective
                "DELETE FROM oportunidades",
                "DELETE FROM objetivos_calidad",  # has links and actions
                "DELETE FROM document_revisions",  # cited by an objective and a change
                "DELETE FROM cambios_sgc",  # has a date history
                "DELETE FROM personas",
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            with db.engine.begin() as connection:  # the items go with their role
                connection.execute(text("DELETE FROM rol_procesos"))
                connection.execute(text("DELETE FROM roles_responsabilidades"))
            self.assertEqual([(0,)], self._rows('SELECT count(*) FROM rol_elementos'))
            downgrade(directory=MIGRATIONS_DIR, revision='d9f1b3a5c7e8')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            inspector = inspect(db.engine)
            self.assertNotIn('politica_revision_id', {
                c['name'] for c in inspector.get_columns('objetivos_calidad')})
            self.assertNotIn('revision_id', {
                c['name'] for c in inspector.get_columns('cambio_documentos')})
            self.assertEqual([(1,)], self._rows('SELECT count(*) FROM objetivos_calidad'))
            self.assertEqual([(1,)], self._rows('SELECT count(*) FROM cambio_documentos'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_resources_competence_and_training_upgrade_keeps_data_guards_it_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('e2a4c6b8d0f3', scripts.get_revision('f6b8d0a2c4e7').down_revision)
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='e2a4c6b8d0f3')
            self.assertNotIn('competencias_certificados', set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO recursos_capacitacion (recurso_necesario, capacitacion_personal) "
                    "VALUES ('Proyector', true)",
                    "INSERT INTO capacitaciones (tema, fecha, personal, evaluacion_final) "
                    "VALUES ('Seguridad', '2026-10-01', 'Ana', 'Apto')",
                    "INSERT INTO competencias_acreditadas (persona_id, evidencia, fecha_obtencion, "
                    "evaluacion_eficacia) VALUES (1, 'Diploma', '2026-01-10', 'pendiente')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'recursos_capacitacion', 'capacitaciones', 'competencias_acreditadas')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or converted
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([(None, None, 'activo')], self._rows(
                'SELECT tipo, responsable_id, estado FROM recursos_capacitacion'))
            self.assertEqual([('Apto', 'pendiente', None, None, None)], self._rows(
                'SELECT evaluacion_final, evaluacion_resultado, fecha_evaluacion, evaluador_id, '
                'evaluacion_comentario FROM capacitaciones'))
            inspector = inspect(db.engine)
            self.assertIn('competencias_certificados', inspector.get_table_names())
            self.assertEqual({
                'fk_competencias_certificados_competencia_id':
                    ('competencias_acreditadas', 'RESTRICT'),
                'fk_competencias_certificados_created_by_id_users': ('users', 'SET NULL'),
                'fk_competencias_certificados_updated_by_id_users': ('users', 'SET NULL')}, {
                f['name']: (f['referred_table'], f['options'].get('ondelete'))
                for f in inspector.get_foreign_keys('competencias_certificados')})
            for table, name in (
                    ('recursos_capacitacion', 'fk_recursos_capacitacion_responsable_id_personas'),
                    ('capacitaciones', 'fk_capacitaciones_evaluador_id_personas')):
                with self.subTest(table=table):
                    (found,) = [f for f in inspector.get_foreign_keys(table) if f['name'] == name]
                    self.assertEqual(('personas', 'RESTRICT'), (
                        found['referred_table'], found['options'].get('ondelete')))
            self.assertLessEqual(
                {'ck_competencias_certificados_size', 'ck_competencias_certificados_mime'},
                {c['name'] for c in inspector.get_check_constraints('competencias_certificados')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                for statement in (
                    "UPDATE recursos_capacitacion SET tipo = 'curso', responsable_id = 1, "
                    "estado = 'retirado'",
                    "UPDATE capacitaciones SET evaluacion_resultado = 'eficaz', "
                    "fecha_evaluacion = '2026-10-20', evaluador_id = 1, evaluacion_comentario = 'ok'",
                    "INSERT INTO competencias_certificados (competencia_id, attachment_path, "
                    "attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                    f"VALUES (1, '{'a' * 32}', 'cert.pdf', 10, '{'0' * 64}', 'application/pdf')",
                ):
                    connection.execute(text(statement))
            for refused in (
                "UPDATE recursos_capacitacion SET tipo = 'libro'",
                "UPDATE recursos_capacitacion SET estado = 'perdido'",
                "UPDATE recursos_capacitacion SET estado = NULL",
                "UPDATE recursos_capacitacion SET responsable_id = 99",
                "UPDATE capacitaciones SET evaluacion_resultado = 'mal'",
                "UPDATE capacitaciones SET evaluacion_resultado = NULL",
                "UPDATE capacitaciones SET evaluador_id = 99",
                "INSERT INTO competencias_certificados (competencia_id, attachment_path, "
                "attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                f"VALUES (99, '{'b' * 32}', 'c.pdf', 10, '{'0' * 64}', 'application/pdf')",
                "INSERT INTO competencias_certificados (competencia_id, attachment_path, "
                "attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                f"VALUES (1, '{'a' * 32}', 'c.pdf', 10, '{'0' * 64}', 'application/pdf')",  # once
                "INSERT INTO competencias_certificados (competencia_id, attachment_path, "
                "attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                f"VALUES (1, '{'c' * 32}', 'c.pdf', 0, '{'0' * 64}', 'application/pdf')",
                "INSERT INTO competencias_certificados (competencia_id, attachment_path, "
                "attachment_name, attachment_size, attachment_sha256, attachment_mime) "
                f"VALUES (1, '{'d' * 32}', 'c.gif', 10, '{'0' * 64}', 'image/gif')",
                "DELETE FROM competencias_acreditadas",  # has a certificate
                "DELETE FROM personas",  # owns a resource, evaluates a training
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='e2a4c6b8d0f3')
            inspector = inspect(db.engine)
            self.assertNotIn('competencias_certificados', inspector.get_table_names())
            for table, dropped in (
                    ('recursos_capacitacion', {'tipo', 'responsable_id', 'estado'}),
                    ('capacitaciones', {'evaluacion_resultado', 'fecha_evaluacion',
                                        'evaluador_id', 'evaluacion_comentario'})):
                with self.subTest(table=table):
                    self.assertFalse(dropped & {c['name'] for c in inspector.get_columns(table)})
            self.assertEqual([('Proyector',)], self._rows(
                'SELECT recurso_necesario FROM recursos_capacitacion'))
            self.assertEqual([('Apto',)], self._rows('SELECT evaluacion_final FROM capacitaciones'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


    def test_supplier_verifications_and_state_history_upgrade_keeps_data_guards_it_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('f6b8d0a2c4e7', scripts.get_revision('a1c3e5b7d9f2').down_revision)
        tables = {'verificaciones_proveedor', 'historial_estado_proveedor'}
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='f6b8d0a2c4e7')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO personas (nombre) VALUES ('Ana')",
                    "INSERT INTO proveedores (nombre, tipo_suministro, estado, fecha_estado, "
                    "motivo_estado) VALUES ('Aceros', 'producto', 'bloqueado', '2026-03-01', "
                    "'Retrasos')",
                    "INSERT INTO procesos_operacion (proceso, control_proveedor) "
                    "VALUES ('Compras', true)",
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada) "
                    "VALUES ('Chapa fuera de tolerancia', '2026-04-01')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}') for name in (
                'proveedores', 'procesos_operacion', 'no_conformidades')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched, converted or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            inspector = inspect(db.engine)
            self.assertLessEqual(tables, set(inspector.get_table_names()))
            self.assertEqual([(0,)], self._rows('SELECT count(*) FROM historial_estado_proveedor'))
            self.assertEqual({
                'fk_verificaciones_proveedor_proveedor_id_proveedores': ('proveedores', 'RESTRICT'),
                'fk_verificaciones_proveedor_verificador_id_personas': ('personas', 'RESTRICT'),
                'fk_verificaciones_proveedor_no_conformidad_id_no_conformidades':
                    ('no_conformidades', 'RESTRICT'),
                'fk_verificaciones_proveedor_created_by_id_users': ('users', 'SET NULL'),
                'fk_verificaciones_proveedor_updated_by_id_users': ('users', 'SET NULL')}, {
                f['name']: (f['referred_table'], f['options'].get('ondelete'))
                for f in inspector.get_foreign_keys('verificaciones_proveedor')})
            self.assertEqual({
                'fk_historial_estado_proveedor_proveedor_id_proveedores':
                    ('proveedores', 'RESTRICT'),
                'fk_historial_estado_proveedor_persona_id_personas': ('personas', 'RESTRICT'),
                'fk_historial_estado_proveedor_created_by_id_users': ('users', 'SET NULL'),
                'fk_historial_estado_proveedor_updated_by_id_users': ('users', 'SET NULL')}, {
                f['name']: (f['referred_table'], f['options'].get('ondelete'))
                for f in inspector.get_foreign_keys('historial_estado_proveedor')})
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, "
                    "metodo, resultado, verificador_id, no_conformidad_id) VALUES (1, "
                    "'2026-04-02', 'Lote 7', 'inspeccion', 'no_conforme', 1, 1)",
                    "INSERT INTO historial_estado_proveedor (proveedor_id, fecha, persona_id, "
                    "autor, estado_anterior, estado_nuevo, motivo) VALUES (1, '2026-03-01', 1, "
                    "'ana', 'pendiente', 'bloqueado', 'Retrasos')",
                ):
                    connection.execute(text(statement))
            for refused in (
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado, verificador_id) VALUES (99, '2026-04-02', 'x', 'otro', 'conforme', 1)",
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado, verificador_id) VALUES (1, '2026-04-02', 'x', 'otro', 'conforme', 99)",
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado, verificador_id, no_conformidad_id) VALUES (1, '2026-04-02', 'x', "
                "'otro', 'conforme', 1, 99)",
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado, verificador_id) VALUES (1, '2026-04-02', 'x', 'magia', 'conforme', 1)",
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado, verificador_id) VALUES (1, '2026-04-02', 'x', 'otro', 'quizas', 1)",
                "INSERT INTO verificaciones_proveedor (proveedor_id, fecha, descripcion, metodo, "
                "resultado) VALUES (1, '2026-04-02', 'x', 'otro', 'conforme')",
                "INSERT INTO historial_estado_proveedor (proveedor_id, fecha, autor, "
                "estado_anterior, estado_nuevo) VALUES (99, '2026-03-01', 'x', 'pendiente', "
                "'aprobado')",
                "INSERT INTO historial_estado_proveedor (proveedor_id, fecha, autor, "
                "estado_anterior, estado_nuevo) VALUES (1, '2026-03-01', 'x', 'pendiente', "
                "'perdido')",
                "INSERT INTO historial_estado_proveedor (proveedor_id, fecha, persona_id, autor, "
                "estado_anterior, estado_nuevo) VALUES (1, '2026-03-01', 99, 'x', 'pendiente', "
                "'aprobado')",
                "DELETE FROM proveedores",  # verified and decided
                "DELETE FROM no_conformidades",  # cited by a verification
                "DELETE FROM personas",
            ):
                with self.subTest(refused=refused), self.assertRaises(IntegrityError):
                    with db.engine.begin() as connection:
                        connection.execute(text(refused))
            downgrade(directory=MIGRATIONS_DIR, revision='f6b8d0a2c4e7')
            self.assertFalse(tables & set(inspect(db.engine).get_table_names()))
            self.assertEqual([('Aceros', 'bloqueado')], self._rows(
                'SELECT nombre, estado FROM proveedores'))
            self.assertEqual([(True,)], self._rows(
                'SELECT control_proveedor FROM procesos_operacion'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())

    def test_last_login_and_nonconformity_closer_upgrade_keeps_data_guards_the_link_and_downgrade_drops_it(self):
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(MIGRATIONS_DIR)
        self.assertEqual(1, len(scripts.get_heads()))  # later revisions move the head on
        self.assertEqual('a1c3e5b7d9f2', scripts.get_revision('b3d5f7a9c1e6').down_revision)
        with self.app.app_context():
            upgrade(directory=MIGRATIONS_DIR, revision='a1c3e5b7d9f2')
            self.assertNotIn('last_login', {c['name'] for c in inspect(db.engine).get_columns('users')})
            self.assertFalse({'closed_by_id', 'closed_at'} & {
                c['name'] for c in inspect(db.engine).get_columns('no_conformidades')})
            with db.engine.begin() as connection:
                for statement in (
                    "INSERT INTO users (username, password, role, active) "
                    "VALUES ('ana', 'x', 'ADMINISTRADOR', true)",
                    "INSERT INTO no_conformidades (descripcion, fecha_detectada, estado, "
                    "fecha_cierre) VALUES ('Pieza', '2026-10-01', 'cerrada', '2026-10-20')",
                ):
                    connection.execute(text(statement))
            before = {name: self._named_rows(f'SELECT * FROM {name}')
                      for name in ('users', 'no_conformidades')}
            upgrade(directory=MIGRATIONS_DIR)
            for name, rows in before.items():  # nothing is touched or backfilled
                with self.subTest(table=name):
                    self._assert_rows_kept(rows, f'SELECT * FROM {name}')
            self.assertEqual([(None,)], self._rows('SELECT last_login FROM users'))
            self.assertEqual([(None, None)], self._rows(
                'SELECT closed_by_id, closed_at FROM no_conformidades'))
            inspector = inspect(db.engine)
            columns = {c['name']: c for c in inspector.get_columns('no_conformidades')}
            self.assertTrue(columns['closed_by_id']['nullable'] and columns['closed_at']['nullable'])
            self.assertTrue(columns['closed_at']['type'].timezone)
            users = {c['name']: c for c in inspector.get_columns('users')}
            self.assertTrue(users['last_login']['nullable'])
            self.assertTrue(users['last_login']['type'].timezone)
            (found,) = [f for f in inspector.get_foreign_keys('no_conformidades')
                        if f['name'] == 'fk_no_conformidades_closed_by_id_users']
            self.assertEqual(('users', 'SET NULL'), (
                found['referred_table'], found['options'].get('ondelete')))
            self.assertEqual([], self._schema_differences())
            with db.engine.begin() as connection:
                connection.execute(text(
                    "UPDATE no_conformidades SET closed_by_id = 1, closed_at = now()"))
                connection.execute(text("UPDATE users SET last_login = now()"))
            with self.assertRaises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text("UPDATE no_conformidades SET closed_by_id = 99"))
            with db.engine.begin() as connection:  # removing the closer keeps the nonconformity
                connection.execute(text("DELETE FROM users"))
            self.assertEqual([(None,)], self._rows('SELECT closed_by_id FROM no_conformidades'))
            downgrade(directory=MIGRATIONS_DIR, revision='a1c3e5b7d9f2')
            inspector = inspect(db.engine)
            self.assertFalse({'closed_by_id', 'closed_at'} & {
                c['name'] for c in inspector.get_columns('no_conformidades')})
            self.assertNotIn('last_login', {c['name'] for c in inspector.get_columns('users')})
            self.assertEqual([('Pieza',)], self._rows('SELECT descripcion FROM no_conformidades'))
            upgrade(directory=MIGRATIONS_DIR)
            self.assertEqual([], self._schema_differences())


if __name__ == "__main__":
    unittest.main()
