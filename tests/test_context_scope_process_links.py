"""Context issues, QMS scope and processes: the three gaps of clauses 4.1, 4.3 and 4.4 (T6).

D9 (4.1): a context issue stores the date it was superseded (set by the service, never typed)
and keeps an immutable history of each change of its relevance.
D10 (4.3): a scope version cites the processes and the documents it covers and lists its products
and services and its sites as structured lines; a new draft copies them and approved versions
keep them unchanged.
D11 (4.4): a process cites its documents and records the sequence (one process delivers its
outputs to another) besides the mutual interactions, and never feeds itself.

Every service test runs with the audit flush guard (``ServiceBase``); the screens and the MCP
tools are checked through their public interfaces.
"""

from __future__ import annotations

import re
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from test_context_issues import ISSUE, TODAY as ISSUE_TODAY
from test_context_screens import ISSUE_FORM, ContextScreensBase
from test_nonconformity_service import ServiceBase, errors
from test_process_role_screens import PROCESS_FORM, RegisterScreensBase
from test_qms_scope import CLI, SCOPE, TODAY, Helpers as ScopeHelpers
from test_scope_screens import SCOPE_FORM, ScopeScreensBase, applicability
from test_audit_screens import ADMIN, AUDITOR, OPERATIVO, SYSTEM

from app.extensions import db
from app.models import (CuestionContexto, Document, DocumentCategory, DocumentRevision,
                        EstadoRevision, HistorialPertinencia,
                        ProcesoOperacion, RoleEnum, User, alcance_documentos, alcance_lineas,
                        alcance_procesos, proceso_documentos, proceso_secuencia)
from app.services import context_issues, process_operations, qms_scope

PRODUCTS = [{"nombre": "Latas", "descripcion": "Latas de 3 piezas"}, {"nombre": "Tapas"}]
SITES = [{"nombre": "Planta de Burgos", "descripcion": "Producción"}]


def ValidationError():  # noqa: N802 - resolved lazily like the other service tests
    return errors().ValidationError


class IssueBase(ServiceBase):
    def insert(self, table, **values) -> int:
        result = db.session.execute(table.insert().values(**values))
        db.session.commit()
        return result.inserted_primary_key[0]

    def issue(self, **overrides) -> CuestionContexto:
        found = context_issues.issues.create(db.session, CLI, ISSUE | overrides,
                                             today=ISSUE_TODAY)
        db.session.commit()
        return found

    def edit(self, issue_id: int, data: dict, who=CLI, today=ISSUE_TODAY) -> CuestionContexto:
        found = context_issues.issues.update(db.session, who, issue_id, data, today=today)
        db.session.commit()
        return found

    def history(self, issue_id: int) -> list[HistorialPertinencia]:
        return context_issues.relevance_history(db.session, CLI, issue_id)


