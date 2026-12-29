"""The ``seed-demo`` command: fictional data for an empty installation."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import test_auth_bootstrap as bootstrap
from celery.app.task import Task
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash

from app import models as m
from app.extensions import db, mail

USERS = {
    "admin.demo": m.RoleEnum.ADMINISTRADOR,
    "auditor.demo": m.RoleEnum.AUDITOR,
    "operativo.demo": m.RoleEnum.OPERATIVO,
}
PASSWORD = "Demo-Pass-1234"
# Every model the command fills; the guard tests compare their row counts.
SEEDED_MODELS = (
    m.User, m.OrganizationSettings, m.Person, m.RolResponsabilidad,
    m.ProcesoOperacion, m.Document, m.DocumentRevision, m.NoConformidad,
    m.AccionCorrectiva, m.Riesgo, m.Oportunidad, m.AccionRiesgo,
    m.ObjetivoCalidad, m.MedicionObjetivo, m.AccionObjetivo,
    m.SatisfaccionCliente, m.Cliente, m.RevisionDireccion, m.AccionRevision,
    m.CompetenceRequirement, m.CompetenceRecord, m.AuditLog,
    m.CuestionContexto, m.ParteInteresada, m.AlcanceSGC, m.LeadershipEvidence,
    m.CambioSGC, m.RecursoCapacitacion, m.ElementoInfraestructura,
    m.CondicionAmbiente, m.EquipoMedicion, m.KnowledgeItem,
    m.Capacitacion, m.AwarenessSession, m.ConfirmacionLectura,
    m.CommunicationPlan, m.ControlOperacional, m.CustomerOrder,
    m.DesignProject, m.Proveedor, m.ProductionOrder, m.ProductRelease,
    m.MetaSatisfaccion, m.Reclamacion, m.Auditoria, m.ProgramaAuditoria,
    m.Mejora,
)


class SeedBase(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = tempfile.mkdtemp(prefix="iso9001-demo-test-")
        self.addCleanup(shutil.rmtree, self.storage, ignore_errors=True)
        self.app = bootstrap.build_app(DOCUMENT_STORAGE_DIR=self.storage)
        self.runner = self.app.test_cli_runner()
        with self.app.app_context():
            db.create_all()
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("ISO9001_DEMO_PASSWORD", None)

    def tearDown(self) -> None:
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def seed(self, password: str | None = None):
        if password is not None:
            os.environ["ISO9001_DEMO_PASSWORD"] = password
        return self.runner.invoke(args=["seed-demo"])

    def counts(self) -> dict[str, int]:
        with self.app.app_context():
            return {model.__name__: db.session.query(model).count()
                    for model in SEEDED_MODELS}

    def passwords_match(self, password: str) -> None:
        with self.app.app_context():
            users = db.session.query(m.User).all()
            self.assertEqual(3, len(users))
            for user in users:
                self.assertTrue(check_password_hash(user.password, password),
                                user.username)

    def stored_files(self) -> list[str]:
        return [name for _, _, files in os.walk(self.storage) for name in files]


class SeedContentTestCase(SeedBase):
    def test_empty_database_is_filled_with_the_demo_company(self) -> None:
        result = self.seed()
        self.assertEqual(0, result.exit_code, result.output)
        for username in USERS:
            self.assertIn(username, result.output)
        self.assertIn("/login", result.output)
        counts = self.counts()
        for name, minimum in (("Person", 8), ("ProcesoOperacion", 6),
                              ("NoConformidad", 8), ("Riesgo", 10),
                              ("Oportunidad", 3), ("ObjetivoCalidad", 3),
                              ("Document", 5), ("SatisfaccionCliente", 6)):
            self.assertGreaterEqual(counts[name], minimum, name)
        self.assertEqual([], [name for name, total in counts.items() if not total])
        with self.app.app_context():
            self.assertEqual(
                USERS, {u.username: u.role for u in db.session.query(m.User).all()})
            settings = db.session.query(m.OrganizationSettings).one()
            self.assertEqual("Talleres Ejemplo, S.L.", settings.razon_social)
            self.assertEqual("Talleres Ejemplo", settings.nombre_comercial)
            self.assertIsNone(settings.nif)
            self.assertIsNone(settings.telefono)
            self.assertIsNotNone(settings.logo_archivo)
            self.assert_nonconformities()
            self.assert_documents()
            self.assert_held_review()
            self.assert_measurements()

    def assert_nonconformities(self) -> None:
        found = db.session.query(m.NoConformidad).all()
        self.assertEqual(set(m.EstadoNoConformidad), {nc.estado for nc in found})
        oldest = min(nc.fecha_detectada for nc in found)
        self.assertLessEqual(oldest, date.today() - timedelta(days=150))
        complete = [
            nc for nc in found
            if nc.contencion and nc.causa_raiz
            and len(actions := db.session.query(m.AccionCorrectiva)
                    .filter_by(no_conformidad_id=nc.id).all()) == 2
            and sum(a.resultado_verificacion is m.ResultadoVerificacion.eficaz
                    for a in actions) == 1
        ]
        self.assertEqual(1, len(complete))

    def assert_documents(self) -> None:
        revisions: dict[int, list] = {}
        for revision in db.session.query(m.DocumentRevision).order_by(
                m.DocumentRevision.numero):
            revisions.setdefault(revision.document_id, []).append(revision.estado)
        three = [states for states in revisions.values() if len(states) == 3]
        self.assertEqual(
            [[m.EstadoRevision.obsoleto, m.EstadoRevision.obsoleto,
              m.EstadoRevision.vigente]], three)
        self.assertIn([m.EstadoRevision.en_revision], revisions.values())
        overdue = db.session.query(m.Document).filter(
            m.Document.next_review_date < date.today()).count()
        self.assertGreaterEqual(overdue, 1)

    def assert_held_review(self) -> None:
        review = db.session.query(m.RevisionDireccion).one()
        self.assertIs(m.EstadoRevisionDireccion.celebrada, review.estado)
        self.assertTrue(review.conclusiones)
        self.assertTrue(review.datos_entrada)
        actions = db.session.query(m.AccionRevision).all()
        self.assertTrue(any(a.fecha_limite < date.today()
                            and a.estado is m.EstadoAccionRevision.pendiente
                            for a in actions))

    def assert_measurements(self) -> None:
        below = []
        for objective in db.session.query(m.ObjetivoCalidad):
            values = db.session.query(m.MedicionObjetivo).filter_by(
                objetivo_id=objective.id).order_by(m.MedicionObjetivo.fecha).all()
            self.assertEqual(6, len(values), objective.titulo)
            last = values[-1].valor
            if objective.sentido is m.SentidoObjetivo.mayor_igual:
                below.append(last < objective.meta)
        self.assertIn(True, below)


class GuardTestCase(SeedBase):
    def assert_refused(self, result, before: dict[str, int]) -> None:
        self.assertNotEqual(0, result.exit_code)
        self.assertIsInstance(result.exception, SystemExit)
        self.assertIn("account already exists", result.output)
        self.assertEqual(before, self.counts())

    def test_a_database_with_a_user_is_left_untouched(self) -> None:
        with self.app.app_context():
            db.session.add(m.User(username="ana", password="x",
                                  role=m.RoleEnum.OPERATIVO))
            db.session.commit()
        before = self.counts()
        self.assert_refused(self.seed(), before)
        self.assertEqual([], self.stored_files())

    def test_a_second_run_refuses(self) -> None:
        self.assertEqual(0, self.seed().exit_code)
        before, files = self.counts(), self.stored_files()
        self.assert_refused(self.seed(), before)
        self.assertEqual(files, self.stored_files())

    def test_a_failure_half_way_saves_nothing_and_can_be_retried(self) -> None:
        with patch("app.services.management_reviews.hold",
                   side_effect=RuntimeError("boom")):
            result = self.seed()
        self.assertNotEqual(0, result.exit_code)
        self.assertIsInstance(result.exception, SystemExit)
        self.assertIn("nothing was saved", result.output)
        self.assertEqual(set(self.counts().values()), {0})
        self.assertEqual([], self.stored_files())
        self.assertEqual(0, self.seed().exit_code)


class DatabaseFailureTestCase(SeedBase):
    """A database failure is named by what the driver reports, never by its text.

    The text of a database error carries the statement and its values, among
    them the hash of the demo password.
    """

    def test_a_refused_statement_names_the_constraint_and_no_value(self) -> None:
        class Diagnostics:
            constraint_name, table_name, column_name = "uq_users_username", "users", None

        class UniqueViolation(Exception):
            """Stands for the error of the PostgreSQL driver."""

            pgcode, diag = "23505", Diagnostics()

        refused = IntegrityError(
            "INSERT INTO users (username, password) VALUES (%(username)s, %(password)s)",
            {"username": "lucia", "password": "hash-of-the-demo-password"},
            UniqueViolation('duplicate key value violates unique constraint "uq_users_username"\n'
                            "DETAIL:  Key (username)=(lucia) already exists."),
        )
        with patch("app.commands.demo.load", side_effect=refused):
            result = self.seed()
        self.assertNotEqual(0, result.exit_code)
        self.assertIn("nothing was saved: IntegrityError (UniqueViolation, SQLSTATE 23505, "
                      "constraint uq_users_username, table users)", result.output)
        for value in ("lucia", "hash-of-the-demo-password", "INSERT INTO", "DETAIL"):
            self.assertNotIn(value, result.output)
        self.assertNotIn("Check that the database", result.output)

    def test_a_database_without_its_tables_says_what_kind_of_error_stopped_the_check(self) -> None:
        with self.app.app_context():
            db.drop_all()
        result = self.seed()
        self.assertNotEqual(0, result.exit_code)
        self.assertIn("Existing accounts could not be checked: OperationalError (OperationalError).",
                      result.output)
        # Without a code from the server, the message says what to look at.
        self.assertIn("Check that the database is running, that its address and credentials are "
                      "right and that the migrations were applied.", result.output)
        for value in ("SELECT", "no such table"):
            self.assertNotIn(value, result.output)


class PasswordTestCase(SeedBase):
    def test_the_environment_password_is_used_and_never_printed(self) -> None:
        result = self.seed(PASSWORD)
        self.assertEqual(0, result.exit_code, result.output)
        self.assertNotIn(PASSWORD, result.output)
        self.passwords_match(PASSWORD)

    def test_a_short_environment_password_is_refused_before_writing(self) -> None:
        for short in ("", "1234567"):
            with self.subTest(short=short):
                result = self.seed(short)
                self.assertNotEqual(0, result.exit_code)
                self.assertIn("at least 8 characters", result.output)
                self.assertEqual(set(self.counts().values()), {0})
                self.assertEqual([], self.stored_files())

    def test_a_generated_password_is_printed_once_and_works(self) -> None:
        result = self.seed()
        self.assertEqual(0, result.exit_code, result.output)
        (password,) = re.findall(r"^Password: (\S+)$", result.output, re.MULTILINE)
        self.assertEqual(1, result.output.count(password))
        self.passwords_match(password)


class NoMailTestCase(SeedBase):
    def test_no_mail_no_task_and_no_mail_server(self) -> None:
        with patch.object(mail, "send") as send, \
                patch.object(Task, "apply_async") as enqueue:
            result = self.seed()
        self.assertEqual(0, result.exit_code, result.output)
        send.assert_not_called()
        enqueue.assert_not_called()
        with self.app.app_context():
            settings = db.session.query(m.OrganizationSettings).one()
            for column in ("smtp_servidor", "smtp_puerto", "smtp_usuario",
                           "smtp_password_cifrada", "remitente_email"):
                self.assertIsNone(getattr(settings, column), column)


class ScreensTestCase(SeedBase):
    def test_the_administrator_opens_the_eight_screens(self) -> None:
        self.assertEqual(0, self.seed(PASSWORD).exit_code)
        with self.app.app_context():
            nc_id = db.session.query(m.AccionCorrectiva.no_conformidad_id).filter(
                m.AccionCorrectiva.resultado_verificacion.is_not(None),
                m.AccionCorrectiva.no_conformidad_id.in_(
                    db.session.query(m.NoConformidad.id).filter(
                        m.NoConformidad.estado
                        == m.EstadoNoConformidad.en_verificacion))).first()[0]
            document_id = db.session.query(m.DocumentRevision.document_id).filter(
                m.DocumentRevision.numero == 3).one()[0]
            review_id = db.session.query(m.RevisionDireccion.id).one()[0]
        client = self.app.test_client()
        response = client.post(
            "/login", data={"username": "admin.demo", "password": PASSWORD})
        self.assertEqual(302, response.status_code)
        for path in ("/dashboard/", f"/no_conformidades/{nc_id}",
                     f"/documents/{document_id}", "/riesgos/",
                     "/competencias/matriz", "/registro-auditoria/",
                     "/configuracion/", f"/revisiones-direccion/{review_id}/pdf"):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(200, response.status_code)
        self.assertEqual("application/pdf", response.mimetype)



class TimelineTestCase(SeedBase):
    def test_a_lot_is_ordered_and_produced_before_its_nonconformity(self) -> None:
        self.assertEqual(0, self.seed(PASSWORD).exit_code)
        with self.app.app_context():
            cited = db.session.query(m.NoConformidad).filter(
                m.NoConformidad.lote.isnot(None)).all()
            self.assertTrue(cited)
            for nonconformity in cited:
                work = db.session.query(m.ProductionOrder).filter_by(
                    lot=nonconformity.lote).one()
                order = db.session.get(m.CustomerOrder, work.customer_order_id)
                self.assertLessEqual(order.received_date, work.planned_start)
                self.assertLessEqual(work.planned_end, nonconformity.fecha_detectada)


class IndependentProbesTestCase(SeedBase):
    """Probes of the independent verification, kept as regression tests."""

    def snapshot(self) -> dict[str, list[str]]:
        with self.app.app_context():
            return {table.name: sorted(map(repr, db.session.execute(table.select())))
                    for table in db.metadata.sorted_tables}

    def test_an_account_of_any_role_even_deactivated_blocks_the_seed(self) -> None:
        for role in m.RoleEnum:
            for active in (True, False):
                with self.subTest(role=role.name, active=active):
                    with self.app.app_context():
                        db.drop_all()
                        db.create_all()
                        db.session.add(m.User(
                            username="ana", password="x", role=role, active=active))
                        db.session.commit()
                    before = self.snapshot()
                    self.assertNotEqual(0, self.seed().exit_code)
                    self.assertEqual(before, self.snapshot())
                    self.assertEqual([], self.stored_files())

    def test_every_account_signs_in_through_the_login_route(self) -> None:
        password = "p@ss $(id) `x` &?#%;| !*"
        self.assertEqual(0, self.seed(password).exit_code)
        for username in USERS:
            client = self.app.test_client()
            posted = client.post(
                "/login", data={"username": username, "password": password})
            self.assertEqual(302, posted.status_code, username)
            self.assertEqual(200, client.get("/dashboard/").status_code, username)

    def test_a_failing_commit_leaves_no_row_and_no_file(self) -> None:
        with patch("sqlalchemy.orm.scoping.scoped_session.commit",
                   side_effect=RuntimeError("secretvalue")):
            result = self.seed()
        self.assertNotEqual(0, result.exit_code)
        self.assertNotIn("secretvalue", result.output)
        self.assertEqual(
            {}, {name: rows for name, rows in self.snapshot().items() if rows})
        self.assertEqual([], self.stored_files())

    def test_the_audit_log_names_only_the_three_demo_users(self) -> None:
        self.assertEqual(0, self.seed().exit_code)
        with self.app.app_context():
            found = {(row.actor_label, row.channel)
                     for row in db.session.query(m.AuditLog)}
        self.assertEqual({(name, "web") for name in USERS}, found)


class CalendarTestCase(SeedBase):
    def test_the_seed_runs_on_any_day_of_the_year(self) -> None:
        """Dates are relative to the run day, so year and month ends must not break it."""
        for day in (date(2026, 1, 1), date(2026, 1, 31), date(2026, 3, 1),
                    date(2024, 2, 29), date(2025, 12, 31)):
            with self.subTest(day=day.isoformat()):
                with self.app.app_context():
                    db.drop_all()
                    db.create_all()
                with patch("app.demo.seed.local_today", return_value=day):
                    result = self.seed(PASSWORD)
                self.assertEqual(0, result.exit_code, result.output)

    def test_an_audit_finding_is_recorded_after_its_audit(self) -> None:
        self.assertEqual(0, self.seed(PASSWORD).exit_code)
        with self.app.app_context():
            audits = [audit.fecha for audit in db.session.query(m.Auditoria)
                      if audit.estado.name == "COMPLETADA"]
            found = [nonconformity.fecha_detectada
                     for nonconformity in db.session.query(m.NoConformidad)
                     if nonconformity.origen.name == "auditoria"]
            self.assertTrue(found)
            for detected in found:
                self.assertTrue(
                    any(held <= detected for held in audits), detected)


if __name__ == "__main__":
    unittest.main()
