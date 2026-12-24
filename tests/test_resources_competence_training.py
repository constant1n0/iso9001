"""Resources, competence certificates and the final evaluation of a training (T8a).

D15 (7.1): a training resource has a type, an owner and a status.
D16 (7.2): a competence record can attach certificate files (PDF or image, with size limit and
SHA-256, stored with the document attachments), and a training records its final evaluation
structurally (result, date, evaluator and comment); its old free text stays, read-only.

Service tests run with the audit flush guard; the screens, the command and the MCP tools are
checked through their public interfaces. Files live in a temporary directory.
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

from mcp_support import McpDbCase, mcp_actor
from test_nonconformity_service import ServiceBase, actor
from test_people_routes import PeopleRoutesBase

from app.extensions import db
from app.models import (
    AuditLog, Capacitacion, CompetenceCertificate, CompetenceRecord, RecursoCapacitacion,
    ResultadoEvaluacionCapacitacion, RoleEnum,
)
from app.services import competence, document_files, people, training, training_resources
from app.services.actor import Actor
from app.services.errors import Conflict, PermissionDenied, ValidationError

ADMIN, AUDITOR, OPERATIVO = RoleEnum.ADMINISTRADOR, RoleEnum.AUDITOR, RoleEnum.OPERATIVO
TODAY = date(2026, 12, 24)
SYSTEM = Actor(1, "seed", ADMIN, "system", reason="Motivo de prueba")
PDF = b"%PDF-1.7\ncertificate\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
GIF = b"GIF89a" + b"\x00" * 32
RESOURCES = "/recursos-formacion"
COMPETENCE = "/competencias"
TRAININGS = "/capacitaciones"


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


# -- D15: type, owner and status of a training resource ---------------------------------


class ResourceServiceTestCase(ServiceBase):
    def person(self, nombre: str = "Ana", **values) -> int:
        created = people.create(db.session, SYSTEM, {"nombre": nombre, **values})
        db.session.commit()
        return created.id

    def test_a_resource_has_a_type_an_owner_and_a_status(self) -> None:
        ana = self.person()
        created = training_resources.create(db.session, actor(ADMIN), {
            "recurso_necesario": "Sala", "tipo": "instalacion", "responsable_id": ana,
            "estado": "retirado"})
        db.session.commit()
        self.assertEqual(("instalacion", ana, "retirado"),
                         (created.tipo.name, created.responsable_id, created.estado.name))
        for key, value in (("tipo", "libro"), ("estado", "perdido"), ("responsable_id", 999)):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                training_resources.create(db.session, actor(ADMIN), {
                    "recurso_necesario": "Otra", key: value})
        db.session.rollback()
        self.assertEqual(1, RecursoCapacitacion.query.count())
        inactive = self.person("Eva", activo=False)
        with self.assertRaises(ValidationError):
            training_resources.update(db.session, actor(ADMIN), created.id_recurso,
                                      {"responsable_id": inactive})

    def test_old_rows_and_old_payloads_are_active_without_type_or_owner(self) -> None:
        created = training_resources.create(db.session, actor(ADMIN),
                                            {"recurso_necesario": "Proyector"})
        db.session.commit()
        self.assertEqual((None, None, "activo"),
                         (created.tipo, created.responsable_id, created.estado.name))
        updated = training_resources.update(db.session, actor(ADMIN), created.id_recurso,
                                            {"descripcion_documentacion": "Manual"})
        self.assertEqual("Manual", updated.descripcion_documentacion)

    def test_the_list_filters_by_type_and_status_and_the_owner_cannot_be_deleted(self) -> None:
        ana = self.person()
        for name, tipo, estado in (("A", "curso", "activo"), ("B", "curso", "retirado"),
                                   ("C", "otro", "activo")):
            training_resources.create(db.session, actor(ADMIN), {
                "recurso_necesario": name, "tipo": tipo, "estado": estado,
                "responsable_id": ana})
        db.session.commit()

        def names(**filters):
            return [r.recurso_necesario for r in training_resources.list_(
                db.session, actor(), **filters)]

        self.assertEqual(["A", "B", "C"], names())
        self.assertEqual(["A", "B"], names(tipo="curso"))
        self.assertEqual(["A", "C"], names(estado="activo"))
        self.assertEqual(["B"], names(tipo="curso", estado="retirado"))
        rows, total = training_resources.list_page(db.session, actor(), tipo="curso")
        self.assertEqual((2, 2), (len(rows), total))
        with self.assertRaises(Conflict):
            people.delete(db.session, actor(ADMIN), ana)


class ResourceScreensTestCase(PeopleRoutesBase):
    def test_the_form_saves_type_owner_and_status_and_the_page_shows_them(self) -> None:
        ana = self.add_person()
        self.login(ADMIN)
        html = self.client.get(f"{RESOURCES}/nuevo").get_data(as_text=True)
        for text in ("Instalación", "Plataforma", "Retirado", "Ana Pérez"):
            self.assertIn(text, html)
        response = self.client.post(f"{RESOURCES}/nuevo", data={
            "recurso_necesario": "Aula", "tipo": "instalacion", "responsable_id": str(ana),
            "estado": "retirado"})
        self.assertEqual(302, response.status_code)
        with self.app.app_context():
            found = RecursoCapacitacion.query.one()
            self.assertEqual(("instalacion", ana, "retirado"),
                             (found.tipo.name, found.responsable_id, found.estado.name))
            found_id = found.id_recurso
        page = self.client.get(f"{RESOURCES}/{found_id}").get_data(as_text=True)
        for text in ("Instalación", "Ana Pérez", "Retirado"):
            self.assertIn(text, page)
        # A blank type is none; the status is required.
        response = self.client.post(f"{RESOURCES}/{found_id}/editar", data={
            "recurso_necesario": "Aula", "tipo": "", "responsable_id": "", "estado": "activo"})
        self.assertEqual(302, response.status_code)
        found = self.fetch(RecursoCapacitacion, found_id)
        self.assertEqual((None, None, "activo"),
                         (found.tipo, found.responsable_id, found.estado.name))

    def test_the_list_filters_by_type_and_status(self) -> None:
        for name, tipo, estado in (("Sala azul", "instalacion", "activo"),
                                   ("Curso viejo", "curso", "retirado"),
                                   ("Curso nuevo", "curso", "activo")):
            self.seed_with(training_resources, {"recurso_necesario": name, "tipo": tipo,
                                                "estado": estado})
        self.login(OPERATIVO)
        for query, shown in (("", {"Sala azul", "Curso viejo", "Curso nuevo"}),
                             ("?tipo=curso", {"Curso viejo", "Curso nuevo"}),
                             ("?estado=activo", {"Sala azul", "Curso nuevo"}),
                             ("?tipo=curso&estado=retirado", {"Curso viejo"}),
                             ("?tipo=libro", {"Sala azul", "Curso viejo", "Curso nuevo"})):
            with self.subTest(query=query):
                html = self.client.get(f"{RESOURCES}/{query}").get_data(as_text=True)
                for name in ("Sala azul", "Curso viejo", "Curso nuevo"):
                    self.assertEqual(name in shown, name in html, name)

    def test_the_json_register_reads_and_writes_the_new_fields(self) -> None:
        self.login(ADMIN)
        created = self.client.post("/recurso_capacitacion/", json={
            "recurso_necesario": "Campus", "tipo": "plataforma", "estado": "retirado"})
        self.assertEqual(201, created.status_code, created.get_data(as_text=True))
        body = created.get_json()
        self.assertEqual(("plataforma", "retirado"), (body["tipo"], body["estado"]))
        listed = self.client.get("/recurso_capacitacion/").get_json()
        self.assertEqual("plataforma", listed[0]["tipo"])


class ResourceMcpTestCase(McpDbCase):
    async def test_the_module_describes_and_writes_type_owner_and_status(self) -> None:
        who = mcp_actor(ADMIN)
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        module = next(m for m in modules if m["slug"] == "recursos_capacitacion")
        self.assertLessEqual({"tipo", "responsable_id", "estado"},
                             {f["name"] for f in module["fields"]})
        self.assertLessEqual({"tipo", "estado"}, {f["name"] for f in module["filters"]})
        person = self.seed("personas")
        created = await self.call(who, "qms_create", {"module": "recursos_capacitacion", "data": {
            "recurso_necesario": "Aula", "tipo": "curso", "responsable_id": person,
            "estado": "retirado"}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual(("Curso", person, "Retirado"), (
            created.structured_content["tipo"], created.structured_content["responsable_id"],
            created.structured_content["estado"]))
        self.seed("recursos_capacitacion")
        listed = await self.call(who, "qms_list", {"module": "recursos_capacitacion",
                                                   "filters": {"estado": "retirado"}})
        self.assertEqual(1, listed.structured_content["total"])


# -- D16 (a): certificates of a competence record -----------------------------------------


class StorageBase(PeopleRoutesBase):
    """A temporary storage directory for the uploaded files."""

    def setUp(self) -> None:
        super().setUp()
        temporary = tempfile.TemporaryDirectory(prefix="competence-certificates-")
        self.addCleanup(temporary.cleanup)
        self.storage = Path(temporary.name)
        self.app.config["DOCUMENT_STORAGE_DIR"] = str(self.storage)
        self.ana = self.add_person()
        self.record = self.add_record(self.ana)

    def files(self) -> list[Path]:
        return sorted(path for path in self.storage.rglob("*") if path.is_file())

    def upload(self, content: bytes = PDF, name: str = "certificado.pdf", record: int | None = None):
        return self.client.post(f"{COMPETENCE}/{record or self.record}/certificados",
                                data={"file": (io.BytesIO(content), name)})


class DocumentFilesTestCase(unittest.TestCase):
    def store(self, content: bytes, name: str, **options):
        with tempfile.TemporaryDirectory() as base:
            stored = document_files.store(base, io.BytesIO(content), name, max_bytes=1000,
                                          **options)
            return stored, sorted(os.listdir(base))

    def test_images_are_accepted_only_where_the_caller_allows_them(self) -> None:
        allowed = document_files.CERTIFICATE_TYPES
        for content, name, mime in ((PDF, "a.pdf", "application/pdf"), (PNG, "a.png", "image/png"),
                                    (JPEG, "a.jpg", "image/jpeg"), (JPEG, "a.JPEG", "image/jpeg")):
            with self.subTest(name=name):
                stored, left = self.store(content, name, allowed=allowed)
                self.assertEqual((mime, len(content), sha256(content)),
                                 (stored.mime, stored.size, stored.sha256))
                self.assertEqual([stored.stored_name], left)
        for content, name in ((GIF, "a.gif"), (PNG, "a.pdf"), (PDF, "a.png"), (b"", "a.png"),
                              (b"x" * 2000, "a.pdf"), (PNG, "../../a.png.exe")):
            with self.subTest(refused=name), self.assertRaises(ValidationError):
                self.store(content, name, allowed=allowed)
        # Document attachments are unchanged: an image is still refused, with the same words.
        for content, name, message in (
                (PNG, "a.png", document_files.UNSUPPORTED),
                (PNG, "a.pdf", document_files.UNRECOGNIZED)):
            with self.subTest(document=name), self.assertRaises(ValidationError) as caught:
                self.store(content, name)
            self.assertEqual(message, caught.exception.message)


class CertificateServiceTestCase(StorageBase):
    def test_a_certificate_is_recorded_listed_and_deleted_with_a_reason(self) -> None:
        with self.app.app_context():
            who = Actor(1, "ana", ADMIN, "web", reason="Subido por error")
            stored = document_files.StoredFile("a" * 32, "cert.pdf", len(PDF), sha256(PDF),
                                               "application/pdf")
            created = competence.add_certificate(db.session, who, self.record, stored)
            db.session.commit()
            self.assertEqual(("cert.pdf", sha256(PDF), "application/pdf"), (
                created.attachment_name, created.attachment_sha256, created.attachment_mime))
            listed = competence.certificates(db.session, actor(OPERATIVO), self.record)
            self.assertEqual([created.id], [c.id for c in listed])
            self.assertEqual(1, len(db.session.get(CompetenceRecord, self.record).certificados))
            with self.assertRaises(Conflict):  # the record keeps its certificates
                competence.records.delete(db.session, who, self.record)
            db.session.rollback()
            for refused in (actor(OPERATIVO), actor(AUDITOR, channel="mcp")):
                with self.subTest(actor=refused.role.name), self.assertRaises(PermissionDenied):
                    competence.add_certificate(db.session, refused, self.record, stored)
            with self.assertRaises(PermissionDenied):
                competence.delete_certificate(db.session, actor(AUDITOR), created.id)
            removed = competence.delete_certificate(db.session, who, created.id)
            db.session.commit()
            self.assertEqual("a" * 32, removed)
            row = AuditLog.query.filter_by(entity_type="competencias_certificados",
                                           action="delete").one()
            self.assertEqual("Subido por error", row.motivo)
            self.assertEqual([], competence.certificates(db.session, actor(), self.record))

    def test_a_record_without_certificates_is_deleted_as_before(self) -> None:
        with self.app.app_context():
            competence.records.delete(db.session, actor(ADMIN), self.record)
            db.session.commit()
            self.assertEqual(0, CompetenceRecord.query.count())


class CertificateScreensTestCase(StorageBase):
    def test_an_upload_is_stored_checksummed_listed_and_downloaded_by_every_role(self) -> None:
        self.login(AUDITOR)
        response = self.upload()
        self.assertEqual(302, response.status_code, response.get_data(as_text=True))
        (path,) = self.files()
        self.assertEqual("competence-certificates", path.parent.name)
        self.assertEqual(PDF, path.read_bytes())
        with self.app.app_context():
            found = CompetenceCertificate.query.one()
            self.assertEqual((self.record, "certificado.pdf", sha256(PDF), len(PDF)),
                             (found.competencia_id, found.attachment_name,
                              found.attachment_sha256, found.attachment_size))
            self.assertEqual(path.name, found.attachment_path)
            certificate = found.id
        edit = self.client.get(f"{COMPETENCE}/{self.record}/editar").get_data(as_text=True)
        self.assertIn("certificado.pdf", edit)
        self.assertIn(sha256(PDF)[:12], edit)
        person_page = self.client.get(f"/personas/{self.ana}").get_data(as_text=True)
        self.assertIn(f"{COMPETENCE}/certificados/{certificate}", person_page)
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                served = self.client.get(f"{COMPETENCE}/certificados/{certificate}")
                self.assertEqual(200, served.status_code)
                self.assertEqual(PDF, served.get_data())
                self.assertEqual("application/pdf", served.mimetype)
                self.assertEqual("nosniff", served.headers["X-Content-Type-Options"])
                self.assertEqual("no-store", served.headers["Cache-Control"])
                self.assertTrue(served.headers["Content-Disposition"].startswith("attachment;"))

    def test_images_are_accepted_and_served_with_their_own_type(self) -> None:
        self.login(ADMIN)
        self.assertEqual(302, self.upload(PNG, "foto.png").status_code)
        with self.app.app_context():
            found = CompetenceCertificate.query.one()
            self.assertEqual("image/png", found.attachment_mime)
            certificate = found.id
        served = self.client.get(f"{COMPETENCE}/certificados/{certificate}")
        self.assertEqual(("image/png", PNG), (served.mimetype, served.get_data()))
        self.assertTrue(served.headers["Content-Disposition"].startswith("attachment;"))

    def test_a_refused_upload_stores_nothing_and_says_why(self) -> None:
        self.login(ADMIN)
        for content, name in ((GIF, "a.gif"), (PNG, "a.pdf"), (b"", "a.pdf"),
                              (b"x" * (document_files_limit() + 1), "big.pdf")):
            with self.subTest(name=name):
                response = self.upload(content, name)
                self.assertEqual(302, response.status_code)
                self.assertTrue(any(category == "danger" for category, _ in self.flashes()))
                self.assertEqual([], self.files())
                self.assertEqual(0, self.count(CompetenceCertificate))
        response = self.client.post(f"{COMPETENCE}/{self.record}/certificados", data={})
        self.assertEqual(302, response.status_code)
        self.assertEqual(404, self.upload(record=999).status_code)

    def test_the_upload_matrix_checks_the_content_and_the_exact_size_limit(self) -> None:
        self.login(ADMIN)
        limit = document_files_limit()
        self.assertEqual(10 * 1024 * 1024, limit)
        html = b"<html><script>alert(1)</script></html>"
        for content, name in ((html, "pagina.pdf"), (PNG, "foto.jpg"),
                              (b"%PDF-" + b"0" * (limit + 1 - 5), "grande.pdf")):
            with self.subTest(name=name):
                self.assertEqual(302, self.upload(content, name).status_code)
                self.assertTrue(any(category == "danger" for category, _ in self.flashes()))
                self.assertEqual(0, self.count(CompetenceCertificate))
                self.assertEqual([], self.files())
        exact = b"%PDF-" + b"0" * (limit - 5)
        self.assertEqual(limit, len(exact))
        self.assertEqual(302, self.upload(exact, "justo.pdf").status_code)
        self.assertEqual(1, self.count(CompetenceCertificate))
        (path,) = self.files()
        self.assertEqual(limit, path.stat().st_size)
        with self.app.app_context():
            self.assertEqual(limit, CompetenceCertificate.query.one().attachment_size)

    def test_a_traversing_file_name_is_reduced_to_its_base_name_inside_the_subdirectory(
            self) -> None:
        self.login(ADMIN)
        self.assertEqual(302, self.upload(PDF, "../../etc/passwd.pdf").status_code)
        with self.app.app_context():
            self.assertEqual("passwd.pdf", CompetenceCertificate.query.one().attachment_name)
        (path,) = self.files()
        self.assertEqual(competence.CERTIFICATE_SUBDIRECTORY, path.parent.name)
        self.assertEqual((self.storage / competence.CERTIFICATE_SUBDIRECTORY).resolve(),
                         path.resolve().parent)
        self.assertTrue(path.resolve().is_relative_to(self.storage.resolve()))

    def test_a_missing_file_is_a_404_and_the_download_is_always_an_attachment_with_ranges(
            self) -> None:
        self.login(ADMIN)
        self.upload()
        with self.app.app_context():
            certificate = CompetenceCertificate.query.one().id
        url = f"{COMPETENCE}/certificados/{certificate}"
        ranged = self.client.get(url, headers={"Range": "bytes=0-3"})
        self.assertEqual((206, PDF[:4]), (ranged.status_code, ranged.get_data()))
        for response in (self.client.get(url), ranged):
            self.assertTrue(response.headers["Content-Disposition"].startswith("attachment;"))
            self.assertEqual("nosniff", response.headers["X-Content-Type-Options"])
            self.assertEqual("no-store", response.headers["Cache-Control"])
        for path in self.files():
            path.unlink()
        self.assertEqual(404, self.client.get(url).status_code)

    def test_only_administrators_and_auditors_upload_and_only_administrators_delete(self) -> None:
        self.login(OPERATIVO)
        self.assertEqual(302, self.upload().status_code)  # redirected to the dashboard
        self.assertEqual([], self.files())
        self.login(AUDITOR)
        self.assertEqual(302, self.upload().status_code)
        with self.app.app_context():
            certificate = CompetenceCertificate.query.one().id
        url = f"{COMPETENCE}/certificados/{certificate}/eliminar"
        self.client.post(url)
        self.assertEqual(1, self.count(CompetenceCertificate))
        self.login(ADMIN)
        response = self.client.post(url, data={"motivo": "Fichero equivocado"})
        self.assertEqual(302, response.status_code)
        self.assertEqual((0, []), (self.count(CompetenceCertificate), self.files()))
        with self.app.app_context():
            row = AuditLog.query.filter_by(entity_type="competencias_certificados",
                                           action="delete").one()
            self.assertEqual("Fichero equivocado", row.motivo)
        self.assertEqual(404, self.client.get(f"{COMPETENCE}/certificados/{certificate}").status_code)

    def test_a_record_with_certificates_is_not_deleted_and_says_to_remove_them_first(self) -> None:
        self.login(ADMIN)
        self.upload()
        self.client.post(f"{COMPETENCE}/{self.record}/eliminar")
        self.assertIn(("danger", competence.RECORD_HAS_CERTIFICATES), self.flashes())
        self.assertIsNotNone(self.stored(CompetenceRecord, self.record))

    def test_the_text_evidence_and_the_record_form_work_as_before(self) -> None:
        self.login(ADMIN)
        html = self.client.get(f"{COMPETENCE}/{self.record}/editar").get_data(as_text=True)
        self.assertIn('value="Certificado"', html)
        response = self.client.post(f"{COMPETENCE}/{self.record}/editar", data={
            "requisito_id": "", "evidencia": "Otra evidencia", "capacitacion_id": "",
            "fecha_obtencion": "2026-01-10", "evaluacion_eficacia": "pendiente"})
        self.assertEqual(302, response.status_code)
        self.assertEqual("Otra evidencia", self.stored(CompetenceRecord, self.record).evidencia)


def document_files_limit() -> int:
    from app.config import Config

    return min(Config.DOCUMENT_MAX_BYTES, competence.CERTIFICATE_MAX_BYTES)


class CleanupCommandTestCase(StorageBase):
    def test_the_cleanup_keeps_referenced_certificates_and_removes_orphans(self) -> None:
        self.login(ADMIN)
        self.upload()
        directory = self.storage / competence.CERTIFICATE_SUBDIRECTORY
        orphan = directory / ("b" * 32)
        orphan.write_bytes(PDF)
        os.utime(orphan, (0, 0))
        (referenced,) = [p for p in directory.iterdir() if p.name != orphan.name]
        os.utime(referenced, (0, 0))
        runner = self.app.test_cli_runner()
        dry = runner.invoke(args=["cleanup-document-files", "--dry-run"])
        self.assertEqual(0, dry.exit_code, dry.output)
        self.assertIn("Competence certificates: 1 referenced, 1 orphaned", dry.output)
        self.assertTrue(orphan.exists())
        done = runner.invoke(args=["cleanup-document-files"])
        self.assertEqual(0, done.exit_code, done.output)
        self.assertEqual([False, True], [orphan.exists(), referenced.exists()])

    def test_a_symlinked_certificate_directory_is_not_cleaned(self) -> None:
        self.login(ADMIN)
        outside = Path(tempfile.mkdtemp(prefix="outside-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(outside, ignore_errors=True))
        victim = outside / ("9" * 32)
        victim.write_bytes(PDF)
        os.utime(victim, (0, 0))
        (self.storage / competence.CERTIFICATE_SUBDIRECTORY).symlink_to(outside)
        done = self.app.test_cli_runner().invoke(args=["cleanup-document-files"])
        self.assertEqual(0, done.exit_code, done.output)
        self.assertTrue(victim.exists())


class CertificateMcpTestCase(McpDbCase):
    async def test_a_record_lists_its_certificates_by_name_and_checksum_and_none_is_writable(
            self) -> None:
        who = mcp_actor(ADMIN)
        person = self.seed("personas")
        record = (await self.call(who, "qms_create", {"module": "competencias_acreditadas", "data": {
            "persona_id": person, "evidencia": "Diploma", "fecha_obtencion": "2026-01-10"}})
        ).structured_content["id"]
        self.assertEqual([], (await self.call(who, "qms_get", {
            "module": "competencias_acreditadas", "id": record})).structured_content["certificados"])
        stored = document_files.StoredFile("c" * 32, "diploma.pdf", len(PDF), sha256(PDF),
                                           "application/pdf")
        competence.add_certificate(db.session, Actor(1, "web", ADMIN, "web"), record, stored)
        db.session.commit()
        shown = (await self.call(who, "qms_get", {"module": "competencias_acreditadas",
                                                  "id": record})).structured_content
        (entry,) = shown["certificados"]
        self.assertEqual(("diploma.pdf", sha256(PDF)), (entry["nombre"], entry["sha256"]))
        self.assertNotIn("c" * 32, str(shown))  # the stored name never leaves the server
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        fields = {f["name"] for m in modules if m["slug"] == "competencias_acreditadas"
                  for f in m["fields"]}
        self.assertNotIn("certificados", fields)
        changed = await self.call(who, "qms_update", {
            "module": "competencias_acreditadas", "id": record,
            "data": {"certificados": []}})
        self.assertTrue(changed.is_error)


# -- D16 (b): the final evaluation of a training -------------------------------------------


EVALUATION = {"evaluacion_resultado": "eficaz", "fecha_evaluacion": date(2026, 10, 20),
              "evaluador_id": None, "evaluacion_comentario": "Aplica lo aprendido"}


class TrainingEvaluationServiceTestCase(ServiceBase):
    def setUp(self) -> None:
        super().setUp()
        self.ana = people.create(db.session, SYSTEM, {"nombre": "Ana"}).id
        self.luis = people.create(db.session, SYSTEM, {"nombre": "Luis"}).id
        db.session.commit()
        self.base = {"tema": "Seguridad", "fecha": date(2026, 10, 1), "personal": "Ana",
                     "persona_id": self.ana}

    def create(self, **values) -> Capacitacion:
        found = training.create(db.session, actor(ADMIN), self.base | values, today=TODAY)
        db.session.commit()
        return found

    def test_the_final_evaluation_is_recorded_with_result_date_evaluator_and_comment(self) -> None:
        found = self.create(**EVALUATION | {"evaluador_id": self.luis})
        self.assertEqual(("eficaz", date(2026, 10, 20), self.luis, "Aplica lo aprendido"), (
            found.evaluacion_resultado.name, found.fecha_evaluacion, found.evaluador_id,
            found.evaluacion_comentario))
        plain = self.create()
        self.assertEqual(("pendiente", None, None, None), (
            plain.evaluacion_resultado.name, plain.fecha_evaluacion, plain.evaluador_id,
            plain.evaluacion_comentario))
        with self.assertRaises(ValidationError):
            training.update(db.session, actor(ADMIN), plain.id,
                            {"evaluacion_resultado": "mal"}, today=TODAY)

    def test_a_result_other_than_pending_needs_its_date_and_evaluator(self) -> None:
        for values in ({"evaluacion_resultado": "no_eficaz"},
                       {"evaluacion_resultado": "eficaz", "fecha_evaluacion": date(2026, 10, 20)},
                       {"evaluacion_resultado": "eficaz", "evaluador_id": self.luis}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                self.create(**values)
        db.session.rollback()
        found = self.create(evaluacion_resultado="pendiente", evaluacion_comentario="Por ver")
        with self.assertRaises(ValidationError):
            training.update(db.session, actor(ADMIN), found.id,
                            {"evaluacion_resultado": "eficaz"}, today=TODAY)

    def test_the_date_is_not_in_the_future_nor_before_the_training_and_the_evaluator_is_active(
            self) -> None:
        for when in (date(2027, 1, 1), date(2026, 9, 30)):
            with self.subTest(when=when), self.assertRaises(ValidationError):
                self.create(evaluacion_resultado="eficaz", fecha_evaluacion=when,
                            evaluador_id=self.luis)
        db.session.rollback()
        inactive = people.create(db.session, SYSTEM, {"nombre": "Eva", "activo": False}).id
        with self.assertRaises(ValidationError):
            self.create(evaluacion_resultado="eficaz", fecha_evaluacion=date(2026, 10, 2),
                        evaluador_id=inactive)
        db.session.rollback()
        kept = self.create(evaluacion_resultado="eficaz", fecha_evaluacion=date(2026, 12, 24),
                           evaluador_id=self.luis)
        # A date already stored is kept as it is when it is not touched.
        later = training.update(db.session, actor(ADMIN), kept.id, {"duracion_horas": 3},
                                today=date(2030, 1, 1))
        self.assertEqual(3, later.duracion_horas)
        with self.assertRaises(Conflict):  # the evaluator is cited
            people.delete(db.session, actor(ADMIN), self.luis)

    def test_moving_the_training_after_its_stored_evaluation_is_refused(self) -> None:
        found = self.create(evaluacion_resultado="eficaz", fecha_evaluacion=date(2026, 10, 6),
                            evaluador_id=self.luis)
        with self.assertRaises(ValidationError):
            training.update(db.session, actor(ADMIN), found.id, {"fecha": date(2026, 10, 20)},
                            today=TODAY)
        db.session.rollback()
        self.assertEqual(date(2026, 10, 1), db.session.get(Capacitacion, found.id).fecha)
        moved = training.update(db.session, actor(ADMIN), found.id, {"fecha": date(2026, 10, 6)},
                                today=TODAY)
        self.assertEqual(date(2026, 10, 6), moved.fecha)

    def test_the_old_free_text_is_read_only_unchanged_accepted_changed_refused(self) -> None:
        old = db.session.execute(Capacitacion.__table__.insert().values(
            tema="Antigua", fecha=date(2026, 1, 1), personal="Ana", evaluacion_final="Apto"))
        db.session.commit()
        old_id = old.inserted_primary_key[0]
        with self.assertRaises(ValidationError) as caught:
            training.update(db.session, actor(ADMIN), old_id, {"evaluacion_final": "Otro"},
                            today=TODAY)
        self.assertEqual(training.LEGACY_FINAL_EVALUATION, caught.exception.message)
        db.session.rollback()
        same = training.update(db.session, actor(ADMIN), old_id,
                               {"evaluacion_final": "Apto", "duracion_horas": 2}, today=TODAY)
        self.assertEqual(("Apto", 2), (same.evaluacion_final, same.duracion_horas))
        with self.assertRaises(ValidationError):  # nothing to keep on a new record
            self.create(evaluacion_final="Apto")
        db.session.rollback()
        self.assertEqual("Apto", db.session.get(Capacitacion, old_id).evaluacion_final)
        blank = self.create(evaluacion_final="")
        self.assertIsNone(blank.evaluacion_final)

    def test_the_existing_register_rules_still_hold(self) -> None:
        found = self.create()
        self.assertEqual("Ana", found.personal)
        with self.assertRaises(ValidationError):
            training.create(db.session, actor(ADMIN), {"tema": "x"}, today=TODAY)
        with self.assertRaises(ValidationError):
            training.update(db.session, actor(ADMIN), found.id, {"persona_id": 999}, today=TODAY)
        db.session.rollback()
        self.assertEqual([found.id], [c.id for c in training.list_(db.session, actor())])


class TrainingScreensTestCase(PeopleRoutesBase):
    FORM = {"tema": "Seguridad", "fecha": "2026-10-01", "personal": "Ana", "persona_id": "",
            "duracion_horas": "4"}

    def test_the_form_records_the_evaluation_and_has_no_field_for_the_old_text(self) -> None:
        ana, luis = self.add_person(), self.add_person("Luis Gil")
        self.login(ADMIN)
        html = self.client.get(f"{TRAININGS}/nueva").get_data(as_text=True)
        for text in ("Eficaz", "No eficaz", "Pendiente", "Luis Gil", "Comentario"):
            self.assertIn(text, html)
        self.assertNotIn('name="evaluacion_final"', html)
        response = self.client.post(f"{TRAININGS}/nueva", data=self.FORM | {
            "persona_id": str(ana), "evaluacion_resultado": "eficaz",
            "fecha_evaluacion": "2026-10-20", "evaluador_id": str(luis),
            "evaluacion_comentario": "Aplica lo aprendido"})
        self.assertEqual(302, response.status_code)
        with self.app.app_context():
            found = Capacitacion.query.one()
            self.assertEqual(("eficaz", date(2026, 10, 20), luis, "Aplica lo aprendido"), (
                found.evaluacion_resultado.name, found.fecha_evaluacion, found.evaluador_id,
                found.evaluacion_comentario))
            record = found.id
        response = self.client.post(f"{TRAININGS}/editar/{record}", data=self.FORM | {
            "persona_id": str(ana), "evaluacion_resultado": "no_eficaz", "fecha_evaluacion": "",
            "evaluador_id": ""})
        self.assertEqual(200, response.status_code)  # no date nor evaluator: the form says why
        self.assertIn("necesita la fecha", response.get_data(as_text=True))
        self.assertEqual("eficaz", self.fetch(Capacitacion, record).evaluacion_resultado.name)

    def test_the_old_text_is_shown_read_only_on_the_page_and_the_pdf(self) -> None:
        with self.app.app_context():
            result = db.session.execute(Capacitacion.__table__.insert().values(
                tema="Antigua", fecha=date(2026, 1, 1), personal="Ana",
                evaluacion_final="Apto"))
            db.session.commit()
            record = result.inserted_primary_key[0]
        self.login(ADMIN)
        page = self.client.get(f"{TRAININGS}/editar/{record}").get_data(as_text=True)
        self.assertIn("Evaluación final (texto heredado)", page)
        self.assertIn("Apto", page)
        self.assertNotIn('name="evaluacion_final"', page)
        response = self.client.post(f"{TRAININGS}/editar/{record}", data=self.FORM | {
            "tema": "Antigua", "evaluacion_final": "Otro"})
        self.assertEqual(302, response.status_code)  # the field is not read from the form
        self.assertEqual("Apto", self.fetch(Capacitacion, record).evaluacion_final)
        self.assertEqual(200, self.client.get(f"{TRAININGS}/exportar_pdf/{record}").status_code)

    def test_the_pdf_template_shows_the_structured_evaluation_and_the_old_text(self) -> None:
        from flask import render_template

        found = Capacitacion(
            id=1, tema="Seguridad", fecha=date(2026, 10, 1), personal="Ana",
            evaluacion_final="Apto", evaluacion_resultado=ResultadoEvaluacionCapacitacion.eficaz,
            fecha_evaluacion=date(2026, 10, 20), evaluacion_comentario="Aplica lo aprendido")
        with self.app.test_request_context():
            html = render_template("capacitaciones/pdf_template.html", capacitacion=found,
                                   generado=date(2026, 12, 24),
                                   evaluador="Luis Gil")
        for text in ("Eficaz", "20/10/2026", "Luis Gil", "Aplica lo aprendido",
                     "Evaluación final (texto heredado)", "Apto"):
            with self.subTest(text=text):
                self.assertIn(text, html)


class TrainingMcpTestCase(McpDbCase):
    async def test_the_module_writes_the_evaluation_and_returns_the_old_text_read_only(self) -> None:
        who = mcp_actor(ADMIN)
        person = self.seed("personas")
        evaluator = self.seed("personas")
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        fields = {f["name"] for m in modules if m["slug"] == "capacitaciones"
                  for f in m["fields"]}
        self.assertLessEqual({"evaluacion_resultado", "fecha_evaluacion", "evaluador_id",
                              "evaluacion_comentario"}, fields)
        self.assertNotIn("evaluacion_final", fields)
        created = await self.call(who, "qms_create", {"module": "capacitaciones", "data": {
            "tema": "Seguridad", "fecha": "2020-10-01", "persona_id": person,
            "evaluacion_resultado": "eficaz", "fecha_evaluacion": "2020-10-20",
            "evaluador_id": evaluator}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual("Eficaz", created.structured_content["evaluacion_resultado"])
        future = await self.call(who, "qms_update", {
            "module": "capacitaciones", "id": created.structured_content["id"],
            "data": {"fecha_evaluacion": "2999-01-01"}})
        self.assertTrue(future.is_error)
        legacy = await self.call(who, "qms_create", {"module": "capacitaciones", "data": {
            "tema": "x", "fecha": "2020-10-01", "personal": "Ana", "evaluacion_final": "Apto"}})
        self.assertTrue(legacy.is_error)


if __name__ == "__main__":
    unittest.main()