class SupersededDateTestCase(IssueBase):
    def test_the_service_sets_the_date_when_an_issue_is_superseded_and_clears_it(self) -> None:
        found = self.issue()
        self.assertIsNone(found.superada_en)
        self.assertEqual(ISSUE_TODAY, self.edit(found.id, {"estado": "superada"}).superada_en)
        later = date(2026, 11, 5)  # staying superseded keeps the first date
        self.assertEqual(ISSUE_TODAY, self.edit(
            found.id, {"notas": "Sigue sin aplicar"}, today=later).superada_en)
        self.assertIsNone(self.edit(found.id, {"estado": "vigente"}, today=later).superada_en)
        self.assertEqual(later, self.edit(found.id, {"estado": "superada"}, today=later).superada_en)
        row = self.audit_rows()[-1]
        self.assertEqual("2026-11-05", row.after["superada_en"])

    def test_an_issue_created_superseded_has_the_date_and_nobody_types_it(self) -> None:
        self.assertEqual(ISSUE_TODAY, self.issue(estado="superada").superada_en)
        found = self.issue(titulo="Otra")
        for data in ({"superada_en": date(2026, 1, 1)}, {"estado": "superada",
                                                         "superada_en": date(2026, 1, 1)}):
            with self.assertRaises(ValidationError()):
                context_issues.issues.update(db.session, CLI, found.id, data, today=ISSUE_TODAY)
            db.session.rollback()
        with self.assertRaises(ValidationError()):
            context_issues.issues.create(db.session, CLI, ISSUE | {"superada_en": ISSUE_TODAY},
                                         today=ISSUE_TODAY)
        db.session.rollback()

    def test_the_management_review_counts_an_issue_by_the_date_it_was_superseded(self) -> None:
        found = self.issue(titulo="Superada en octubre")
        self.edit(found.id, {"estado": "superada"})
        self.edit(found.id, {"notas": "Revisada de nuevo"})  # its last change is today, much later
        december = context_issues.changes(db.session, date(2026, 10, 1), date(2026, 10, 31))
        self.assertEqual([found.id], [issue.id for issue in december.superadas])
        later = context_issues.changes(db.session, date(2026, 11, 1), date(2027, 12, 31))
        self.assertEqual([], later.superadas)

    def test_an_issue_superseded_before_the_date_existed_falls_back_to_its_last_change(self) -> None:
        found = self.issue(titulo="Antigua")
        db.session.execute(CuestionContexto.__table__.update().where(
            CuestionContexto.id == found.id).values(estado="superada", superada_en=None))
        db.session.commit()
        wide = context_issues.changes(db.session, date(2000, 1, 1), date(2100, 1, 1))
        self.assertEqual([found.id], [issue.id for issue in wide.superadas])


    def legacy(self, **values) -> int:
        """An issue superseded before ``superada_en`` existed (a core UPDATE builds the row)."""
        found = self.issue(titulo="Antigua")
        db.session.execute(CuestionContexto.__table__.update().where(
            CuestionContexto.id == found.id).values(estado="superada", superada_en=None, **values))
        db.session.commit()
        return found.id

    def test_saving_an_unchanged_legacy_superseded_issue_stamps_no_date(self) -> None:
        issue_id = self.legacy()
        before = len(self.audit_rows())
        found = self.edit(issue_id, {"estado": "superada"}, today=date(2026, 12, 1))
        self.assertIsNone(found.superada_en)
        self.assertEqual(before, len(self.audit_rows()))  # not a change either
        # Another edit of the legacy issue that stays superseded keeps the fallback as well.
        self.assertIsNone(self.edit(issue_id, {"notas": "Revisada"}, today=date(2026, 12, 1))
                          .superada_en)
        # Becoming superseded again in a save does stamp the day.
        self.edit(issue_id, {"estado": "vigente"})
        self.assertEqual(date(2026, 12, 2), self.edit(
            issue_id, {"estado": "superada"}, today=date(2026, 12, 2)).superada_en)

    def test_an_issue_superseded_in_october_and_edited_in_november_counts_in_october_only(self) -> None:
        found = self.issue(titulo="Superada el 5 de octubre")
        self.edit(found.id, {"estado": "superada"}, today=date(2026, 10, 5))
        self.edit(found.id, {"notas": "Revisada de nuevo"}, today=date(2026, 11, 20))
        for desde, hasta, expected in (
                (date(2026, 10, 1), date(2026, 10, 31), [found.id]),
                (date(2026, 10, 5), date(2026, 10, 5), [found.id]),
                (date(2026, 11, 1), date(2026, 11, 30), []),
                (date(2026, 10, 6), date(2026, 12, 31), [])):
            with self.subTest(desde=desde, hasta=hasta):
                period = context_issues.changes(db.session, desde, hasta)
                self.assertEqual(expected, [issue.id for issue in period.superadas])


class RelevanceHistoryTestCase(IssueBase):
    def linked_actor(self):
        from app.services.actor import Actor

        user_id = self.insert(User.__table__, username="ana", password="x", role=RoleEnum.ADMINISTRADOR)
        person = self.insert(__import__("app.models", fromlist=["Person"]).Person.__table__,
                             nombre="Ana Pérez", activo=True, user_id=user_id)
        return Actor(user_id=user_id, label="ana", role=RoleEnum.ADMINISTRADOR, channel="web",
                     reason="Motivo de prueba"), person

    def test_each_change_of_the_relevance_is_kept_with_its_date_person_and_values(self) -> None:
        who, person = self.linked_actor()
        found = self.issue()
        self.assertEqual([], self.history(found.id))  # creating it is not a change
        self.edit(found.id, {"pertinente": False, "justificacion_pertinencia": "No afecta"},
                  who=who)
        self.edit(found.id, {"justificacion_pertinencia": "No afecta a la planta"},
                  who=CLI, today=date(2026, 11, 2))
        self.edit(found.id, {"pertinente": True})
        newest, middle, oldest = self.history(found.id)  # the newest first
        self.assertEqual((ISSUE_TODAY, person, "ana", True, False, None, "No afecta"),
                         (oldest.fecha, oldest.persona_id, oldest.autor,
                          oldest.pertinente_anterior, oldest.pertinente_nueva,
                          oldest.justificacion_anterior, oldest.justificacion_nueva))
        self.assertEqual((date(2026, 11, 2), None, "cli", False, False, "No afecta",
                          "No afecta a la planta"),
                         (middle.fecha, middle.persona_id, middle.autor,
                          middle.pertinente_anterior, middle.pertinente_nueva,
                          middle.justificacion_anterior, middle.justificacion_nueva))
        self.assertEqual((False, True), (newest.pertinente_anterior, newest.pertinente_nueva))
        row = [r for r in self.audit_rows() if r.entity_type == "historial_pertinencia"][0]
        self.assertEqual("create", row.action)

    def test_an_edit_that_leaves_the_relevance_alone_adds_nothing(self) -> None:
        found = self.issue()
        self.edit(found.id, {"titulo": "Otro título", "notas": "x"})
        self.edit(found.id, {"pertinente": True})  # no change at all
        self.assertEqual([], self.history(found.id))

    def test_a_refused_edit_keeps_no_history(self) -> None:
        found = self.issue()
        with self.assertRaises(ValidationError()):
            context_issues.issues.update(db.session, CLI, found.id, {"pertinente": False},
                                         today=ISSUE_TODAY)  # justification missing
        db.session.rollback()
        self.assertEqual([], self.history(found.id))

    def test_the_history_never_changes_and_goes_with_a_deleted_issue(self) -> None:
        found = self.issue()
        self.edit(found.id, {"pertinente": False, "justificacion_pertinencia": "No afecta"})
        (entry,) = self.history(found.id)
        db.session.info[self.audit._SUSPEND_GUARD] = True  # the model's own guard answers
        entry.autor = "otro"
        with self.assertRaises(ValueError):
            db.session.flush()
        db.session.rollback()
        db.session.delete(db.session.get(HistorialPertinencia, entry.id))
        with self.assertRaises(ValueError):
            db.session.flush()
        db.session.rollback()
        db.session.info.pop(self.audit._SUSPEND_GUARD)
        context_issues.issues.delete(db.session, CLI, found.id)
        db.session.commit()
        self.assertEqual(0, db.session.query(HistorialPertinencia).count())
        deleted = [r for r in self.audit_rows() if r.action == "delete"
                   and r.entity_type == "cuestiones_contexto"][0]
        self.assertEqual(1, len(deleted.before["historial_pertinencia"]))


