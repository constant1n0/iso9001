"""Documented information, clause 7.5.3: external origin, retention and disposition (T5 / D7).

A document records whether it is of external origin and who issues it, and a
retention period for its obsolete revisions. Once the period has passed an
administrator disposes of an obsolete revision (destroyed or archived); the
disposition is an immutable record, and the file of a destroyed revision is no
longer served. Every test runs with the audit flush guard installed.
"""

from __future__ import annotations

import io
from datetime import date
from unittest.mock import patch

from mcp_support import McpDbCase, mcp_actor
from sqlalchemy.exc import IntegrityError
from test_document_files import PDF
from test_document_screens import (ADMIN, AUDITOR, BASE, DENIED, OPERATIVO, SYSTEM,
                                   TODAY_IN_ROUTES, ScreensBase)

from app.extensions import db
from app.models import (AuditLog, Document, DocumentRevision, DisposicionRevision, EstadoRevision,
                        MetodoDisposicion, Person)
from app.services import document_revisions, documents
from app.services.actor import Actor
from app.services.errors import PermissionDenied, ValidationError

R = EstadoRevision
OBSOLETE_ON = date(2024, 1, 31)  # revision 1 became obsolete when revision 2 was published
TODAY = date(2026, 10, 30)
ENDS_ON = date(2025, 1, 31)  # 12 months after OBSOLETE_ON
WEB_ADMIN = Actor(1, "admin", ADMIN, "web", reason="Motivo de prueba")
WEB_AUDITOR = Actor(2, "auditor", AUDITOR, "web")


class OriginsBase(ScreensBase):
    def obsolete(self, code: str = "DOC-1", months: int | None = 12, attach: bool = False,
                 obsolete_on: date = OBSOLETE_ON) -> tuple[int, int]:
        """A document whose revision 1 became obsolete on ``obsolete_on``; ``(doc, rev1)``."""
        doc_id = self.seed(code, conservacion_meses=months)
        rev1 = self.revision(doc_id, 1).id
        if attach:
            self.login(ADMIN)
            upload = self.client.post(self.rev_url(doc_id, rev1, "attachment"),
                                      data={"file": (io.BytesIO(PDF), "Manual.pdf")},
                                      content_type="multipart/form-data")
            self.assertEqual(302, upload.status_code)
        self.advance(doc_id, 1, R.vigente)
        draft = self.later_draft(doc_id)
        with self.app.app_context():
            document_revisions.submit(db.session, SYSTEM, draft)
            document_revisions.approve(db.session, SYSTEM, draft, approver_id=self.luis,
                                       today=obsolete_on)
            document_revisions.publish(db.session, SYSTEM, draft, today=obsolete_on)
            db.session.commit()
        return doc_id, rev1

    def dispose(self, rev_id: int, actor: Actor = WEB_ADMIN, today: date = TODAY, **data):
        values = {"metodo": "destruida", "fecha": date(2025, 2, 1), "persona_id": self.eva,
                  "nota": "Triturado"} | data
        with self.app.app_context():
            written = document_revisions.dispose(db.session, actor, rev_id, values, today=today)
            db.session.commit()
            return written.id

    def refused(self, rev_id: int, message_part: str, actor: Actor = WEB_ADMIN,
                today: date = TODAY, **data) -> None:
        with self.app.app_context():
            before = DisposicionRevision.query.count()
            with self.assertRaises(ValidationError) as caught:
                values = {"metodo": "destruida", "fecha": date(2025, 2, 1),
                          "persona_id": self.eva} | data
                document_revisions.dispose(db.session, actor, rev_id, values, today=today)
            db.session.rollback()
            self.assertIn(message_part, caught.exception.message)
            self.assertEqual(before, DisposicionRevision.query.count())


