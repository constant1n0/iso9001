"""The scope catalogue in the ISO 9001:2026 numbering (pending item 8, spec S9).

6.1 is 6.1.1, 6.1.2 and 6.1.3, and 10.3 is part of 10.1 «Mejora continua». Versions
stored with the 2015 codes are never rewritten: they show and export the rows they
stored, a new draft inherits from them by the A22 mapping, and a draft that still
stores 2015 codes is converted by its first write of the applicability (A23). Rows
of the 2015 versions are inserted directly, because the service no longer writes
those codes. The screen labels that cited 2015-only numbers are checked at the end.
"""

from __future__ import annotations

import re
import unittest
from datetime import date

from mcp_support import ADMIN, AUDITOR, OPERATIVO, McpDbCase, mcp_actor
from sqlalchemy import func, select
from test_management_review_screens import BASE as REVIEW_BASE
from test_management_review_screens import ROUTES as REVIEW_ROUTES
from test_management_review_screens import ReviewScreensBase
from test_customer_orders import OrderCase
from test_nonconformity_service import ServiceBase, actor, errors
from test_qms_scope import CLI, SCOPE, Helpers
from test_scope_reports import ScopePdfBase
from test_scope_screens import SCOPE as SCOPE_URL
from test_scope_screens import NO_DESIGN, SCOPE_FORM, ScopeScreensBase, applicability

from app.extensions import db
from app.models import AlcanceSGC, EstadoAlcance, Person, RoleEnum, User, aplicabilidad_alcance
from app.services import qms_scope
from app.services.actor import Actor

TODAY = date(2026, 10, 22)
RISKS_NOT = "No gestionamos riesgos por separado."
KAIZEN = "No tenemos programa de mejora."
LEGACY_CODES = [code for code, _ in qms_scope.LEGACY_CATALOGUE]
NEW_CODES = [code for code, _ in qms_scope.CATALOGUE]
SPLIT = ("6.1.1", "6.1.2", "6.1.3")


def legacy_rows(excluded: dict[str, str] | None = None) -> list[dict]:
    """Rows as a version stored under the 2015 numbering: all apply except ``excluded``."""
    excluded = excluded or {}
    return [{"apartado": code, "aplica": code not in excluded,
             "justificacion": excluded.get(code)} for code in LEGACY_CODES]


def store_legacy(scope_id: int, excluded: dict[str, str] | None = None) -> None:
    """Replace the rows of a version by 2015-coded ones (core statements, no service)."""
    table = aplicabilidad_alcance
    db.session.execute(table.delete().where(table.c.alcance_id == scope_id))
    db.session.execute(table.insert(), [{"alcance_id": scope_id, **row}
                                        for row in legacy_rows(excluded)])
    db.session.commit()


class CatalogueTestCase(unittest.TestCase):
    def test_the_catalogue_uses_the_2026_numbering(self) -> None:
        titles = dict(qms_scope.catalogue())
        self.assertEqual(39, len(titles))
        self.assertEqual(
            ["6.1.1", "6.1.2", "6.1.3"], [code for code in titles if code.startswith("6.1")])
        self.assertEqual("Determinación de riesgos y oportunidades", titles["6.1.1"])
        self.assertEqual("Acciones para abordar los riesgos", titles["6.1.2"])
        self.assertEqual("Acciones para abordar las oportunidades", titles["6.1.3"])
        self.assertEqual("Mejora continua", titles["10.1"])
        self.assertEqual(["10.1", "10.2"], [code for code in titles if code.startswith("10.")])
        self.assertNotIn("6.1", titles)
        self.assertNotIn("10.3", titles)

    def test_the_titles_follow_the_official_une_2026_index(self) -> None:
        titles = dict(qms_scope.catalogue())
        self.assertEqual("Sistema de gestión de la calidad", titles["4.4"])
        self.assertEqual("Política de la calidad", titles["5.2"])
        self.assertEqual("Roles, responsabilidades y autoridades", titles["5.3"])
        self.assertEqual("Planificación de cambios", titles["6.3"])
        self.assertEqual("Control de la producción y de la prestación del servicio",
                         titles["8.5.1"])

    def test_old_versions_keep_the_2015_titles_of_the_renamed_clauses(self) -> None:
        legacy = dict(qms_scope.LEGACY_CATALOGUE)
        self.assertEqual("Sistema de gestión de la calidad y sus procesos", legacy["4.4"])
        self.assertEqual("Política", legacy["5.2"])
        self.assertEqual("Roles, responsabilidades y autoridades en la organización",
                         legacy["5.3"])
        self.assertEqual("Planificación de los cambios", legacy["6.3"])
        self.assertEqual("Control de la producción y de la provisión del servicio",
                         legacy["8.5.1"])

    def test_the_retired_codes_keep_their_titles_for_old_versions(self) -> None:
        legacy = dict(qms_scope.LEGACY_CATALOGUE)
        self.assertEqual(38, len(legacy))
        self.assertEqual("Acciones para abordar riesgos y oportunidades", legacy["6.1"])
        self.assertEqual("Mejora: generalidades", legacy["10.1"])
        self.assertEqual("Mejora continua", legacy["10.3"])