class ScopeBase(ScopeHelpers, ServiceBase):
    def process(self, name: str = "Compras") -> int:
        return self.insert(ProcesoOperacion.__table__, proceso=name)

    def document(self, code: str = "PR-01") -> int:
        return self.insert(Document.__table__, title=f"Documento {code}", code=code,
                           category=DocumentCategory.OTRO)

    def full(self, **overrides) -> dict:
        return SCOPE | {"procesos": [self.process()], "documentos": [self.document()],
                        "lineas_productos_servicios": PRODUCTS, "lineas_centros": SITES} | overrides


class ScopeLinksTestCase(ScopeBase):
    def test_a_draft_cites_processes_documents_and_structured_lines(self) -> None:
        data = self.full()
        found = self.draft(data=data)
        self.assertEqual((data["procesos"], data["documentos"]),
                         (found.proceso_ids, found.documento_ids))
        self.assertEqual({"lineas_productos_servicios": [
            {"nombre": "Latas", "descripcion": "Latas de 3 piezas"},
            {"nombre": "Tapas", "descripcion": None}],
            "lineas_centros": [{"nombre": "Planta de Burgos", "descripcion": "Producción"}]},
            qms_scope.lines_of(db.session, found.id))
        after = self.rows()[-1].after
        self.assertEqual(data["procesos"], after["procesos"])
        self.assertEqual(data["documentos"], after["documentos"])
        self.assertEqual(["Latas", "Tapas"],
                         [line["nombre"] for line in after["lineas_productos_servicios"]])
        # The free text stays as it was written.
        self.assertEqual(SCOPE["productos_servicios"], found.productos_servicios)

    def test_a_draft_edit_replaces_links_and_lines_and_a_no_op_writes_nothing(self) -> None:
        found = self.draft(data=self.full())
        before = len(self.rows())
        self.edit(found.id, {"procesos": found.proceso_ids,
                             "lineas_centros": [{"nombre": "Planta de Burgos",
                                                 "descripcion": "Producción"}]})
        self.assertEqual(before, len(self.rows()))
        other = self.process("Ventas")
        self.edit(found.id, {"procesos": [other], "documentos": [],
                             "lineas_productos_servicios": [{"nombre": "Latas"}]})
        db.session.refresh(found)
        self.assertEqual(([other], []), (found.proceso_ids, found.documento_ids))
        self.assertEqual([{"nombre": "Latas", "descripcion": None}],
                         qms_scope.lines_of(db.session, found.id)["lineas_productos_servicios"])
        row = self.rows()[-1]
        self.assertEqual([other], row.after["procesos"])

    def test_a_new_draft_copies_the_links_and_lines_of_the_current_version(self) -> None:
        admin, _ = self.admin()
        first = self.draft(data=self.full())
        self.approve(first.id, admin)
        second = self.draft(data={"declaracion": "Nueva declaración"})
        self.assertEqual((first.proceso_ids, first.documento_ids),
                         (second.proceso_ids, second.documento_ids))
        self.assertEqual(qms_scope.lines_of(db.session, first.id),
                         qms_scope.lines_of(db.session, second.id))

    def test_an_approved_version_keeps_its_links_and_lines(self) -> None:
        admin, _ = self.admin()
        first = self.draft(data=self.full())
        self.approve(first.id, admin)
        for data in ({"procesos": []}, {"documentos": []}, {"lineas_centros": []}):
            message = self.refused(errors().ValidationError, qms_scope.update_draft, CLI,
                                   first.id, data)
            self.assertEqual(qms_scope.IMMUTABLE, message)
        second = self.draft(data={"declaracion": "Otra"})
        self.edit(second.id, {"procesos": [], "lineas_productos_servicios": []})
        self.approve(second.id, admin, today=date(2026, 11, 1))
        db.session.refresh(first)
        self.assertEqual(1, len(first.proceso_ids))  # the obsolete version is untouched
        self.assertEqual(2, len(qms_scope.lines_of(db.session, first.id)["lineas_productos_servicios"]))

    def test_unknown_ids_and_bad_lines_are_refused_with_nothing_written(self) -> None:
        found = self.draft(data=self.full())
        for data, message in (
                ({"procesos": [9999]}, qms_scope.UNKNOWN_PROCESSES.format(ids="9999")),
                ({"documentos": [9999]}, qms_scope.UNKNOWN_DOCUMENTS.format(ids="9999")),
                ({"procesos": "1"}, qms_scope.PROCESS_IDS),
                ({"documentos": [True]}, qms_scope.DOCUMENT_IDS),
                ({"lineas_centros": "Planta"}, qms_scope.LINES_NOT_A_LIST.format(
                    key="lineas_centros")),
                ({"lineas_centros": ["Planta"]}, qms_scope.LINE_NOT_AN_OBJECT.format(
                    key="lineas_centros")),
                ({"lineas_centros": [{"nombre": "  "}]}, qms_scope.LINE_NAME_REQUIRED.format(
                    key="lineas_centros")),
                ({"lineas_centros": [{"nombre": "A", "otro": 1}]}, qms_scope.LINE_NOT_AN_OBJECT.format(
                    key="lineas_centros")),
                ({"lineas_productos_servicios": [{"nombre": "Latas"}, {"nombre": " latas "}]},
                 qms_scope.DUPLICATE_LINE.format(key="lineas_productos_servicios", name="latas")),
        ):
            with self.subTest(data=data):
                self.assertEqual(message, self.refused(
                    errors().ValidationError, qms_scope.update_draft, CLI, found.id, data))
        self.assertEqual(2, len(qms_scope.lines_of(db.session, found.id)["lineas_productos_servicios"]))

    def test_a_line_name_cannot_contain_the_separator_of_the_web_box(self) -> None:
        found = self.draft(data=self.full())
        for key in ("lineas_productos_servicios", "lineas_centros"):
            with self.subTest(key=key):
                self.assertEqual(qms_scope.LINE_NAME_SEPARATOR.format(key=key), self.refused(
                    errors().ValidationError, qms_scope.update_draft, CLI, found.id,
                    {key: [{"nombre": "Latas | tapas"}]}))
        self.assertEqual(2, len(qms_scope.lines_of(db.session, found.id)[
            "lineas_productos_servicios"]))
        # A description may keep the separator: the web box splits on the first one only.
        self.edit(found.id, {"lineas_centros": [
            {"nombre": "Planta", "descripcion": "Naves A | B"}]})
        self.assertEqual([{"nombre": "Planta", "descripcion": "Naves A | B"}],
                         qms_scope.lines_of(db.session, found.id)["lineas_centros"])

    def test_a_line_name_or_description_cannot_contain_a_line_break(self) -> None:
        # The web box writes one row per line and reads it back by lines.
        found = self.draft(data=self.full())
        for key in ("lineas_productos_servicios", "lineas_centros"):
            for line in ({"nombre": "Latas\ntapas"}, {"nombre": "Latas\rtapas"},
                         {"nombre": "Latas", "descripcion": "Una\nDos"},
                         {"nombre": "Latas", "descripcion": "Una\r\nDos"}):
                with self.subTest(key=key, line=line):
                    self.assertEqual(qms_scope.LINE_BREAK.format(key=key), self.refused(
                        errors().ValidationError, qms_scope.update_draft, CLI, found.id,
                        {key: [line]}))
        self.assertEqual(2, len(qms_scope.lines_of(db.session, found.id)[
            "lineas_productos_servicios"]))

    def test_line_limits_names_of_200_pass_and_201_fail_and_100_lines_pass_and_101_fail(self) -> None:
        found = self.draft(data=self.full())
        key, other = "lineas_productos_servicios", "lineas_centros"
        name = "x" * 200
        self.edit(found.id, {key: [{"nombre": name}], other: [{"nombre": name}]})
        self.assertEqual(name, qms_scope.lines_of(db.session, found.id)[key][0]["nombre"])
        self.assertEqual(qms_scope.LINE_TOO_LONG.format(key=key, max=200), self.refused(
            errors().ValidationError, qms_scope.update_draft, CLI, found.id,
            {key: [{"nombre": "x" * 201}]}))
        many = [{"nombre": f"Línea {n}"} for n in range(100)]
        self.edit(found.id, {key: many})
        self.assertEqual(100, len(qms_scope.lines_of(db.session, found.id)[key]))
        self.assertEqual(qms_scope.TOO_MANY_LINES.format(key=key, max=100), self.refused(
            errors().ValidationError, qms_scope.update_draft, CLI, found.id,
            {key: many + [{"nombre": "Una más"}]}))
        self.assertEqual(100, len(qms_scope.lines_of(db.session, found.id)[key]))
        # The same name is allowed in the other list.
        self.edit(found.id, {key: [{"nombre": "Común"}], other: [{"nombre": "Común"}]})
        lines = qms_scope.lines_of(db.session, found.id)
        self.assertEqual(["Común"], [line["nombre"] for line in lines[key]])
        self.assertEqual(["Común"], [line["nombre"] for line in lines[other]])

    def test_deleting_a_draft_removes_its_links_and_lines_and_keeps_them_in_the_audit(self) -> None:
        found = self.draft(data=self.full())
        qms_scope.delete_draft(db.session, CLI, found.id)
        db.session.commit()
        for table in (alcance_procesos, alcance_documentos, alcance_lineas):
            self.assertEqual(0, db.session.execute(table.select()).fetchall().__len__())
        deleted = self.rows()[-1]
        self.assertEqual("delete", deleted.action)
        self.assertEqual(2, len(deleted.before["lineas_productos_servicios"]))
        self.assertEqual(1, len(deleted.before["procesos"]))

    def test_a_process_cited_by_a_scope_version_cannot_be_deleted(self) -> None:
        data = self.full()
        self.draft(data=data)
        message = self.refused(errors().Conflict, process_operations.delete, CLI,
                               data["procesos"][0])
        self.assertEqual(process_operations.CITED_BY_SCOPES, message)
        self.assertIn("alcance", message)