class OriginTestCase(OriginsBase):
    def test_origin_must_be_consistent_with_its_issuer_both_ways(self) -> None:
        with self.app.app_context():
            base = {"title": "Norma", "code": "N-1", "category": "OTRO", "owner_id": self.eva,
                    "author_id": self.eva, "content": "x"}
            with self.assertRaises(ValidationError) as external:
                documents.create(db.session, SYSTEM, base | {"origen_externo": True})
            self.assertEqual("Un documento de origen externo debe indicar quién lo emite.",
                             external.exception.message)
            with self.assertRaises(ValidationError) as internal:
                documents.create(db.session, SYSTEM, base | {"emisor_externo": "AENOR"})
            self.assertEqual("Un documento de origen interno no puede indicar un emisor externo.",
                             internal.exception.message)
            with self.assertRaises(ValidationError):  # blank is no issuer
                documents.create(db.session, SYSTEM,
                                 base | {"origen_externo": True, "emisor_externo": "  "})
            with self.assertRaises(ValidationError):
                documents.create(db.session, SYSTEM,
                                 base | {"origen_externo": True, "emisor_externo": "x" * 201})
            with self.assertRaises(ValidationError):
                documents.create(db.session, SYSTEM, base | {"origen_externo": 1})
            db.session.rollback()
            self.assertEqual(0, Document.query.count())
            created = documents.create(
                db.session, SYSTEM, base | {"origen_externo": True, "emisor_externo": " AENOR "})
            self.assertEqual((True, "AENOR"), (created.origen_externo, created.emisor_externo))
            # An update is judged against what the document holds now.
            with self.assertRaises(ValidationError):
                documents.update(db.session, SYSTEM, created.id, {"origen_externo": False})
            with self.assertRaises(ValidationError):
                documents.update(db.session, SYSTEM, created.id, {"emisor_externo": None})
            documents.update(db.session, SYSTEM, created.id,
                             {"origen_externo": False, "emisor_externo": None})
            self.assertEqual((False, None), (created.origen_externo, created.emisor_externo))
            with self.assertRaises(ValidationError):
                documents.update(db.session, SYSTEM, created.id, {"emisor_externo": "AENOR"})

    def test_the_database_refuses_inconsistent_origin_and_bad_retention(self) -> None:
        for values in ({"origen_externo": True}, {"origen_externo": False, "emisor_externo": "x"},
                       {"origen_externo": True, "emisor_externo": " "},
                       {"conservacion_meses": 0}, {"conservacion_meses": -3}):
            with self.subTest(values=values), self.app.app_context():
                with self.assertRaises(IntegrityError):
                    db.session.execute(Document.__table__.insert().values(
                        title="t", code="K", category="OTRO", **values))
                db.session.rollback()

    def test_retention_must_be_a_positive_whole_number_of_months(self) -> None:
        with self.app.app_context():
            doc = documents.update(db.session, SYSTEM, self.seed("A-1"), {"conservacion_meses": 24})
            self.assertEqual(24, doc.conservacion_meses)
            documents.update(db.session, SYSTEM, doc.id, {"conservacion_meses": None})
            self.assertIsNone(doc.conservacion_meses)  # indefinitely
            for bad in (0, -1, 1201, "12", 1.5, True):
                with self.subTest(bad=bad), self.assertRaises(ValidationError) as caught:
                    documents.update(db.session, SYSTEM, doc.id, {"conservacion_meses": bad})
                self.assertIn("conservación", caught.exception.message)

    def test_the_web_form_records_origin_and_retention_and_the_list_filters_by_origin(self) -> None:
        self.login(ADMIN)
        page = self.html(f"{BASE}/new")
        for text in ("Origen externo", "Emisor externo", "Conservación de las revisiones obsoletas"):
            self.assertIn(text, page)
        base = {"title": "Norma UNE", "code": "UNE-1", "category": "OTRO",
                "owner_id": str(self.eva), "author_id": str(self.eva), "content": "x"}
        refused = self.client.post(f"{BASE}/new", data=base | {"origen_externo": "y"})
        self.assertEqual(200, refused.status_code)  # the form shows again, with the reason
        self.assertIn("Un documento de origen externo debe indicar quién lo emite.",
                      refused.get_data(as_text=True))
        self.post(f"{BASE}/new", base | {"origen_externo": "y", "emisor_externo": "UNE",
                                          "conservacion_meses": "36"})
        self.post(f"{BASE}/new", base | {"code": "INT-1", "title": "Interno"})
        with self.app.app_context():
            external = Document.query.filter_by(code="UNE-1").one()
            internal = Document.query.filter_by(code="INT-1").one()
            self.assertEqual((True, "UNE", 36), (external.origen_externo, external.emisor_externo,
                                                  external.conservacion_meses))
            self.assertEqual((False, None, None), (internal.origen_externo, internal.emisor_externo,
                                                    internal.conservacion_meses))
            ext_id, int_id = external.id, internal.id
        page = self.html(self.detail(ext_id))
        for text in ("Origen externo", "UNE", "36 meses"):
            self.assertIn(text, page)
        self.assertIn("Origen interno", self.html(self.detail(int_id)))
        cases = {"?origen=externo": {"UNE-1"}, "?origen=interno": {"INT-1"},
                 "?origen=otro": {"UNE-1", "INT-1"}, "": {"UNE-1", "INT-1"}}
        for query, codes in cases.items():
            with self.subTest(query=query):
                html = self.html(f"{BASE}/{query}")
                self.assertEqual(codes, {c for c in ("UNE-1", "INT-1")
                                         if f'<td class="mono">{c}</td>' in html})
        self.assertIn("Origen", self.html(f"{BASE}/"))
        edited = self.client.post(f"{BASE}/edit/{ext_id}", data={
            "title": "Norma UNE", "code": "UNE-1", "category": "OTRO", "owner_id": str(self.eva),
            "emisor_externo": "UNE", "conservacion_meses": "36"})  # the box is cleared
        self.assertEqual(200, edited.status_code)
        self.assertIn("Un documento de origen interno no puede indicar un emisor externo.",
                      edited.get_data(as_text=True))

    def test_a_plain_document_keeps_working_with_the_defaults(self) -> None:
        doc_id = self.seed("PLAIN-1")
        with self.app.app_context():
            doc = db.session.get(Document, doc_id)
            self.assertEqual((False, None, None),
                             (doc.origen_externo, doc.emisor_externo, doc.conservacion_meses))
            documents.update(db.session, SYSTEM, doc_id, {"title": "Otro título"})
            self.assertEqual("Otro título", doc.title)