class StoredVersionsTestCase(Helpers, ServiceBase):
    """Approved and obsolete versions keep, show and export exactly the rows they stored."""

    def approved_legacy(self, excluded: dict[str, str] | None = None) -> AlcanceSGC:
        draft = self.draft()
        store_legacy(draft.id, excluded)
        return self.approve(draft.id, self.admin()[0])

    def test_a_version_stored_with_2015_codes_shows_only_its_own_rows(self) -> None:
        current = self.approved_legacy({"10.3": KAIZEN})
        rows = qms_scope.applicability(db.session, actor(RoleEnum.OPERATIVO), current.id)
        self.assertEqual(LEGACY_CODES, [row.apartado for row in rows])
        by_code = {row.apartado: row for row in rows}
        self.assertEqual("Acciones para abordar riesgos y oportunidades", by_code["6.1"].titulo)
        self.assertEqual("Mejora: generalidades", by_code["10.1"].titulo)
        self.assertEqual(("Mejora continua", False, KAIZEN),
                         (by_code["10.3"].titulo, by_code["10.3"].aplica,
                          by_code["10.3"].justificacion))
        self.assertEqual(LEGACY_CODES, list(self.entries(current.id)))  # no invented 6.1.x
        self.assertEqual(legacy_rows({"10.3": KAIZEN}), self.stored_rows(current.id))

    def test_an_obsolete_version_keeps_its_rows_after_a_newer_one_is_approved(self) -> None:
        old = self.approved_legacy({"6.1": RISKS_NOT})
        newer = self.draft()
        approver = self.admin("Otra")[0]
        self.approve(newer.id, approver, TODAY.replace(day=23))
        db.session.refresh(old)
        self.assertEqual(EstadoAlcance.obsoleto, old.estado)
        self.assertEqual(LEGACY_CODES, list(self.entries(old.id)))
        self.assertEqual(legacy_rows({"6.1": RISKS_NOT}), self.stored_rows(old.id))
        self.assertEqual(NEW_CODES, list(self.entries(newer.id)))

    def test_a_2015_version_that_lost_a_row_reads_it_as_applying_under_its_own_codes(
            self) -> None:
        current = self.approved_legacy()
        table = aplicabilidad_alcance
        db.session.execute(table.delete().where(table.c.alcance_id == current.id,
                                                table.c.apartado == "8.3"))
        db.session.commit()
        self.assertEqual(LEGACY_CODES, list(self.entries(current.id)))
        self.assertEqual({"aplica": True, "justificacion": None}, self.entries(current.id)["8.3"])

    def test_a_2026_version_reads_as_before(self) -> None:
        current = self.draft()
        self.edit(current.id, {"aplicabilidad": {"6.1.2": {"aplica": False,
                                                           "justificacion": RISKS_NOT}}})
        self.assertEqual(NEW_CODES, list(self.entries(current.id)))
        self.assertEqual(
            "Acciones para abordar los riesgos",
            {r.apartado: r.titulo for r in qms_scope.applicability(
                db.session, CLI, current.id)}["6.1.2"])

    def stored_rows(self, scope_id: int) -> list[dict]:
        table = aplicabilidad_alcance
        found = db.session.execute(
            table.select().where(table.c.alcance_id == scope_id)).mappings().all()
        order = {code: index for index, code in enumerate(LEGACY_CODES)}
        return sorted(({key: row[key] for key in ("apartado", "aplica", "justificacion")}
                       for row in found), key=lambda row: order[row["apartado"]])


