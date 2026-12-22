"""Independent verification probes for per-audit objectives (9.2.2)."""
from __future__ import annotations

from datetime import date

from mcp_support import McpDbCase, mcp_actor
from test_audit_screens import AUDITOR, SYSTEM, ScreensBase

from app.extensions import db
from app.models import Auditoria
from app.services import audits
from app.services.errors import ValidationError

MINIMAL = {"area_auditada": "X", "fecha": date(2026, 10, 1), "auditor": "L", "resultado": "r"}


class ServiceProbes(ScreensBase):
    def test_a_rejected_update_keeps_the_objectives(self):
        audit_id = self.audit(objetivos="Obj")
        with self.app.app_context():
            with self.assertRaises(ValidationError):
                audits.update(db.session, SYSTEM, audit_id,
                              {"objetivos": "Nuevo", "fecha": "no-fecha"})
            db.session.rollback()
        self.assertEqual("Obj", self.load(Auditoria, audit_id).objetivos)

    def test_a_rejected_create_stores_nothing(self):
        with self.app.app_context():
            with self.assertRaises(ValidationError):
                audits.create(db.session, SYSTEM, MINIMAL | {"fecha": "bad", "objetivos": "O"})
            db.session.rollback()
            self.assertEqual(0, db.session.query(Auditoria).count())

    def test_non_text_objectives_are_refused_like_the_scope(self):
        for bad in (5, ["a"], {"a": 1}):
            for key in ("objetivos", "alcance"):
                with self.subTest(key=key, value=bad), self.app.app_context():
                    with self.assertRaises(ValidationError) as caught:
                        audits.create(db.session, SYSTEM, MINIMAL | {key: bad})
                    db.session.rollback()
                    self.assertEqual(f"El campo «{key}» debe ser texto.", str(caught.exception))
                    self.assertEqual(0, db.session.query(Auditoria).count())

    def test_blank_objectives_are_stored_as_null(self):
        self.assertIsNone(self.load(Auditoria, self.audit(objetivos="   ")).objetivos)


class McpProbes(McpDbCase):
    DATA = {"area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana", "resultado": "ok"}

    async def test_wrong_types_are_refused_like_the_scope(self):
        actor = mcp_actor(AUDITOR)
        for bad in (5, ["a"], {"a": 1}):
            with self.subTest(value=bad):
                objectives = await self.call(actor, "qms_create", {
                    "module": "auditorias", "data": self.DATA | {"objetivos": bad}})
                scope = await self.call(actor, "qms_create", {
                    "module": "auditorias", "data": self.DATA | {"alcance": bad}})
                self.assertTrue(objectives.is_error)
                self.assertTrue(scope.is_error)
                self.assertEqual(str(scope.content).replace("alcance", "X"),
                                 str(objectives.content).replace("objetivos", "X"))
        self.assertEqual(0, db.session.query(Auditoria).count())

    async def test_a_rejected_update_keeps_the_objectives(self):
        actor = mcp_actor(AUDITOR)
        created = await self.call(actor, "qms_create", {
            "module": "auditorias", "data": self.DATA | {"objetivos": "Obj"}})
        audit_id = created.structured_content["id"]
        refused = await self.call(actor, "qms_update", {
            "module": "auditorias", "id": audit_id,
            "data": {"objetivos": "Nuevo", "fecha": "xx"}})
        self.assertTrue(refused.is_error)
        stored = await self.call(actor, "qms_get", {"module": "auditorias", "id": audit_id})
        self.assertEqual("Obj", stored.structured_content["objetivos"])