class RetentionTestCase(OriginsBase):
    def retention_end(self, rev_id: int):
        with self.app.app_context():
            revision = db.session.get(DocumentRevision, rev_id)
            return document_revisions.retention_end(db.session, revision)

    def test_retention_ends_the_given_months_after_the_obsolescence_date(self) -> None:
        _, rev1 = self.obsolete(months=12)
        self.assertEqual(ENDS_ON, self.retention_end(rev1))
        _, month_end = self.obsolete("DOC-2", months=1)  # 31 January plus one month
        self.assertEqual(date(2024, 2, 29), self.retention_end(month_end))

    def test_without_a_period_or_obsolescence_there_is_no_end(self) -> None:
        _, indefinite = self.obsolete(months=None)
        self.assertIsNone(self.retention_end(indefinite))
        doc_id = self.seed("LIVE-1", R.vigente, conservacion_meses=12)
        self.assertIsNone(self.retention_end(self.revision(doc_id, 1).id))  # in force

    def test_a_revision_obsolete_before_the_date_was_recorded_uses_the_next_effective_date(self) -> None:
        doc_id, rev1 = self.obsolete(months=12)
        with self.app.app_context():
            db.session.execute(DocumentRevision.__table__.update().where(
                DocumentRevision.__table__.c.id == rev1).values(obsolete_from=None))
            db.session.commit()
        self.assertEqual(ENDS_ON, self.retention_end(rev1))  # revision 2 took effect that day
        with self.app.app_context():  # no next revision either: not disposable yet
            db.session.execute(DocumentRevision.__table__.update().where(
                DocumentRevision.__table__.c.document_id == doc_id,
                DocumentRevision.__table__.c.numero == 2).values(effective_from=None))
            db.session.commit()
        self.assertIsNone(self.retention_end(rev1))
        self.refused(rev1, "determinar")