class InheritanceTestCase(Helpers, ServiceBase):
    """A new draft from a version stored with 2015 codes inherits by the A22 mapping."""

    def inherited(self, excluded: dict[str, str] | None = None) -> dict:
        first = self.draft()
        store_legacy(first.id, excluded)
        self.approve(first.id, self.admin()[0])
        created = qms_scope.new_draft(db.session, CLI, {})
        db.session.commit()
        self.assertEqual(NEW_CODES, list(self.entries(created.id)))
        return self.entries(created.id)

    def test_each_part_of_6_1_takes_what_6_1_said(self) -> None:
        applying = self.inherited()
        for code in SPLIT:
            self.assertEqual({"aplica": True, "justificacion": None}, applying[code])

    def test_a_6_1_that_did_not_apply_carries_its_reason_to_the_three_parts(self) -> None:
        excluded = self.inherited({"6.1": RISKS_NOT})
        for code in SPLIT:
            self.assertEqual({"aplica": False, "justificacion": RISKS_NOT}, excluded[code])

    def test_10_1_applies_when_10_1_and_10_3_both_applied(self) -> None:
        self.assertEqual({"aplica": True, "justificacion": None}, self.inherited()["10.1"])

    def test_10_1_does_not_apply_when_only_10_3_did_not(self) -> None:
        self.assertEqual({"aplica": False, "justificacion": KAIZEN},
                         self.inherited({"10.3": KAIZEN})["10.1"])

    def test_10_1_does_not_apply_when_only_10_1_did_not(self) -> None:
        self.assertEqual({"aplica": False, "justificacion": "Sin generalidades."},
                         self.inherited({"10.1": "Sin generalidades."})["10.1"])

    def test_10_1_joins_both_reasons_in_code_order_when_neither_applied(self) -> None:
        both = self.inherited({"10.3": KAIZEN, "10.1": "Sin generalidades."})["10.1"]
        self.assertEqual({"aplica": False, "justificacion": f"Sin generalidades.\n{KAIZEN}"},
                         both)

    def test_the_other_requirements_and_the_texts_are_inherited_unchanged(self) -> None:
        entries = self.inherited({"8.3": "No diseñamos."})
        self.assertEqual({"aplica": False, "justificacion": "No diseñamos."}, entries["8.3"])
        self.assertEqual({"aplica": True, "justificacion": None}, entries["7.1.5"])
        self.assertEqual(SCOPE["centros"], AlcanceSGC.query.filter_by(version=2).one().centros)

    def test_a_code_the_2015_version_does_not_store_reads_as_applying(self) -> None:
        first = self.draft()
        store_legacy(first.id, {"6.1": RISKS_NOT})
        table = aplicabilidad_alcance
        db.session.execute(table.delete().where(table.c.alcance_id == first.id,
                                                table.c.apartado.in_(("10.1", "10.3"))))
        db.session.commit()
        self.approve(first.id, self.admin()[0])
        created = qms_scope.new_draft(db.session, CLI, {})
        db.session.commit()
        entries = self.entries(created.id)
        self.assertEqual({"aplica": True, "justificacion": None}, entries["10.1"])
        self.assertFalse(entries["6.1.3"]["aplica"])

    def test_the_stored_version_is_not_rewritten_by_the_inheritance(self) -> None:
        first = self.draft()
        store_legacy(first.id, {"10.3": KAIZEN})
        self.approve(first.id, self.admin()[0])
        qms_scope.new_draft(db.session, CLI, {})
        db.session.commit()
        self.assertEqual(LEGACY_CODES, list(self.entries(first.id)))