class ProcessBase(ServiceBase):
    def process(self, name: str = "Compras", **values) -> ProcesoOperacion:
        found = process_operations.create(db.session, CLI, {"proceso": name} | values)
        db.session.commit()
        return found

    def update(self, process_id: int, data: dict) -> ProcesoOperacion:
        found = process_operations.update(db.session, CLI, process_id, data)
        db.session.commit()
        return found

    def document(self, code: str = "PR-01") -> int:
        result = db.session.execute(Document.__table__.insert().values(
            title=f"Documento {code}", code=code, category=DocumentCategory.OTRO))
        db.session.commit()
        return result.inserted_primary_key[0]

    def rows(self) -> list:
        return [row for row in self.audit_rows() if row.entity_type == "procesos_operacion"]

    def refused(self, error, call, *args, **kwargs) -> str:
        """Run ``call``, expect ``error`` and roll back; returns the message."""
        with self.assertRaises(error) as caught:
            call(db.session, *args, **kwargs)
        db.session.rollback()
        return caught.exception.message


class ProcessLinksTestCase(ProcessBase):
    def test_a_process_cites_documents_and_the_audit_row_carries_them(self) -> None:
        first, second = self.document("PR-01"), self.document("PR-02")
        found = self.process(documentos=[second, first])
        self.assertEqual([first, second], found.documento_ids)
        self.assertEqual([first, second], self.rows()[-1].after["documentos"])
        self.update(found.id_proceso, {"documentos": [first]})
        db.session.refresh(found)
        self.assertEqual([first], found.documento_ids)
        self.update(found.id_proceso, {"documentos": []})
        self.assertEqual([], found.documento_ids)
        self.assertEqual([], process_operations.get(db.session, CLI, found.id_proceso).documento_ids)

    def test_the_sequence_is_directed_and_seen_from_both_ends(self) -> None:
        a, b, c = (self.process(name) for name in ("Compras", "Producción", "Entrega"))
        self.update(b.id_proceso, {"anteriores": [a.id_proceso], "siguientes": [c.id_proceso]})
        self.assertEqual(([a.id_proceso], [c.id_proceso]),
                         process_operations.sequence_ids(db.session, b.id_proceso))
        self.assertEqual(([], [b.id_proceso]),
                         process_operations.sequence_ids(db.session, a.id_proceso))
        self.assertEqual(([b.id_proceso], []),
                         process_operations.sequence_ids(db.session, c.id_proceso))
        before, after = process_operations.sequence(db.session, CLI, b.id_proceso)
        self.assertEqual(([a.id_proceso], [c.id_proceso]),
                         ([p.id_proceso for p in before], [p.id_proceso for p in after]))
        row = self.rows()[-1]
        self.assertEqual(([a.id_proceso], [c.id_proceso]),
                         (row.after["anteriores"], row.after["siguientes"]))
        # Replacing one side leaves the other alone.
        self.update(b.id_proceso, {"siguientes": []})
        self.assertEqual(([a.id_proceso], []),
                         process_operations.sequence_ids(db.session, b.id_proceso))
        # Both directions between two processes are allowed (a feedback loop).
        self.update(a.id_proceso, {"anteriores": [b.id_proceso]})
        self.assertEqual(([b.id_proceso], [b.id_proceso]),
                         process_operations.sequence_ids(db.session, a.id_proceso))

    def test_a_process_never_feeds_itself_and_unknown_ids_are_refused(self) -> None:
        a = self.process()
        for key in ("anteriores", "siguientes"):
            self.assertEqual(process_operations.FEEDS_ITSELF, self.refused(
                errors().ValidationError, process_operations.update, CLI, a.id_proceso,
                {key: [a.id_proceso]}))
            self.assertIn("Procesos desconocidos", self.refused(
                errors().ValidationError, process_operations.update, CLI, a.id_proceso,
                {key: [999]}))
        self.assertEqual(process_operations.DOCUMENT_IDS, self.refused(
            errors().ValidationError, process_operations.update, CLI, a.id_proceso,
            {"documentos": "PR-01"}))
        self.assertIn("Documentos desconocidos", self.refused(
            errors().ValidationError, process_operations.update, CLI, a.id_proceso,
            {"documentos": [999]}))

    def test_the_mutual_interactions_work_as_before(self) -> None:
        a, b = self.process("Compras"), self.process("Ventas")
        self.update(a.id_proceso, {"relacionados": [b.id_proceso], "entradas": "Pedidos"})
        self.assertEqual([b.id_proceso], process_operations.related_ids(db.session, a.id_proceso))
        self.assertEqual([a.id_proceso], process_operations.related_ids(db.session, b.id_proceso))
        self.assertEqual(([], []), process_operations.sequence_ids(db.session, a.id_proceso))
        self.assertEqual(process_operations.RELATED_ITSELF, self.refused(
            errors().ValidationError, process_operations.update, CLI, a.id_proceso,
            {"relacionados": [a.id_proceso]}))
        self.assertEqual([b.id_proceso], self.rows()[-1].after["relacionados"])
        self.assertNotIn("siguientes", self.rows()[-1].after)  # an update row keeps changes only

    def test_a_process_with_documents_or_a_sequence_cannot_be_deleted(self) -> None:
        a, b = self.process("Compras"), self.process("Ventas")
        c = self.process("Entrega", documentos=[self.document()])
        self.update(a.id_proceso, {"siguientes": [b.id_proceso]})
        for process, message in ((a, process_operations.HAS_SEQUENCE),
                                 (b, process_operations.HAS_SEQUENCE),
                                 (c, process_operations.HAS_DOCUMENTS)):
            with self.subTest(process=process.proceso):
                self.assertEqual(message, self.refused(
                    errors().Conflict, process_operations.delete, CLI, process.id_proceso))
        self.update(a.id_proceso, {"siguientes": []})
        self.update(c.id_proceso, {"documentos": []})
        for process in (a, b, c):
            process_operations.delete(db.session, CLI, process.id_proceso)
        db.session.commit()
        self.assertEqual(0, db.session.query(ProcesoOperacion).count())
        self.assertEqual(0, len(db.session.execute(proceso_secuencia.select()).fetchall()))
        self.assertEqual(0, len(db.session.execute(proceso_documentos.select()).fetchall()))