class DispositionTestCase(OriginsBase):
    def test_an_administrator_disposes_of_an_obsolete_revision_after_its_retention(self) -> None:
        _, rev1 = self.obsolete()
        disposition_id = self.dispose(rev1)
        with self.app.app_context():
            found = db.session.get(DisposicionRevision, disposition_id)
            self.assertEqual((rev1, MetodoDisposicion.destruida, date(2025, 2, 1), self.eva,
                              "Triturado"),
                             (found.revision_id, found.metodo, found.fecha, found.persona_id,
                              found.nota))
            self.assertEqual(
                [("create", "disposiciones_revision")],
                [(row.action, row.entity_type) for row in AuditLog.query.order_by(
                    AuditLog.id.desc()).limit(1)])
        self.dispose_again_is_refused(rev1)

    def dispose_again_is_refused(self, rev_id: int) -> None:
        self.refused(rev_id, "ya tiene una disposición")

    def test_it_is_refused_before_the_retention_ends_and_on_the_day_it_ends_it_is_allowed(self) -> None:
        _, rev1 = self.obsolete()
        self.refused(rev1, "31/01/2025", today=date(2025, 1, 30), fecha=date(2025, 1, 30))
        self.assertTrue(self.dispose(rev1, today=ENDS_ON, fecha=ENDS_ON))

    def test_it_is_refused_for_revisions_that_are_not_obsolete_or_have_no_period(self) -> None:
        effective = self.seed("EFF-1", R.vigente, conservacion_meses=12)
        draft = self.seed("DRA-1", conservacion_meses=12)
        _, indefinite = self.obsolete("OLD-1", months=None)
        self.refused(self.revision(effective, 1).id, "obsoleta")
        self.refused(self.revision(draft, 1).id, "obsoleta")
        self.refused(indefinite, "periodo de conservación")

    def test_the_fields_are_validated(self) -> None:
        _, rev1 = self.obsolete()
        self.refused(rev1, "futura", fecha=date(2026, 10, 31))
        self.refused(rev1, "anterior", fecha=date(2025, 1, 30))
        self.refused(rev1, "metodo", metodo="quemada")
        self.refused(rev1, "persona_id", persona_id=999)
        self.refused(rev1, "persona_id", persona_id=None)
        self.refused(rev1, "fecha", fecha="2025-02-01")
        with self.app.app_context():
            with self.assertRaises(ValidationError):
                document_revisions.dispose(db.session, WEB_ADMIN, rev1, {"metodo": "destruida"},
                                           today=TODAY)
            with self.assertRaises(ValidationError):
                document_revisions.dispose(db.session, WEB_ADMIN, rev1, {
                    "metodo": "archivada", "fecha": ENDS_ON, "persona_id": self.eva,
                    "otra": 1}, today=TODAY)

    def test_only_administrators_dispose_and_only_on_the_web(self) -> None:
        _, rev1 = self.obsolete()
        with self.app.app_context():
            for actor in (WEB_AUDITOR, Actor(3, "op", OPERATIVO, "web"),
                          Actor(1, "admin", ADMIN, "mcp")):
                with self.subTest(actor=actor.label, channel=actor.channel):
                    with self.assertRaises(PermissionDenied):
                        document_revisions.dispose(
                            db.session, actor, rev1, {"metodo": "archivada", "fecha": ENDS_ON,
                                                      "persona_id": self.eva}, today=TODAY)
            self.assertEqual(0, DisposicionRevision.query.count())

    def test_a_disposition_is_immutable_once_written(self) -> None:
        _, rev1 = self.obsolete()
        disposition_id = self.dispose(rev1)
        with self.app.app_context():
            found = db.session.get(DisposicionRevision, disposition_id)
            found.nota = "Cambiada"
            with self.assertRaises(Exception):
                db.session.flush()
            db.session.rollback()
            found = db.session.get(DisposicionRevision, disposition_id)
            db.session.delete(found)
            with self.assertRaises(Exception):
                db.session.flush()
            db.session.rollback()
            self.assertEqual("Triturado", db.session.get(DisposicionRevision, disposition_id).nota)
        self.login(ADMIN)
        for verb in ("edit", "delete"):  # there is no such screen
            self.assertEqual(404, self.client.post(
                self.rev_url(*self.ids_of(rev1), f"disposition/{verb}")).status_code)

    def ids_of(self, rev_id: int) -> tuple[int, int]:
        with self.app.app_context():
            return db.session.get(DocumentRevision, rev_id).document_id, rev_id

    def test_a_destroyed_revisions_file_is_no_longer_downloadable_but_its_evidence_stays(self) -> None:
        doc_id, rev1 = self.obsolete(attach=True)
        url = self.rev_url(doc_id, rev1, "attachment")
        self.login(ADMIN)
        before = self.client.get(url)
        self.assertEqual(200, before.status_code)  # obsolete without a disposition: unchanged
        self.assertEqual(PDF, before.data)
        self.dispose(rev1, metodo="archivada")
        self.assertEqual(200, self.client.get(url).status_code)  # archived elsewhere: still ours
        with self.app.app_context():
            revision = db.session.get(DocumentRevision, rev1)
            stored = (revision.attachment_name, revision.attachment_sha256,
                      revision.attachment_size)
        # A second revision shows the destroyed case on a fresh document.
        doc2, rev2 = self.obsolete("DOC-2", attach=True)
        self.dispose(rev2, metodo="destruida")
        self.assertEqual(410, self.client.get(self.rev_url(doc2, rev2, "attachment")).status_code)
        page = self.html(self.detail(doc2))
        self.assertIn("Destruida", page)
        self.assertNotIn(f'href="{self.rev_url(doc2, rev2, "attachment")}"', page)
        with self.app.app_context():
            kept = db.session.get(DocumentRevision, rev2)
            self.assertEqual("Manual.pdf", kept.attachment_name)
            self.assertEqual(64, len(kept.attachment_sha256))
            self.assertTrue(kept.attachment_path)
        self.assertEqual("Manual.pdf", stored[0])

    def test_the_page_lists_the_disposition_and_the_end_of_the_retention(self) -> None:
        doc_id, rev1 = self.obsolete()
        self.login(ADMIN)
        page = self.html(self.detail(doc_id))
        for text in ("Conservación hasta el 31/01/2025", "Registrar disposición"):
            self.assertIn(text, page)
        self.dispose(rev1, metodo="archivada", nota="Archivo central")
        page = self.html(self.detail(doc_id))
        for text in ("Archivada fuera del sistema", "01/02/2025", "Eva Ruiz", "Archivo central"):
            self.assertIn(text, page)
        self.assertNotIn("Registrar disposición", page)

    def test_the_web_form_disposes_and_explains_a_refusal(self) -> None:
        doc_id, rev1 = self.obsolete()
        url = self.rev_url(doc_id, rev1, "disposition")
        self.login(AUDITOR)
        self.assertEqual(302, self.client.get(url).status_code)
        self.assertIn(DENIED, self.flashes())
        self.login(ADMIN)
        self.assertIn("Registrar disposición", self.html(url))
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            refused = self.client.post(url, data={"metodo": "destruida", "fecha": "2026-12-01",
                                                  "persona_id": str(self.eva)})
            self.assertEqual(200, refused.status_code)
            self.assertIn("La fecha de la disposición no puede ser futura.",
                          refused.get_data(as_text=True))
            self.post(url, {"metodo": "destruida", "fecha": "2025-02-01",
                            "persona_id": str(self.eva), "nota": "Triturado"},
                      expect=self.detail(doc_id))
        self.assertIn(("success", "Disposición registrada."), self.flashes())
        with self.app.app_context():
            self.assertEqual(1, DisposicionRevision.query.count())

    def test_the_documents_screen_lists_the_revisions_whose_retention_has_ended(self) -> None:
        _, due = self.obsolete("DUE-1", months=12)
        _, disposed = self.obsolete("DONE-1", months=12)
        self.obsolete("WAIT-1", months=120)  # retention still running
        self.obsolete("KEEP-1", months=None)  # kept indefinitely
        self.dispose(disposed)
        title = "Revisiones con la conservación cumplida"
        for role in (ADMIN, AUDITOR):
            with self.subTest(role=role.name):
                self.login(role)
                with patch(TODAY_IN_ROUTES, return_value=TODAY):
                    html = self.html(f"{BASE}/")
                self.assertIn(title, html)
                section = html.split(title, 1)[1].split("</section>", 1)[0]
                self.assertIn("DUE-1", section)
                for other in ("DONE-1", "WAIT-1", "KEEP-1"):
                    self.assertNotIn(other, section)
        self.login(OPERATIVO)
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            self.assertNotIn(title, self.html(f"{BASE}/"))
        with self.app.app_context():
            pending = document_revisions.retention_due(db.session, WEB_AUDITOR, today=TODAY)
            self.assertEqual([(due, ENDS_ON)], [(p.revision.id, p.ends_on) for p in pending])
            with self.assertRaises(PermissionDenied):
                document_revisions.retention_due(
                    db.session, Actor(3, "op", OPERATIVO, "web"), today=TODAY)

    def test_workflow_still_dates_the_obsolescence_and_withdrawal_obsoletes(self) -> None:
        doc_id, rev1 = self.obsolete()
        withdrawn = self.seed("WD-1", R.vigente, conservacion_meses=6)
        self.withdraw(withdrawn)
        with self.app.app_context():
            self.assertEqual(OBSOLETE_ON, db.session.get(DocumentRevision, rev1).obsolete_from)
            revision = DocumentRevision.query.filter_by(document_id=withdrawn).one()
            self.assertEqual((R.obsoleto, date(2026, 10, 5)), (revision.estado, revision.obsolete_from))
            # a withdrawn document's obsolete revisions can be disposed of when due
            self.assertEqual(date(2027, 4, 5),
                             document_revisions.retention_end(db.session, revision))