class LegacyDraftTestCase(Helpers, ServiceBase):
    """A draft that still stores 2015 codes (A23) and the codes ``update_draft`` accepts."""

    def legacy_draft(self, excluded: dict[str, str] | None = None) -> AlcanceSGC:
        draft = self.draft()
        store_legacy(draft.id, excluded)
        return draft

    def test_it_shows_its_stored_rows_until_it_is_written(self) -> None:
        draft = self.legacy_draft({"6.1": RISKS_NOT})
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))
        self.edit(draft.id, {"centros": "Planta de Miranda"})  # texts only: rows stay
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))
        self.edit(draft.id, {"aplicabilidad": {}})  # nothing written
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))

    def test_the_first_write_of_the_applicability_converts_it_and_drops_the_old_rows(
            self) -> None:
        draft = self.legacy_draft({"6.1": RISKS_NOT, "10.3": KAIZEN})
        self.edit(draft.id, {"aplicabilidad": {"8.3": {"aplica": False,
                                                       "justificacion": "No diseñamos."}}})
        entries = self.entries(draft.id)
        self.assertEqual(NEW_CODES, list(entries))
        for code in SPLIT:
            self.assertEqual({"aplica": False, "justificacion": RISKS_NOT}, entries[code])
        self.assertEqual({"aplica": False, "justificacion": KAIZEN}, entries["10.1"])
        self.assertEqual({"aplica": False, "justificacion": "No diseñamos."}, entries["8.3"])
        table = aplicabilidad_alcance
        stored = db.session.scalar(
            select(func.count()).select_from(table).where(table.c.alcance_id == draft.id))
        self.assertEqual(len(NEW_CODES), stored)  # the 2015 rows are gone, none left over

    def test_the_conversion_is_audited_with_both_snapshots(self) -> None:
        draft = self.legacy_draft()
        self.edit(draft.id, {"aplicabilidad": {"8.3": {"aplica": True}}})
        update = self.rows()[-1]
        self.assertEqual(("update", LEGACY_CODES, NEW_CODES),
                         (update.action, list(update.before["aplicabilidad"]),
                          list(update.after["aplicabilidad"])))

    def test_a_write_refused_leaves_the_2015_rows_alone(self) -> None:
        draft = self.legacy_draft()
        self.refused(errors().ValidationError, qms_scope.update_draft, CLI, draft.id,
                     {"aplicabilidad": {"8.3": {"aplica": False}}})
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))

    def test_approving_it_unconverted_approves_what_it_stores_and_the_next_draft_converts(
            self) -> None:
        draft = self.legacy_draft({"10.3": KAIZEN})
        approved = self.approve(draft.id, self.admin()[0])
        self.assertEqual(EstadoAlcance.vigente, approved.estado)
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))
        created = qms_scope.new_draft(db.session, CLI, {})
        db.session.commit()
        self.assertEqual(NEW_CODES, list(self.entries(created.id)))
        self.assertEqual({"aplica": False, "justificacion": KAIZEN},
                         self.entries(created.id)["10.1"])

    def test_the_retired_codes_are_refused_with_the_unknown_requirement_message(self) -> None:
        draft = self.draft()
        for code in ("6.1", "10.3"):
            with self.subTest(code=code):
                message = self.refused(
                    errors().ValidationError, qms_scope.update_draft, CLI, draft.id,
                    {"aplicabilidad": {code: {"aplica": True}}})
                self.assertEqual(qms_scope.UNKNOWN_REQUIREMENTS.format(codes=code), message)
                self.assertIn("de 4.1 a 10.2", message)
                self.assertIn(code, qms_scope.applicability_errors(
                    {code: {"aplica": True, "justificacion": ""}}))
        self.refused(errors().ValidationError, qms_scope.new_draft, CLI,
                     {"aplicabilidad": {"6.1": {"aplica": True}}})
        self.assertEqual(NEW_CODES, list(self.entries(draft.id)))

    def test_a_legacy_draft_refuses_the_retired_codes_without_converting_itself(self) -> None:
        draft = self.legacy_draft()
        self.refused(errors().ValidationError, qms_scope.update_draft, CLI, draft.id,
                     {"aplicabilidad": {"6.1": {"aplica": True}}})
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))

    def test_the_edit_rows_of_a_legacy_draft_are_the_conversion(self) -> None:
        draft = self.legacy_draft({"6.1": RISKS_NOT})
        rows = qms_scope.applicability_for_edit(db.session, actor(RoleEnum.AUDITOR), draft.id)
        self.assertEqual(NEW_CODES, [row.apartado for row in rows])
        self.assertEqual({(False, RISKS_NOT)}, {(row.aplica, row.justificacion)
                                                for row in rows if row.apartado in SPLIT})
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))  # read only

    def test_an_empty_entry_is_a_write_of_the_applicability_and_converts_the_draft(self) -> None:
        draft = self.legacy_draft({"6.1": RISKS_NOT})
        self.edit(draft.id, {"aplicabilidad": {"8.3": {}}})
        entries = self.entries(draft.id)
        self.assertEqual(NEW_CODES, list(entries))
        self.assertEqual(39, len(entries))
        for code in SPLIT:
            self.assertEqual({"aplica": False, "justificacion": RISKS_NOT}, entries[code])
        self.assertEqual({"aplica": True, "justificacion": None}, entries["8.3"])

    def test_a_conversion_with_a_text_change_audits_the_2015_and_the_2026_entries(self) -> None:
        draft = self.legacy_draft()
        self.edit(draft.id, {"centros": "Planta de Miranda", "notas": "Revisado",
                             "aplicabilidad": {"8.3": {"aplica": False,
                                                       "justificacion": "No diseñamos."}}})
        update = self.rows()[-1]
        self.assertEqual((38, 39), (len(update.before["aplicabilidad"]),
                                    len(update.after["aplicabilidad"])))
        self.assertEqual(LEGACY_CODES, list(update.before["aplicabilidad"]))
        self.assertEqual(NEW_CODES, list(update.after["aplicabilidad"]))
        self.assertEqual((SCOPE["centros"], None), (update.before["centros"],
                                                    update.before["notas"]))
        self.assertEqual(("Planta de Miranda", "Revisado"),
                         (update.after["centros"], update.after["notas"]))
        self.edit(draft.id, {"aplicabilidad": {"8.3": {"aplica": True}}})
        second = self.rows()[-1]
        self.assertEqual((39, 39), (len(second.before["aplicabilidad"]),
                                    len(second.after["aplicabilidad"])))

    def test_a_version_storing_only_10_3_and_an_unknown_code_reads_as_2015(self) -> None:
        draft = self.draft()
        table = aplicabilidad_alcance
        db.session.execute(table.delete().where(table.c.alcance_id == draft.id))
        db.session.execute(table.insert(), [
            {"alcance_id": draft.id, "apartado": "10.3", "aplica": False, "justificacion": KAIZEN},
            {"alcance_id": draft.id, "apartado": "99.9", "aplica": True, "justificacion": None}])
        db.session.commit()
        self.assertEqual([*LEGACY_CODES, "99.9"], list(self.entries(draft.id)))
        self.assertEqual("99.9", [r.apartado for r in qms_scope.applicability(
            db.session, CLI, draft.id)][-1])
        self.approve(draft.id, self.admin()[0])
        created = qms_scope.new_draft(db.session, CLI, {})
        db.session.commit()
        entries = self.entries(created.id)
        self.assertEqual(NEW_CODES, list(entries))
        self.assertEqual(39, len(entries))
        self.assertEqual({"aplica": False, "justificacion": KAIZEN}, entries["10.1"])

    def test_a_rejected_update_changes_nothing_in_a_legacy_draft(self) -> None:
        draft = self.legacy_draft()
        table = aplicabilidad_alcance

        def state() -> tuple:
            stored = db.session.execute(table.select().where(
                table.c.alcance_id == draft.id).order_by(table.c.apartado)).all()
            scope_rows = db.session.execute(
                AlcanceSGC.__table__.select().order_by(AlcanceSGC.id)).all()
            return repr(stored), len(self.rows()), repr(scope_rows)

        refusals = {
            "6.1": {"aplicabilidad": {"6.1": {"aplica": True}}},
            "10.3": {"aplicabilidad": {"10.3": {"aplica": True}}},
            "no justification": {"aplicabilidad": {"8.3": {"aplica": False}}},
            "blank justification": {"aplicabilidad": {"8.3": {"aplica": False,
                                                              "justificacion": "   "}}},
            "text and bad applicability": {"centros": "Otra planta", "aplicabilidad": {
                "8.3": {"aplica": False}}},
            "applicability not a mapping": {"aplicabilidad": ["8.3"]},
            "entry not a mapping": {"aplicabilidad": {"8.3": "no aplica"}},
            "unknown entry key": {"aplicabilidad": {"8.3": {"motivo": "x"}}},
        }
        before = state()
        for name, data in refusals.items():
            with self.subTest(name):
                self.refused(errors().ValidationError, qms_scope.update_draft, CLI,
                             draft.id, data)
                self.assertEqual(before, state())
        self.assertEqual(LEGACY_CODES, list(self.entries(draft.id)))