class ScopeScreensTestCase(ScopeScreensBase):
    def setUp(self) -> None:
        super().setUp()
        with self.app.app_context():
            self.proc = process_operations.create(db.session, SYSTEM, {"proceso": "Compras"}).id_proceso
            self.doc = db.session.execute(Document.__table__.insert().values(
                title="Procedimiento de compras", code="PR-07",
                category=DocumentCategory.OTRO)).inserted_primary_key[0]
            db.session.commit()

    def edit_data(self, **extra) -> dict:
        return (SCOPE_FORM | applicability() | {
            "procesos": [str(self.proc)], "documentos": [str(self.doc)],
            "lineas_productos_servicios": "Latas | Latas de 3 piezas\nTapas",
            "lineas_centros": "Planta de Burgos"} | extra)

    def test_the_draft_form_saves_links_and_lines_and_the_pages_show_them(self) -> None:
        self.login(ADMIN)
        draft = self.scope_draft()
        form = self.html(f"/alcance/{draft}/editar")
        for name in ("procesos", "documentos", "lineas_productos_servicios", "lineas_centros"):
            self.assertIn(f'name="{name}"', form)
        self.post(f"/alcance/{draft}/editar", self.edit_data(), f"/alcance/{draft}")
        with self.app.app_context():
            found = db.session.get(__import__("app.models", fromlist=["AlcanceSGC"]).AlcanceSGC, draft)
            self.assertEqual(([self.proc], [self.doc]), (found.proceso_ids, found.documento_ids))
            self.assertEqual([{"nombre": "Latas", "descripcion": "Latas de 3 piezas"},
                              {"nombre": "Tapas", "descripcion": None}],
                             qms_scope.lines_of(db.session, draft)["lineas_productos_servicios"])
        page = self.html(f"/alcance/{draft}")
        for text in ("Compras", "PR-07", "Latas de 3 piezas", "Tapas", "Planta de Burgos"):
            self.assertIn(text, page)
        self.assertIn(f'href="/procesos/{self.proc}"', page)
        # The form shows what is stored, in the same notation.
        again = self.html(f"/alcance/{draft}/editar")
        self.assertIn("Latas | Latas de 3 piezas", again)
        self.assertRegex(again, rf'<option[^>]*selected[^>]*value="{self.proc}"')

    def test_a_refused_line_shows_the_form_again_with_the_input(self) -> None:
        self.login(ADMIN)
        draft = self.scope_draft()
        html = self.rerendered(f"/alcance/{draft}/editar", self.edit_data(
            lineas_productos_servicios="Latas\nlatas"))
        self.assertIn("Latas", html)
        self.assertIn("está repetida", html)  # the flashed reason, with the typed lines kept

    def test_the_history_and_the_pdf_show_them(self) -> None:
        self.login(ADMIN)
        draft = self.scope_draft()
        self.post(f"/alcance/{draft}/editar", self.edit_data(), f"/alcance/{draft}")
        history = self.html("/alcance/historial")
        self.assertRegex(history, rf'<tr id="fila-{draft}".*?Procesos|Procesos')
        pdf = self.pdf_html(f"/alcance/{draft}/pdf", "app.routes.scope_routes")
        for text in ("Compras", "PR-07", "Latas de 3 piezas", "Planta de Burgos"):
            self.assertIn(text, pdf)

    def test_a_new_draft_from_the_current_version_keeps_the_links(self) -> None:
        self.login(ADMIN)
        draft = self.scope_draft()
        self.post(f"/alcance/{draft}/editar", self.edit_data(), f"/alcance/{draft}")
        self.post(f"/alcance/{draft}/aprobar", None, "/alcance/")
        self.post("/alcance/nuevo", SCOPE_FORM | {"declaracion": "Nueva"})
        with self.app.app_context():
            second = qms_scope.draft(db.session, SYSTEM)
            self.assertEqual(([self.proc], [self.doc]), (second.proceso_ids, second.documento_ids))
        self.assertIn("Tapas", self.html(f"/alcance/{second.id}"))

    def test_an_auditor_edits_a_draft_and_an_operativo_only_reads(self) -> None:
        draft = self.scope_draft()
        self.login(AUDITOR)
        self.post(f"/alcance/{draft}/editar", self.edit_data(), f"/alcance/{draft}")
        self.login(OPERATIVO)
        self.assertEqual(302, self.client.post(f"/alcance/{draft}/editar",
                                               data=self.edit_data()).status_code)
        self.assertIn("Tapas", self.html(f"/alcance/{draft}"))


