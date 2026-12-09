"""Audit objectives (9.2.2): ``Auditoria.objetivos`` next to scope and criteria.

The field is optional free text like ``alcance`` and ``criterios``. It is set and
changed through the service, the web form and MCP, audited with the other
fields, shown on the audit page and in its PDF, and left empty (with the same
placeholder) on audits that never recorded objectives.
"""

from __future__ import annotations

import unittest

from mcp_support import McpDbCase, mcp_actor
from test_audit_screens import ADMIN, AUD, AUDIT_FORM, AUDITOR, AUDIT_ROUTES, SYSTEM, ScreensBase

from app.extensions import db
from app.models import Auditoria, AuditLog
from app.services import audits

OBJECTIVES = "Verificar la eficacia del control de compras"
CHANGED = "Verificar el control de compras y de ventas"
PLACEHOLDER = "<strong>Objetivos:</strong> —"


class ServiceTestCase(ScreensBase):
    def log(self, audit_id: int) -> list[AuditLog]:
        with self.app.app_context():
            rows = (db.session.query(AuditLog).filter_by(entity_type="auditorias",
                                                         entity_id=audit_id)
                    .order_by(AuditLog.id).all())
            db.session.expunge_all()
            return rows

    def test_objectives_are_stored_and_audited_on_create(self) -> None:
        audit_id = self.audit(objetivos=OBJECTIVES, alcance="Compras", criterios="ISO 9001:2026")
        self.assertEqual(OBJECTIVES, self.load(Auditoria, audit_id).objetivos)
        (row,) = self.log(audit_id)
        self.assertEqual(("create", OBJECTIVES), (row.action, row.after["objetivos"]))

    def test_objectives_change_like_scope_and_the_change_is_audited(self) -> None:
        audit_id = self.audit(objetivos=OBJECTIVES, alcance="Compras")
        with self.app.app_context():
            audits.update(db.session, SYSTEM, audit_id, {"objetivos": CHANGED})
            db.session.commit()
        found = self.load(Auditoria, audit_id)
        self.assertEqual((CHANGED, "Compras"), (found.objetivos, found.alcance))
        row = self.log(audit_id)[-1]
        self.assertEqual("update", row.action)
        self.assertEqual(OBJECTIVES, row.before["objetivos"])
        self.assertEqual(CHANGED, row.after["objetivos"])
        self.assertNotIn("alcance", row.after)

    def test_an_audit_without_objectives_is_accepted_and_keeps_them_empty(self) -> None:
        audit_id = self.audit()
        self.assertIsNone(self.load(Auditoria, audit_id).objetivos)
        self.assertIn(PLACEHOLDER, self.login_html(audit_id))

    def test_an_update_of_scope_and_criteria_leaves_the_objectives_alone(self) -> None:
        audit_id = self.audit(objetivos=OBJECTIVES)
        with self.app.app_context():
            audits.update(db.session, SYSTEM, audit_id,
                          {"alcance": "Ventas", "criterios": "ISO 9001:2026"})
            db.session.commit()
        found = self.load(Auditoria, audit_id)
        self.assertEqual((OBJECTIVES, "Ventas", "ISO 9001:2026"),
                         (found.objetivos, found.alcance, found.criterios))
        row = self.log(audit_id)[-1]
        self.assertLessEqual({"alcance", "criterios"}, set(row.after))
        self.assertNotIn("objetivos", row.after)

    def login_html(self, audit_id: int) -> str:
        self.login(ADMIN)
        return self.html(self.detail(audit_id))