class VerifierProbesTestCase(OriginsBase):
    """Probes from the independent verification of T5, pinned as regression tests."""

    def rows(self) -> int:
        with self.app.app_context():
            return DisposicionRevision.query.count()

    def post_form(self, url: str, **data):
        values = {"metodo": "destruida", "fecha": "2025-02-01", "persona_id": str(self.eva),
                  "nota": "Triturado"} | data
        return self.client.post(url, data=values)

    def test_the_disposition_route_is_for_administrators_only_per_role(self) -> None:
        doc_id, rev1 = self.obsolete()
        url = self.rev_url(doc_id, rev1, "disposition")
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            self.login(ADMIN)
            self.assertEqual(200, self.client.get(url).status_code)
            for role in (AUDITOR, OPERATIVO):
                with self.subTest(role=role.name):
                    self.login(role)
                    for response in (self.client.get(url), self.post_form(url)):
                        self.assertEqual(302, response.status_code)
                    self.assertIn(DENIED, self.flashes())
                    self.assertEqual(0, self.rows())
            self.client.get("/logout")
            with self.client.session_transaction() as session:
                session.clear()
            for response in (self.client.get(url), self.post_form(url)):
                self.assertEqual(302, response.status_code)
                self.assertIn("/login", response.headers["Location"])
            self.assertEqual(0, self.rows())
            self.login(ADMIN)
            self.assertEqual(302, self.post_form(url).status_code)
            self.assertEqual(1, self.rows())

    def test_a_revision_of_another_document_or_a_missing_one_is_a_404_and_writes_nothing(self) -> None:
        _, rev1 = self.obsolete("DOC-1")
        other, _ = self.obsolete("DOC-2")
        self.login(ADMIN)
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            for url in (self.rev_url(other, rev1, "disposition"),
                        self.rev_url(other, 99999, "disposition")):
                with self.subTest(url=url):
                    self.assertEqual(404, self.client.get(url).status_code)
                    self.assertEqual(404, self.post_form(url).status_code)
                    self.assertEqual(0, self.rows())

    def test_the_end_of_retention_clamps_to_the_last_day_of_the_month(self) -> None:
        for obsolete_on, months, ends_on in ((date(2024, 1, 31), 1, date(2024, 2, 29)),
                                             (date(2024, 2, 29), 12, date(2025, 2, 28)),
                                             (date(2024, 12, 31), 2, date(2025, 2, 28))):
            with self.subTest(obsolete_on=obsolete_on, months=months):
                code = f"D-{obsolete_on:%Y%m%d}-{months}"
                _, rev1 = self.obsolete(code, months=months, obsolete_on=obsolete_on)
                with self.app.app_context():
                    revision = db.session.get(DocumentRevision, rev1)
                    self.assertEqual(ends_on, document_revisions.retention_end(db.session, revision))

    def test_a_revision_without_obsolete_from_keeps_the_screens_working(self) -> None:
        doc_id, rev1 = self.obsolete(months=12)
        revisions = DocumentRevision.__table__
        with self.app.app_context():
            db.session.execute(revisions.update().where(revisions.c.id == rev1)
                               .values(obsolete_from=None))
            db.session.commit()
            revision = db.session.get(DocumentRevision, rev1)
            self.assertIsNone(revision.obsolete_from)
            # the next revision took effect on OBSOLETE_ON: that day plus the months
            self.assertEqual(ENDS_ON, document_revisions.retention_end(db.session, revision))
            db.session.execute(revisions.update().where(
                revisions.c.document_id == doc_id, revisions.c.numero == 2)
                .values(effective_from=None))
            db.session.commit()
            db.session.expire_all()
            revision = db.session.get(DocumentRevision, rev1)
            self.assertIsNone(document_revisions.retention_end(db.session, revision))
            self.assertEqual([], document_revisions.retention_due(db.session, WEB_ADMIN, today=TODAY))
        self.login(ADMIN)
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            self.assertEqual(200, self.client.get(f"{BASE}/").status_code)
            self.assertEqual(200, self.client.get(self.detail(doc_id)).status_code)
        self.refused(rev1, "determinar")

    def test_issuer_and_note_are_html_escaped_on_every_page(self) -> None:
        issuer, note = "<img src=x onerror=1>", "<script>alert(1)</script>"
        doc_id, rev1 = self.obsolete()
        with self.app.app_context():
            documents.update(db.session, SYSTEM, doc_id,
                             {"origen_externo": True, "emisor_externo": issuer})
            db.session.commit()
        self.login(ADMIN)
        disposition_url = self.rev_url(doc_id, rev1, "disposition")
        with patch(TODAY_IN_ROUTES, return_value=TODAY):
            before = {url: self.html(url) for url in (f"{BASE}/", self.detail(doc_id),
                                                       disposition_url)}
            self.dispose(rev1, nota=note)
            after = {url: self.html(url) for url in (f"{BASE}/", self.detail(doc_id),
                                                      disposition_url)}
        escaped_issuer = "&lt;img src=x onerror=1&gt;"
        escaped_note = "&lt;script&gt;alert(1)&lt;/script&gt;"
        for pages in (before, after):
            for url, page in pages.items():
                with self.subTest(url=url):
                    self.assertNotIn(issuer, page)
                    self.assertNotIn(note, page)
        for url in (f"{BASE}/", self.detail(doc_id)):
            self.assertIn(escaped_issuer, before[url])
        self.assertIn(escaped_note, after[self.detail(doc_id)])

    def test_a_disposition_naming_an_inactive_person_is_refused(self) -> None:
        _, rev1 = self.obsolete()
        with self.app.app_context():
            db.session.execute(Person.__table__.update().where(
                Person.__table__.c.id == self.eva).values(activo=False))  # core: no audit guard
            db.session.commit()
        self.refused(rev1, "desactivada")