class IssueScreensTestCase(ContextScreensBase):
    def test_the_issue_page_shows_the_superseded_date_and_the_relevance_history(self) -> None:
        self.login(ADMIN)
        issue_id = self.issue()
        page = self.html(f"/contexto/{issue_id}")
        self.assertIn("Historial de la pertinencia", page)
        self.assertIn("Sin cambios de pertinencia", page)
        self.post(f"/contexto/{issue_id}/editar", ISSUE_FORM | {
            "pertinente": "0", "justificacion_pertinencia": "Ya no nos afecta",
            "estado": "superada"}, f"/contexto/{issue_id}")
        page = self.html(f"/contexto/{issue_id}")
        self.assertIn("Ya no nos afecta", page)
        self.assertIn("Superada el", page)
        self.assertIn("23/10/2026", page)  # the pinned local day (TODAY of ContextScreensBase)
        self.assertRegex(page, r"Sí.{0,80}No|Sí</td>")
        self.login(OPERATIVO)
        self.assertIn("Ya no nos afecta", self.html(f"/contexto/{issue_id}"))

    def test_the_edit_form_has_no_field_for_the_superseded_date(self) -> None:
        self.login(ADMIN)
        issue_id = self.issue()
        self.assertNotIn("superada_en", self.html(f"/contexto/{issue_id}/editar"))