class ScreensTestCase(ScopeScreensBase):
    """The web pages, alike for versions in either numbering."""

    def legacy(self, excluded: dict[str, str] | None = None, approve: bool = False) -> int:
        draft = self.scope_draft()
        with self.app.app_context():
            store_legacy(draft, excluded)
        if approve:
            self.login(ADMIN)
            self.post(f"{SCOPE_URL}/{draft}/aprobar", expect=f"{SCOPE_URL}/")
        return draft

    def test_the_current_2015_version_page_lists_its_own_codes(self) -> None:
        self.legacy({"6.1": RISKS_NOT}, approve=True)
        self.login(OPERATIVO)
        rows = self.requirement_rows(self.html(f"{SCOPE_URL}/"))
        self.assertEqual(LEGACY_CODES, list(rows))
        self.assertEqual(["6.1", "Acciones para abordar riesgos y oportunidades", "No aplica",
                          RISKS_NOT], rows["6.1"])
        self.assertEqual(["10.3", "Mejora continua", "Aplica", "—"], rows["10.3"])

    def test_a_2026_version_page_lists_the_new_codes(self) -> None:
        draft = self.scope_draft()
        self.login(OPERATIVO)
        rows = self.requirement_rows(self.html(f"{SCOPE_URL}/{draft}"))
        self.assertEqual(NEW_CODES, list(rows))
        self.assertEqual(["6.1.3", "Acciones para abordar las oportunidades", "Aplica", "—"],
                         rows["6.1.3"])

    def test_the_form_of_a_2015_draft_posts_the_2026_rows_and_converts_it(self) -> None:
        draft = self.legacy({"10.3": KAIZEN})
        self.login(AUDITOR)
        page = self.html(f"{SCOPE_URL}/{draft}")  # the page still shows what it stores
        self.assertEqual(LEGACY_CODES, list(self.requirement_rows(page)))
        edit = self.html(f"{SCOPE_URL}/{draft}/editar")
        rows = self.requirement_rows(edit)
        self.assertEqual(NEW_CODES, list(rows))
        self.assertNotIn("checked", self.requirement_row(edit, "10.1"))
        self.assertIn(KAIZEN, self.requirement_row(edit, "10.1"))
        self.assertEqual(LEGACY_CODES, list(self.entries(draft)))  # opening it writes nothing
        self.post(f"{SCOPE_URL}/{draft}/editar", SCOPE_FORM | applicability(
            {"10.1": KAIZEN}), expect=f"{SCOPE_URL}/{draft}")
        self.assertEqual(NEW_CODES, list(self.entries(draft)))
        self.assertEqual({"aplica": False, "justificacion": KAIZEN}, self.entries(draft)["10.1"])
        self.assertEqual(NEW_CODES, list(self.requirement_rows(
            self.html(f"{SCOPE_URL}/{draft}"))))

    def test_the_form_of_a_2026_draft_is_unchanged(self) -> None:
        draft = self.scope_draft()
        self.login(AUDITOR)
        self.assertEqual(NEW_CODES, list(self.requirement_rows(
            self.html(f"{SCOPE_URL}/{draft}/editar"))))
        self.post(f"{SCOPE_URL}/{draft}/editar", SCOPE_FORM | applicability(
            {"6.1.2": RISKS_NOT}), expect=f"{SCOPE_URL}/{draft}")
        self.assertEqual({"aplica": False, "justificacion": RISKS_NOT},
                         self.entries(draft)["6.1.2"])

    def test_a_posted_retired_code_never_reaches_the_service(self) -> None:
        draft = self.scope_draft()
        self.login(AUDITOR)
        before = self.entries(draft)
        self.post(f"{SCOPE_URL}/{draft}/editar", SCOPE_FORM | applicability() | {
            "aplica-6.1": "y", "justificacion-6.1": ""}, expect=f"{SCOPE_URL}/{draft}")
        self.assertEqual(before, self.entries(draft))

    def test_the_form_of_a_2015_draft_refused_shows_the_2026_rows_and_writes_nothing(
            self) -> None:
        draft = self.legacy()
        self.login(AUDITOR)
        before = self.entries(draft)
        response = self.client.post(f"{SCOPE_URL}/{draft}/editar", data=SCOPE_FORM | applicability(
            blank=("10.1",)))
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertEqual(NEW_CODES, list(self.requirement_rows(html)))
        row = self.requirement_row(html, "10.1")
        self.assertIn(qms_scope.JUSTIFICATION_REQUIRED.format(
            code="10.1", title="Mejora continua"), row)
        self.assertEqual(before, self.entries(draft))
        self.assertEqual(LEGACY_CODES, list(self.entries(draft)))

    def test_the_design_and_production_pages_read_a_2015_version_like_a_2026_one(self) -> None:
        self.legacy({"8.3": NO_DESIGN, "8.5.1": "No producimos en serie."}, approve=True)
        self.login(ADMIN)
        design = self.html("/diseno/")
        self.assertIn("No aplica", design)
        self.assertIn(NO_DESIGN, design)
        production = self.html("/produccion/")
        self.assertIn("8.5.1: No aplica", production)
        self.assertIn("No producimos en serie.", production)
        self.assertIn("8.5.2: Aplica", production)