class McpDispositionTestCase(McpDbCase):
    async def test_documents_read_output_shows_origin_retention_and_dispositions(self) -> None:
        db.session.add(Person(nombre="Ana"))
        db.session.commit()
        system = Actor(None, "seed", ADMIN, "system", reason="Motivo de prueba")
        created = documents.create(db.session, system, {
            "title": "Norma", "code": "N-1", "category": "OTRO", "owner_id": 1, "author_id": 1,
            "content": "v1", "origen_externo": True, "emisor_externo": "AENOR",
            "conservacion_meses": 12})
        rev1 = document_revisions.in_preparation(db.session, system, created.id)
        # Seed by core inserts: the MCP output, not the workflow, is under test here.
        db.session.execute(DocumentRevision.__table__.update().where(
            DocumentRevision.__table__.c.id == rev1.id).values(
            estado="obsoleto", effective_from=date(2023, 1, 31), obsolete_from=OBSOLETE_ON))
        db.session.commit()
        db.session.expire_all()
        document_revisions.dispose(db.session, WEB_ADMIN, rev1.id, {
            "metodo": "archivada", "fecha": date(2025, 2, 1), "persona_id": 1, "nota": "Archivo"},
            today=TODAY)
        db.session.commit()

        got = await self.call(mcp_actor(AUDITOR), "qms_get",
                              {"module": "documentos", "id": created.id})
        record = got.structured_content
        self.assertEqual((True, "AENOR", 12),
                         (record["origen_externo"], record["emisor_externo"],
                          record["conservacion_meses"]))
        (obsolete,) = record["revisiones_obsoletas"]
        self.assertEqual((rev1.id, 1, "2024-01-31", "2025-01-31"),
                         (obsolete["id"], obsolete["numero"], obsolete["obsolete_from"],
                          obsolete["conservacion_hasta"]))
        self.assertEqual(("archivada", "2025-02-01", 1, "Archivo"),
                         tuple(obsolete["disposicion"][k] for k in
                               ("metodo", "fecha", "persona_id", "nota")))
        listed = await self.call(mcp_actor(ADMIN), "qms_list", {
            "module": "documentos", "filters": {"origen_externo": True}})
        self.assertEqual(1, listed.structured_content["total"])
        none = await self.call(mcp_actor(ADMIN), "qms_list", {
            "module": "documentos", "filters": {"origen_externo": False}})
        self.assertEqual(0, none.structured_content["total"])

        # Obsolete revisions are not for every role, as on the web.
        plain = await self.call(mcp_actor(OPERATIVO), "qms_get", {"module": "documentos",
                                                                  "id": created.id})
        self.assertTrue(plain.is_error)  # no revision in force: not visible to this role

    def seed_with_obsolete_and_in_force(self):
        db.session.add(Person(nombre="Ana"))
        db.session.commit()
        system = Actor(None, "seed", ADMIN, "system")
        created = documents.create(db.session, system, {
            "title": "Norma", "code": "N-2", "category": "OTRO", "owner_id": 1, "author_id": 1,
            "content": "v1", "conservacion_meses": 12})
        rev1 = document_revisions.in_preparation(db.session, system, created.id)
        # Seed by core inserts: the MCP output, not the workflow, is under test here.
        db.session.execute(DocumentRevision.__table__.update().where(
            DocumentRevision.__table__.c.id == rev1.id).values(
            estado="obsoleto", effective_from=date(2023, 1, 31), obsolete_from=OBSOLETE_ON))
        db.session.add(DocumentRevision(
            document_id=created.id, numero=2, estado=EstadoRevision.vigente, content="v2",
            author_id=1, effective_from=OBSOLETE_ON))
        db.session.commit()
        db.session.expire_all()
        return created

    async def test_obsolete_revisions_are_for_administrators_and_auditors_only(self) -> None:
        created = self.seed_with_obsolete_and_in_force()
        args = {"module": "documentos", "id": created.id}
        plain = await self.call(mcp_actor(OPERATIVO), "qms_get", args)
        self.assertFalse(plain.is_error)  # a revision is in force: the role reads the document
        self.assertEqual(2, plain.structured_content["effective_revision"]["numero"])
        self.assertNotIn("revisiones_obsoletas", plain.structured_content)
        audit = await self.call(mcp_actor(AUDITOR), "qms_get", args)
        self.assertEqual([1], [r["numero"] for r in audit.structured_content["revisiones_obsoletas"]])

    def test_the_document_extras_need_no_actor_and_treat_the_caller_as_unprivileged(self) -> None:
        from app.mcp_server.registry import MODULES

        created = self.seed_with_obsolete_and_in_force()
        extras = MODULES["documentos"].extras(db.session.get(Document, created.id))
        self.assertEqual(2, extras["effective_revision"]["numero"])
        self.assertNotIn("revisiones_obsoletas", extras)