class ProcessScreensTestCase(RegisterScreensBase):
    def test_the_page_shows_documents_and_the_previous_and_next_processes(self) -> None:
        self.login(ADMIN)
        before, middle, after = (self.process(name) for name in ("Compras", "Producción", "Entrega"))
        with self.app.app_context():
            document = db.session.execute(Document.__table__.insert().values(
                title="Plan de control", code="PC-01", category=DocumentCategory.OTRO)
            ).inserted_primary_key[0]
            db.session.commit()
        data = PROCESS_FORM | {"documentos": [str(document)], "anteriores": [str(before)],
                               "siguientes": [str(after)], "relacionados": []}
        form = self.html(f"/procesos/{middle}/editar")
        for name in ("documentos", "anteriores", "siguientes"):
            self.assertIn(f'name="{name}"', form)
        self.post(f"/procesos/{middle}/editar", data, f"/procesos/{middle}")
        page = self.html(f"/procesos/{middle}")
        self.assertIn("Procesos anteriores", page)
        self.assertIn("Procesos siguientes", page)
        self.assertIn("Procesos relacionados", page)
        self.assertIn(f'href="/procesos/{before}"', page)
        self.assertIn(f'href="/procesos/{after}"', page)
        self.assertIn("PC-01", page)
        self.assertIn(f'href="/documents/{document}"', page)
        # Seen from the other side.
        self.assertIn("Producción", self.html(f"/procesos/{before}"))
        # No delete is offered while the process has a sequence or documents.
        self.assertNotIn(f"/procesos/{middle}/eliminar", page)
        self.assertNotIn(f"/procesos/{before}/eliminar", self.html(f"/procesos/{before}"))

    def test_a_process_feeding_itself_is_refused_on_the_form(self) -> None:
        self.login(ADMIN)
        own = self.process("Compras")
        form = self.html(f"/procesos/{own}/editar")
        # The pickers leave out the process itself.
        for name in ("anteriores", "siguientes"):
            self.assertNotRegex(re.search(rf'<select[^>]*name="{name}".*?</select>', form, re.S).group(0),
                                rf'value="{own}"')
        for key in ("anteriores", "siguientes"):
            with self.subTest(key=key):
                html = self.rerendered(f"/procesos/{own}/editar", PROCESS_FORM | {
                    key: [str(own)], "relacionados": []})
                self.assertIn('name="proceso"', html)  # the form again, with the input
        with self.app.app_context():
            self.assertEqual(([], []), process_operations.sequence_ids(db.session, own))

    def test_the_sequence_between_two_processes_may_run_both_ways_on_the_form(self) -> None:
        self.login(ADMIN)
        a, b = self.process("Compras"), self.process("Producción")
        self.post(f"/procesos/{a}/editar", PROCESS_FORM | {
            "proceso": "Compras", "siguientes": [str(b)], "anteriores": [str(b)],
            "relacionados": []}, f"/procesos/{a}")
        with self.app.app_context():
            self.assertEqual(([b], [b]), process_operations.sequence_ids(db.session, a))
            self.assertEqual(([a], [a]), process_operations.sequence_ids(db.session, b))

    def test_an_operativo_cannot_edit_a_process_and_its_draft_document_links_stay(self) -> None:
        # Writing a process needs an administrator or an auditor, and both read drafts, so a
        # reader of the page who cannot see a cited draft document can never save over it.
        self.login(ADMIN)
        with self.app.app_context():
            draft = db.session.execute(Document.__table__.insert().values(
                title="Borrador", code="BR-09", category=DocumentCategory.OTRO)
            ).inserted_primary_key[0]
            db.session.commit()
        process = self.process("Compras", documentos=[draft])
        self.login(OPERATIVO)
        self.denied("post", f"/procesos/{process}/editar")
        self.assertNotIn("BR-09", self.html(f"/procesos/{process}"))  # not shown to them
        with self.app.app_context():
            self.assertEqual([draft], process_operations.get(
                db.session, SYSTEM, process).documento_ids)
        self.login(AUDITOR)  # an auditor sees the draft and saves it back untouched
        self.post(f"/procesos/{process}/editar", PROCESS_FORM | {
            "proceso": "Compras", "relacionados": [], "documentos": [str(draft)]},
            f"/procesos/{process}")
        with self.app.app_context():
            self.assertEqual([draft], process_operations.get(
                db.session, SYSTEM, process).documento_ids)