class PdfTestCase(ScopePdfBase):
    def test_an_approved_2015_version_exports_the_rows_it_stored(self) -> None:
        draft = self.scope_draft()
        with self.app.app_context():
            store_legacy(draft, {"6.1": RISKS_NOT, "10.3": KAIZEN})
        self.login(ADMIN)
        self.post(f"{SCOPE_URL}/{draft}/aprobar", expect=f"{SCOPE_URL}/")
        self.login(OPERATIVO)
        header, rows, closing, _ = self.report(f"{SCOPE_URL}/pdf")
        self.assertEqual(LEGACY_CODES, list(rows))
        self.assertEqual(["6.1", "Acciones para abordar riesgos y oportunidades", "No aplica",
                          RISKS_NOT], rows["6.1"])
        self.assertEqual(["6.1", "10.3"], list(closing))
        self.assertEqual((str(len(LEGACY_CODES) - 2), "2"), (
            header["Requisitos que aplican"], header["Requisitos que no aplican"]))

    def test_a_2026_version_exports_the_new_codes(self) -> None:
        self.approved({"6.1.1": RISKS_NOT})
        self.login(OPERATIVO)
        _, rows, closing, _ = self.report(f"{SCOPE_URL}/pdf")
        self.assertEqual(NEW_CODES, list(rows))
        self.assertEqual(["6.1.1"], list(closing))

    def test_an_obsolete_2015_version_page_and_pdf_show_only_its_rows(self) -> None:
        old = self.scope_draft()
        with self.app.app_context():
            store_legacy(old, {"6.1": RISKS_NOT})
        self.login(ADMIN)
        self.post(f"{SCOPE_URL}/{old}/aprobar", expect=f"{SCOPE_URL}/")
        self.approved()  # a newer version makes the 2015 one obsolete
        self.login(OPERATIVO)
        self.assertEqual(EstadoAlcance.obsoleto, self.load(AlcanceSGC, old).estado)
        page = self.html(f"{SCOPE_URL}/{old}")
        _, rows, closing, html = self.report(f"{SCOPE_URL}/{old}/pdf")
        self.assertEqual(LEGACY_CODES, list(self.requirement_rows(page)))
        self.assertEqual(LEGACY_CODES, list(rows))
        self.assertEqual(["6.1"], list(closing))
        for text in (page, html):
            self.assertIn("10.3", text)
            self.assertNotIn("6.1.1", text)
            self.assertNotIn("Determinación de riesgos y oportunidades", text)
        self.assertEqual(["10.1", "Mejora: generalidades", "Aplica", "—"],
                         self.requirement_rows(page)["10.1"])
        self.assertEqual(["10.1", "Mejora: generalidades", "Aplica", "—"], rows["10.1"])