class WebTestCase(ScreensBase):
    def test_objectives_are_set_on_create_and_shown_on_the_page_and_the_pdf(self) -> None:
        self.login(ADMIN)
        self.assertIn('name="objetivos"', self.html(f"{AUD}/nueva"))
        self.post(f"{AUD}/nueva", AUDIT_FORM | {"objetivos": OBJECTIVES, "alcance": "Compras"},
                  expect=f"{AUD}/")
        with self.app.app_context():
            created = Auditoria.query.one()
            audit_id, stored = created.id, created.objetivos
        self.assertEqual(OBJECTIVES, stored)
        page = self.html(self.detail(audit_id))
        self.assertIn(f"<strong>Objetivos:</strong> {OBJECTIVES}", page)
        self.assertNotIn(PLACEHOLDER, page)
        pdf = self.pdf_html(f"{AUD}/exportar_pdf/{audit_id}", AUDIT_ROUTES)
        self.assertIn("Objetivos", pdf)
        self.assertIn(OBJECTIVES, pdf)

    def test_objectives_change_through_the_edit_form_and_are_audited(self) -> None:
        audit_id = self.audit(objetivos=OBJECTIVES)
        self.login(AUDITOR)
        edit = f"{AUD}/editar/{audit_id}"
        self.assertIn(OBJECTIVES, self.html(edit))
        self.post(edit, AUDIT_FORM | {"objetivos": CHANGED}, expect=f"{AUD}/")
        self.assertEqual(CHANGED, self.load(Auditoria, audit_id).objetivos)
        with self.app.app_context():
            row = (db.session.query(AuditLog).filter_by(entity_type="auditorias",
                                                        entity_id=audit_id, action="update")
                   .one())
            self.assertEqual((OBJECTIVES, CHANGED),
                             (row.before["objetivos"], row.after["objetivos"]))
        self.assertIn(f"<strong>Objetivos:</strong> {CHANGED}", self.html(self.detail(audit_id)))

    def test_an_audit_without_objectives_is_accepted_and_shows_the_placeholder(self) -> None:
        self.login(ADMIN)
        self.post(f"{AUD}/nueva", AUDIT_FORM, expect=f"{AUD}/")
        with self.app.app_context():
            created = Auditoria.query.one()
            audit_id, stored = created.id, created.objetivos
        self.assertIsNone(stored)
        self.assertIn(PLACEHOLDER, self.html(self.detail(audit_id)))
        pdf = self.pdf_html(f"{AUD}/exportar_pdf/{audit_id}", AUDIT_ROUTES)
        self.assertRegex(pdf, r"Objetivos(?s:.*?)No indicado")


class McpTestCase(McpDbCase):
    DATA = {"area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana",
            "resultado": "Sin hallazgos"}

    async def test_objectives_are_an_optional_text_field_of_the_module(self) -> None:
        modules = (await self.call(mcp_actor(ADMIN), "qms_modules")).structured_content
        described = {m["slug"]: m for m in modules["modules"]}["auditorias"]
        fields = {f["name"]: f for f in described["fields"]}
        self.assertIn("objetivos", fields)
        self.assertFalse(fields["objetivos"].get("required", False))

    async def test_objectives_round_trip_and_are_audited(self) -> None:
        who = mcp_actor(AUDITOR)
        created = await self.call(who, "qms_create", {
            "module": "auditorias", "data": self.DATA | {"objetivos": OBJECTIVES}})
        self.assertFalse(created.is_error, created.content)
        audit_id = created.structured_content["id"]
        self.assertEqual(OBJECTIVES, created.structured_content["objetivos"])
        changed = await self.call(who, "qms_update", {
            "module": "auditorias", "id": audit_id, "data": {"objetivos": CHANGED}})
        self.assertFalse(changed.is_error, changed.content)
        fetched = await self.call(who, "qms_get", {"module": "auditorias", "id": audit_id})
        self.assertEqual(CHANGED, fetched.structured_content["objetivos"])
        db.session.expire_all()
        row = (db.session.query(AuditLog).filter_by(entity_type="auditorias", action="update")
               .one())
        self.assertEqual(("mcp", OBJECTIVES, CHANGED),
                         (row.channel, row.before["objetivos"], row.after["objetivos"]))

    async def test_an_audit_without_objectives_is_still_accepted(self) -> None:
        created = await self.call(mcp_actor(AUDITOR), "qms_create",
                                  {"module": "auditorias", "data": self.DATA})
        self.assertFalse(created.is_error, created.content)
        self.assertIsNone(created.structured_content["objetivos"])

    async def test_an_update_of_scope_and_criteria_leaves_the_objectives_alone(self) -> None:
        who = mcp_actor(AUDITOR)
        created = await self.call(who, "qms_create", {
            "module": "auditorias", "data": self.DATA | {"objetivos": OBJECTIVES}})
        changed = await self.call(who, "qms_update", {
            "module": "auditorias", "id": created.structured_content["id"],
            "data": {"alcance": "Compras", "criterios": "ISO 9001:2026"}})
        self.assertFalse(changed.is_error, changed.content)
        self.assertEqual((OBJECTIVES, "Compras", "ISO 9001:2026"),
                         tuple(changed.structured_content[k]
                               for k in ("objetivos", "alcance", "criterios")))


if __name__ == "__main__":
    unittest.main()