class McpLinksTestCase(McpDbCase):
    def documents(self) -> tuple[int, int]:
        """A document in force and a draft (no revision), by id."""
        draft = db.session.execute(Document.__table__.insert().values(
            title="Borrador", code="BR-01", category=DocumentCategory.OTRO)).inserted_primary_key[0]
        in_force = db.session.execute(Document.__table__.insert().values(
            title="Vigente", code="VG-01", category=DocumentCategory.OTRO)).inserted_primary_key[0]
        db.session.execute(DocumentRevision.__table__.insert().values(
            document_id=in_force, numero=1, content="c", estado=EstadoRevision.vigente,
            effective_from=date(2026, 1, 1)))
        db.session.commit()
        return in_force, draft

    async def test_process_and_scope_list_only_the_documents_the_caller_may_read(self) -> None:
        in_force, draft = self.documents()
        process = process_operations.create(db.session, CLI, {
            "proceso": "Compras", "documentos": [in_force, draft]}).id_proceso
        scope = qms_scope.new_draft(db.session, CLI, SCOPE | {
            "documentos": [in_force, draft]}).id
        db.session.commit()
        for module, record in (("procesos", process), ("alcances_sgc", scope)):
            for role, expected in ((OPERATIVO, [in_force]), (AUDITOR, [in_force, draft]),
                                   (ADMIN, [in_force, draft])):
                with self.subTest(module=module, role=role):
                    result = await self.call(mcp_actor(role), "qms_get",
                                             {"module": module, "id": record})
                    self.assertFalse(result.is_error, result.content)
                    self.assertEqual(sorted(expected), sorted(result.structured_content["documentos"]))

    async def test_a_line_with_a_line_break_is_refused_through_the_tools(self) -> None:
        created = await self.call(mcp_actor(ADMIN), "qms_create", {
            "module": "alcances_sgc", "data": SCOPE})
        self.assertFalse(created.is_error, created.content)
        refused = await self.call(mcp_actor(ADMIN), "qms_update", {
            "module": "alcances_sgc", "id": created.structured_content["id"],
            "data": {"lineas_centros": [{"nombre": "Planta", "descripcion": "Una\nDos"}]}})
        self.assertTrue(refused.is_error)
        self.assertIn(qms_scope.LINE_BREAK.format(key="lineas_centros"), str(refused.content))