class McpTestCase(McpDbCase):
    def admin(self) -> Actor:
        user = User(username="direccion", password="x", role=ADMIN)
        db.session.add(user)
        db.session.commit()
        db.session.add(Person(nombre="Dirección", user_id=user.id))
        db.session.commit()
        return Actor(user_id=user.id, label="admin", role=ADMIN, channel="web", reason="Motivo de prueba")

    async def test_reading_a_stored_2015_version_returns_the_codes_it_stored(self) -> None:
        who = mcp_actor(AUDITOR)
        created = await self.call(who, "qms_create", {"module": "alcances_sgc", "data": SCOPE})
        scope = created.structured_content
        self.assertEqual(NEW_CODES, list(scope["aplicabilidad"]))
        store_legacy(scope["id"], {"10.3": KAIZEN})
        qms_scope.approve(db.session, self.admin(), scope["id"], today=TODAY)
        db.session.commit()
        got = await self.call(mcp_actor(OPERATIVO), "qms_get",
                              {"module": "alcances_sgc", "id": scope["id"]})
        self.assertEqual(LEGACY_CODES, list(got.structured_content["aplicabilidad"]))
        self.assertEqual({"aplica": False, "justificacion": KAIZEN},
                         got.structured_content["aplicabilidad"]["10.3"])
        listed = await self.call(mcp_actor(OPERATIVO), "qms_list", {"module": "alcances_sgc"})
        self.assertEqual(LEGACY_CODES, list(listed.structured_content["items"][0][
            "aplicabilidad"]))
        copied = await self.call(who, "qms_create", {"module": "alcances_sgc", "data": {}})
        self.assertFalse(copied.is_error, copied.content)
        self.assertEqual(NEW_CODES, list(copied.structured_content["aplicabilidad"]))
        self.assertEqual({"aplica": False, "justificacion": KAIZEN},
                         copied.structured_content["aplicabilidad"]["10.1"])

    async def test_the_module_describes_the_2026_codes_and_refuses_the_retired_ones(
            self) -> None:
        who = mcp_actor(AUDITOR)
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        described = {m["slug"]: m for m in modules}["alcances_sgc"]
        note = {f["name"]: f for f in described["fields"]}["aplicabilidad"]["note"]
        self.assertIn("6.1.1, 6.1.2, 6.1.3", note)
        listed = note.split("Requirements: ")[1].split(". A version")[0].split(", ")
        self.assertEqual(NEW_CODES, listed)  # the writable codes, exactly
        self.assertNotIn("10.3", listed)
        created = await self.call(who, "qms_create", {"module": "alcances_sgc", "data": SCOPE})
        for code in ("6.1", "10.3"):
            with self.subTest(code=code):
                refused = await self.call(who, "qms_update", {
                    "module": "alcances_sgc", "id": created.structured_content["id"],
                    "data": {"aplicabilidad": {code: {"aplica": True}}}})
                self.assertTrue(refused.is_error)
                self.assertIn(qms_scope.UNKNOWN_REQUIREMENTS.format(codes=code),
                              refused.content[0].text)


    async def test_updating_a_2015_draft_through_mcp_converts_it_only_on_a_2026_code(
            self) -> None:
        who = mcp_actor(AUDITOR)
        created = await self.call(who, "qms_create", {"module": "alcances_sgc", "data": SCOPE})
        scope_id = created.structured_content["id"]
        store_legacy(scope_id, {"6.1": RISKS_NOT})
        db.session.expire_all()
        text = await self.call(who, "qms_update", {
            "module": "alcances_sgc", "id": scope_id, "data": {"centros": "Miranda"}})
        self.assertFalse(text.is_error, text.content)
        self.assertEqual(LEGACY_CODES, list(text.structured_content["aplicabilidad"]))
        for code in ("6.1", "10.3"):
            with self.subTest(code=code):
                refused = await self.call(who, "qms_update", {
                    "module": "alcances_sgc", "id": scope_id,
                    "data": {"aplicabilidad": {code: {"aplica": True}}}})
                self.assertTrue(refused.is_error)
                self.assertIn(qms_scope.UNKNOWN_REQUIREMENTS.format(codes=code),
                              refused.content[0].text)
        db.session.expire_all()
        self.assertEqual(LEGACY_CODES, list(qms_scope.applicability_of(db.session, scope_id)))
        converted = await self.call(who, "qms_update", {
            "module": "alcances_sgc", "id": scope_id,
            "data": {"aplicabilidad": {"8.3": {"aplica": True}}}})
        self.assertFalse(converted.is_error, converted.content)
        entries = converted.structured_content["aplicabilidad"]
        self.assertEqual(NEW_CODES, list(entries))
        for code in SPLIT:
            self.assertEqual({"aplica": False, "justificacion": RISKS_NOT}, entries[code])


class LabelsTestCase(OrderCase):
    """Screen labels that cited a number the 2026 standard no longer has."""

    def login(self, role: RoleEnum = RoleEnum.ADMINISTRADOR) -> None:
        super().login(role)
        from flask import g
        g.pop("_login_user", None)

    def test_the_order_review_page_cites_8_2_3(self) -> None:
        self.create()
        self.login()
        page = self.client.get("/pedidos/1/revisiones/1/revisar").get_data(as_text=True)
        self.assertIn("Revisión de requisitos (8.2.3)", page)
        self.assertNotIn("8.2.3.1", page)

    def test_the_improvement_pages_and_the_navigation_cite_10_1(self) -> None:
        from functools import partial
        from types import SimpleNamespace

        from app.services import improvements

        record = self.seed_with(SimpleNamespace(create=partial(
            improvements.create, today=date(2026, 10, 5))), {
                "descripcion": "Etiqueta ilegible", "fecha_identificacion": date(2026, 10, 5),
                "origen": "otro"})
        self.login()
        for path in ("/mejoras/", "/mejoras/nueva", f"/mejoras/editar/{record}",
                     f"/mejoras/{record}"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(200, response.status_code)
                page = response.get_data(as_text=True)
                self.assertIn("Cláusula 10.1 · Mejora continua", page)
                self.assertIn('Mejoras<span class="nav__code">10.1</span>', page)
                self.assertNotIn("10.3", page)


class ReviewActionsLabelTestCase(ReviewScreensBase):
    def test_the_actions_page_calls_the_outputs_results(self) -> None:
        self.login(ADMIN)
        page = self.html(f"{REVIEW_BASE}/acciones")
        self.assertIn("Cláusula 9.3.3 · Resultados de la revisión", page)
        self.assertNotIn("Salidas de la revisión", page)

    def test_a_review_page_and_its_pdf_call_the_actions_results(self) -> None:
        self.login(ADMIN)
        rid = self.review()
        for html in (self.html(f"{REVIEW_BASE}/{rid}"),
                     self.pdf_html(f"{REVIEW_BASE}/{rid}/pdf", REVIEW_ROUTES)):
            self.assertIn("Resultados: acciones (9.3.3)", html)
            self.assertNotIn("Salidas:", html)


if __name__ == "__main__":
    unittest.main()
