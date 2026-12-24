"""Suppliers, improvement and indicators (T8b of ``quality-hardening``, D17 to D19).

D17 (8.4): verifications of supplied products or services are records of a supplier, each
decision on a supplier's state adds an immutable history line, and the process flag
``control_proveedor`` is derived from the suppliers that cite the process.
D18 (10.1): the source records offer a one-step «Proponer mejora» and the improvements page and the
management review show the effectiveness trend by year and quarter.
D19 (9.1.1): the legacy audit indicators register is read-only history.

Service tests run with the audit flush guard; the screens and the MCP tools are checked through
their public interfaces.
"""

from __future__ import annotations

import re
import unittest
from datetime import date
from unittest.mock import patch

from mcp_support import McpDbCase, mcp_actor
from test_audit_screens import ADMIN, AUDITOR, OPERATIVO, SYSTEM, ScreensBase
from test_nonconformity_links_screens import _without_read
from test_nonconformity_service import ServiceBase, actor
from test_provider_screens import BASE, TODAY, ProviderScreensBase
from test_process_role_screens import RegisterScreensBase

from app.extensions import db
from app.models import (
    AuditLog, AuditoriaIndicador, EstadoProveedor, HistorialEstadoProveedor, Mejora, Person,
    Proveedor, VerificacionProveedor,
)
from app.services import (
    audit_findings, audit_indicators, audits, improvements, nonconformities, people,
    process_operations, providers, quality_objectives, risks,
)
from app.services import management_reviews as mr
from app.services.errors import Conflict, NotFound, PermissionDenied, ValidationError
from app.services.policy import Resource

VERIFIED = date(2026, 10, 10)


# -- D17: verifications of supplied products and services ---------------------------------


class Providers:
    """Helpers over the service session."""

    def person(self, nombre: str = "Ana", **values) -> int:
        found = people.create(db.session, actor(ADMIN), {"nombre": nombre, **values})
        db.session.commit()
        return found.id

    def provider(self, nombre: str = "Aceros", **values) -> int:
        found = providers.providers.create(db.session, actor(ADMIN), {
            "nombre": nombre, "tipo_suministro": "producto", **values})
        db.session.commit()
        return found.id

    def verification(self, provider_id: int, person_id: int, **values) -> dict:
        return {"proveedor_id": provider_id, "fecha": VERIFIED, "descripcion": "Lote 7 de chapa",
                "metodo": "inspeccion", "resultado": "conforme", "verificador_id": person_id,
                **values}

    def verify(self, who, data: dict, today: date = TODAY):
        return providers.verifications.create(db.session, who, data, today=today)


class VerificationServiceTestCase(Providers, ServiceBase):
    def test_a_verification_records_what_was_verified_and_how(self) -> None:
        ana, pid = self.person(), self.provider()
        nc = nonconformities.create(db.session, actor(ADMIN), {
            "descripcion": "Chapa fuera de tolerancia", "fecha_detectada": VERIFIED}).id
        created = self.verify(actor(AUDITOR), self.verification(
            pid, ana, metodo="revision_documental", resultado="no_conforme",
            no_conformidad_id=nc, comentario="Certificado sin firmar"))
        db.session.commit()
        self.assertEqual(
            (pid, VERIFIED, "Lote 7 de chapa", "revision_documental", "no_conforme", ana, nc,
             "Certificado sin firmar"),
            (created.proveedor_id, created.fecha, created.descripcion, created.metodo.name,
             created.resultado.name, created.verificador_id, created.no_conformidad_id,
             created.comentario))
        self.assertEqual("Revisión documental", created.metodo.value)
        self.assertEqual((7, 7), (created.created_by_id, created.updated_by_id))
        row = [r for r in self.audit_rows() if r.entity_type == "verificaciones_proveedor"][-1]
        self.assertEqual("create", row.action)
        listed = providers.verifications.list_(db.session, actor(OPERATIVO), proveedor_id=pid)
        self.assertEqual([created.id], [v.id for v in listed])
        self.assertEqual([], providers.verifications.list_(
            db.session, actor(OPERATIVO), proveedor_id=pid + 1))

    def test_a_verification_keeps_its_rules(self) -> None:
        ana, pid = self.person(), self.provider()
        eva = self.person("Eva", activo=False)
        good = self.verification(pid, ana)
        for name, change, message in (
            ("future", {"fecha": date(2026, 10, 19)}, providers.VERIFIED_IN_FUTURE),
            ("no text", {"descripcion": "  "}, None),
            ("method", {"metodo": "magia"}, None),
            ("result", {"resultado": "quizás"}, None),
            ("no person", {"verificador_id": None}, None),
            ("inactive person", {"verificador_id": eva}, None),
            ("unknown provider", {"proveedor_id": 999}, providers.UNKNOWN_PROVIDER),
            ("unknown nonconformity", {"no_conformidad_id": 999},
             providers.UNKNOWN_NONCONFORMITY),
        ):
            with self.subTest(name), self.assertRaises(ValidationError) as caught:
                self.verify(actor(ADMIN), good | change)
            if message:
                self.assertEqual(message, caught.exception.message)
            db.session.rollback()
        self.assertEqual(0, VerificacionProveedor.query.count())
        # A blocked provider is verified too; today itself is allowed.
        providers.block(db.session, actor(ADMIN), pid, "Incumple", today=TODAY)
        created = self.verify(actor(ADMIN), good | {"fecha": TODAY})
        db.session.commit()
        other = self.provider("Otro")
        with self.assertRaises(ValidationError) as caught:
            providers.verifications.update(db.session, actor(ADMIN), created.id,
                                           {"proveedor_id": other}, today=TODAY)
        self.assertEqual(providers.VERIFICATION_PROVIDER_FIXED, caught.exception.message)
        unchanged = providers.verifications.update(db.session, actor(ADMIN), created.id,
                                                   {"descripcion": "Lote 7 de chapa"}, today=TODAY)
        self.assertEqual(created.updated_at, unchanged.updated_at)  # a no-op writes nothing

    def test_the_nonconformity_follows_the_read_grant_of_nonconformities(self) -> None:
        ana, pid = self.person(), self.provider()
        nc = nonconformities.create(db.session, actor(ADMIN), {
            "descripcion": "Chapa", "fecha_detectada": VERIFIED}).id
        created = self.verify(actor(ADMIN), self.verification(pid, ana, no_conformidad_id=nc))
        db.session.commit()
        with _without_read(Resource.NONCONFORMITIES, ADMIN):
            with self.assertRaises(PermissionDenied):
                self.verify(actor(ADMIN), self.verification(pid, ana, no_conformidad_id=nc))
            with self.assertRaises(PermissionDenied):
                providers.verifications.update(db.session, actor(ADMIN), created.id,
                                               {"no_conformidad_id": None}, today=TODAY)
            db.session.rollback()
            # The other fields are written and the hidden link is kept.
            kept = providers.verifications.update(db.session, actor(ADMIN), created.id,
                                                  {"comentario": "Revisado"}, today=TODAY)
            self.assertEqual((nc, "Revisado"), (kept.no_conformidad_id, kept.comentario))

    def test_the_roles_follow_the_providers_policy_and_a_delete_needs_a_reason(self) -> None:
        ana, pid = self.person(), self.provider()
        created = self.verify(actor(AUDITOR), self.verification(pid, ana))
        db.session.commit()
        for who in (actor(OPERATIVO), actor(ADMIN, "mcp", scopes={"read"})):
            with self.subTest(who=who.role.name, channel=who.channel), \
                    self.assertRaises(PermissionDenied):
                self.verify(who, self.verification(pid, ana))
            db.session.rollback()
        self.assertEqual(1, len(providers.verifications.list_(db.session, actor(OPERATIVO))))
        with self.assertRaises(PermissionDenied):
            providers.verifications.delete(db.session, actor(AUDITOR), created.id)
        with self.assertRaises(NotFound):
            providers.verifications.delete(db.session, actor(ADMIN), 999)
        providers.verifications.delete(db.session, actor(ADMIN), created.id)
        db.session.commit()
        row = [r for r in self.audit_rows() if r.entity_type == "verificaciones_proveedor"][-1]
        self.assertEqual(("delete", "Motivo de prueba"), (row.action, row.motivo))
        self.assertEqual(0, VerificacionProveedor.query.count())

    def test_a_provider_with_verifications_is_not_deleted(self) -> None:
        ana, pid = self.person(), self.provider()
        self.verify(actor(ADMIN), self.verification(pid, ana))
        db.session.commit()
        with self.assertRaises(Conflict) as caught:
            providers.providers.delete(db.session, actor(ADMIN), pid)
        self.assertEqual(providers.HAS_VERIFICATIONS, caught.exception.message)

    def test_evaluations_and_decisions_still_work_beside_verifications(self) -> None:
        ana, pid = self.person(), self.provider()
        self.verify(actor(ADMIN), self.verification(pid, ana))
        evaluation = providers.evaluations.create(db.session, actor(ADMIN), {
            "proveedor_id": pid, "fecha": VERIFIED, "evaluador_id": ana, "calidad": 4, "plazo": 4,
            "servicio": 4, "documentacion": 4}, today=TODAY)
        approved = providers.approve(db.session, actor(ADMIN), pid, today=TODAY)
        self.assertEqual((EstadoProveedor.aprobado, 4), (approved.estado, evaluation.calidad))


class StatusHistoryServiceTestCase(Providers, ServiceBase):
    def test_every_decision_adds_an_immutable_history_line(self) -> None:
        pid = self.provider()
        providers.approve(db.session, actor(ADMIN), pid, today=date(2026, 10, 1), motivo=" Ok ")
        providers.condition(db.session, actor(ADMIN), pid, "Pide auditoría", today=date(2026, 10, 5))
        providers.block(db.session, actor(ADMIN), pid, "Incumple", today=TODAY)
        db.session.commit()
        lines = providers.status_history(db.session, pid)  # the newest first
        self.assertEqual(
            [("condicionado", "bloqueado", TODAY, "Incumple"),
             ("aprobado", "condicionado", date(2026, 10, 5), "Pide auditoría"),
             ("pendiente", "aprobado", date(2026, 10, 1), "Ok")],
            [(l.estado_anterior.name, l.estado_nuevo.name, l.fecha, l.motivo) for l in lines])
        self.assertEqual("user7", lines[0].autor)
        self.assertEqual((7, 7), (lines[0].created_by_id, lines[0].updated_by_id))
        self.assertEqual(3, len([r for r in self.audit_rows()
                                 if r.entity_type == "historial_estado_proveedor"]))
        db.session.info[self.audit._SUSPEND_GUARD] = True  # reach the model's own refusal
        lines[0].motivo = "Cambiado"
        with self.assertRaises(ValueError):
            db.session.flush()
        db.session.rollback()
        db.session.delete(providers.status_history(db.session, pid)[0])
        with self.assertRaises(ValueError):
            db.session.flush()
        db.session.rollback()

    def test_a_refused_decision_adds_no_line_and_old_decisions_have_no_backfill(self) -> None:
        pid = self.provider()
        providers.approve(db.session, actor(ADMIN), pid, today=TODAY)
        db.session.commit()
        with self.assertRaises(ValidationError):
            providers.approve(db.session, actor(ADMIN), pid, today=TODAY)
        with self.assertRaises(ValidationError):
            providers.block(db.session, actor(ADMIN), pid, "  ", today=TODAY)
        db.session.rollback()
        self.assertEqual(1, len(providers.status_history(db.session, pid)))
        # A provider decided before this revision: its state came from a core insert.
        old = db.session.execute(Proveedor.__table__.insert().values(
            nombre="Antiguo", tipo_suministro="producto", estado="aprobado",
            fecha_estado=date(2026, 1, 1)))
        db.session.commit()
        self.assertEqual([], providers.status_history(db.session, old.inserted_primary_key[0]))

    def test_a_deleted_provider_takes_its_lines_and_keeps_them_in_the_audit_snapshot(self) -> None:
        pid = self.provider()
        providers.block(db.session, actor(ADMIN), pid, "Incumple", today=TODAY)
        db.session.commit()
        providers.providers.delete(db.session, actor(ADMIN), pid)
        db.session.commit()
        self.assertEqual(0, HistorialEstadoProveedor.query.count())
        row = [r for r in self.audit_rows()
               if r.entity_type == "proveedores" and r.action == "delete"][-1]
        self.assertIn("historial_estados", row.before)
        self.assertEqual("Incumple", row.before["historial_estados"][0]["motivo"])


class ProcessFlagServiceTestCase(Providers, ServiceBase):
    def test_the_control_flag_is_derived_from_the_suppliers_that_cite_the_process(self) -> None:
        compras = process_operations.create(db.session, actor(ADMIN), {"proceso": "Compras"})
        ventas = process_operations.create(db.session, actor(ADMIN), {"proceso": "Ventas"})
        db.session.commit()
        pid = self.provider(procesos=[compras.id_proceso])
        self.assertEqual([pid], process_operations.provider_ids(db.session, compras.id_proceso))
        self.assertEqual([], process_operations.provider_ids(db.session, ventas.id_proceso))

    def test_the_flag_is_no_longer_written(self) -> None:
        for data in ({"proceso": "P", "control_proveedor": True},):
            with self.assertRaises(ValidationError):
                process_operations.create(db.session, actor(ADMIN), data)
            db.session.rollback()
        found = process_operations.create(db.session, actor(ADMIN), {"proceso": "P"})
        with self.assertRaises(ValidationError):
            process_operations.update(db.session, actor(ADMIN), found.id_proceso,
                                      {"control_proveedor": True})

    def test_the_derived_flag_is_ignored_when_unchanged_and_refused_when_changed(self) -> None:
        compras = process_operations.create(db.session, actor(ADMIN), {"proceso": "Compras"})
        db.session.commit()
        same = process_operations.update(db.session, actor(ADMIN), compras.id_proceso,
                                         {"control_proveedor": False, "entradas": "Pedidos"})
        self.assertEqual("Pedidos", same.entradas)
        for sent in (True, 1, None, "false"):
            with self.subTest(sent=sent), self.assertRaises(ValidationError) as caught:
                process_operations.update(db.session, actor(ADMIN), compras.id_proceso,
                                          {"control_proveedor": sent})
            self.assertIn("se deduce de los proveedores", caught.exception.message)
        self.provider(procesos=[compras.id_proceso])
        process_operations.update(db.session, actor(ADMIN), compras.id_proceso,
                                  {"control_proveedor": True})
        with self.assertRaises(ValidationError):
            process_operations.update(db.session, actor(ADMIN), compras.id_proceso,
                                      {"control_proveedor": False})

    def test_the_json_schema_dumps_the_derived_flag(self) -> None:
        from app.schemas import ProcesoOperacionSchema
        compras = process_operations.create(db.session, actor(ADMIN), {"proceso": "Compras"})
        db.session.commit()
        schema = ProcesoOperacionSchema()
        self.assertIs(False, schema.dump(compras)["control_proveedor"])
        self.provider(procesos=[compras.id_proceso])
        self.assertIs(True, schema.dump(compras)["control_proveedor"])


class ProcessFlagWriteTestCase(ProviderScreensBase):
    """A JSON client may send back the derived ``control_proveedor`` it read, never change it."""

    def test_the_derived_flag_is_accepted_when_unchanged_and_refused_when_changed(self) -> None:
        compras = self.process("Compras")
        self.login(ADMIN)
        url = f"/proceso_operacion/{compras}"
        body = self.client.get("/proceso_operacion/").get_json()[0]
        self.assertIs(False, body["control_proveedor"])
        self.assertEqual(200, self.client.put(url, json={"proceso": body["proceso"], "control_proveedor": body["control_proveedor"], "entradas": "x"}).status_code)
        refused = self.client.put(url, json={"control_proveedor": True})
        self.assertEqual(422, refused.status_code)
        self.assertIn("se deduce de los proveedores que citan el proceso", str(refused.get_json()))
        self.provider(procesos=[compras])
        body = self.client.get("/proceso_operacion/").get_json()[0]
        self.assertIs(True, body["control_proveedor"])
        self.assertEqual(200, self.client.put(url, json={"control_proveedor": True}).status_code)
        self.assertEqual(422, self.client.put(url, json={"control_proveedor": False}).status_code)
        with self.app.app_context():
            from app.models import ProcesoOperacion
            self.assertEqual("x", db.session.get(ProcesoOperacion, compras).entradas)


class VerificationScreensTestCase(ProviderScreensBase):
    FORM = {"fecha": "2026-10-10", "descripcion": "Lote 7 de chapa", "metodo": "ensayo",
            "resultado": "no_conforme", "comentario": "Dureza fuera de rango"}

    def form(self, **values) -> dict:
        return self.FORM | {"verificador_id": str(self.eva)} | values

    def test_a_supplier_page_lists_adds_edits_and_deletes_verifications(self) -> None:
        pid = self.provider()
        nc = self.nonconformity(pid)
        self.login(AUDITOR)
        page = self.html(f"{BASE}/{pid}")
        self.assertIn("Verificaciones del suministro", page)
        self.assertIn("Sin verificaciones todavía.", page)
        self.assertIn(f'href="{BASE}/{pid}/verificaciones/nueva"', page)
        form = self.html(f"{BASE}/{pid}/verificaciones/nueva")
        for text in ("Revisión documental", "Certificado del proveedor", "Eva Ruiz",
                     f"N.º {nc}"):
            self.assertIn(text, form)
        self.assertIn('value="2026-10-18"', form)  # starts on today
        self.post(f"{BASE}/{pid}/verificaciones/nueva",
                  self.form(no_conformidad_id=str(nc)), expect=f"{BASE}/{pid}")
        self.assertIn(("success", "Verificación registrada."), self.flashes())
        page = self.html(f"{BASE}/{pid}")
        row = re.search(r'<tr id="verificacion-\d+">.*?</tr>', page, re.S).group(0)
        for text in ("10/10/2026", "Lote 7 de chapa", "Ensayo", "No conforme", "Eva Ruiz",
                     "Dureza fuera de rango", f'href="/no_conformidades/{nc}"'):
            self.assertIn(text, row)
        with self.app.app_context():
            found = VerificacionProveedor.query.one()
            vid = found.id
            self.assertEqual((pid, nc, self.eva), (found.proveedor_id, found.no_conformidad_id,
                                                   found.verificador_id))
        self.post(f"{BASE}/{pid}/verificaciones/{vid}/editar",
                  self.form(resultado="conforme", no_conformidad_id=""), expect=f"{BASE}/{pid}")
        with self.app.app_context():
            found = db.session.get(VerificacionProveedor, vid)
            self.assertEqual(("conforme", None), (found.resultado.name, found.no_conformidad_id))
        self.denied("post", f"{BASE}/{pid}/verificaciones/{vid}/eliminar")
        self.login(ADMIN)
        self.assertIn("Motivo del borrado", self.html(f"{BASE}/{pid}"))
        self.post(f"{BASE}/{pid}/verificaciones/{vid}/eliminar", expect=f"{BASE}/{pid}")
        with self.app.app_context():
            self.assertEqual(0, VerificacionProveedor.query.count())
            row = AuditLog.query.filter_by(entity_type="verificaciones_proveedor",
                                           action="delete").one()
            self.assertEqual("Motivo de prueba", row.motivo)

    def test_a_refused_verification_keeps_what_was_typed_and_operativos_only_read(self) -> None:
        pid = self.provider()
        self.login(ADMIN)
        html = self.rerendered(f"{BASE}/{pid}/verificaciones/nueva",
                               self.form(fecha="2026-10-19"))
        self.assertIn("La fecha de la verificación no puede ser futura.", html)
        self.assertIn("Lote 7 de chapa", html)
        self.assertIn("Dureza fuera de rango", html)
        with self.app.app_context():
            self.assertEqual(0, VerificacionProveedor.query.count())
        self.login(OPERATIVO)
        page = self.html(f"{BASE}/{pid}")
        self.assertNotIn("/verificaciones/nueva", page)
        self.denied("get", f"{BASE}/{pid}/verificaciones/nueva")

    def test_a_verification_of_another_provider_is_a_404_and_blocks_the_delete(self) -> None:
        one, two = self.provider(), self.provider("Otro")
        self.login(ADMIN)
        self.post(f"{BASE}/{one}/verificaciones/nueva", self.form(), expect=f"{BASE}/{one}")
        with self.app.app_context():
            vid = VerificacionProveedor.query.one().id
        self.assertEqual(404, self.client.get(f"{BASE}/{two}/verificaciones/{vid}/editar").status_code)
        page = self.html(f"{BASE}/{one}")
        self.assertNotIn(f'action="{BASE}/{one}/eliminar"', page)  # it is verified
        self.assertIn(f'action="{BASE}/{two}/eliminar"', self.html(f"{BASE}/{two}"))

    def test_the_picker_and_the_link_follow_the_nonconformity_read_grant(self) -> None:
        pid = self.provider()
        nc = self.nonconformity(pid)
        self.login(ADMIN)
        self.post(f"{BASE}/{pid}/verificaciones/nueva",
                  self.form(no_conformidad_id=str(nc)), expect=f"{BASE}/{pid}")
        with self.app.app_context():
            vid = VerificacionProveedor.query.one().id
        with _without_read(Resource.NONCONFORMITIES, ADMIN):
            form = self.html(f"{BASE}/{pid}/verificaciones/{vid}/editar")
            self.assertNotIn('name="no_conformidad_id"', form)
            self.post(f"{BASE}/{pid}/verificaciones/{vid}/editar",
                      self.form(comentario="Revisada"), expect=f"{BASE}/{pid}")
        with self.app.app_context():
            found = db.session.get(VerificacionProveedor, vid)
            self.assertEqual((nc, "Revisada"), (found.no_conformidad_id, found.comentario))

    def test_the_page_shows_the_state_history_of_the_decisions(self) -> None:
        pid = self.provider()
        self.login(ADMIN)
        self.assertIn("Sin decisiones todavía.", self.html(f"{BASE}/{pid}"))
        self.post(f"{BASE}/{pid}/aprobar", {"motivo": "Homologado"}, expect=f"{BASE}/{pid}")
        self.post(f"{BASE}/{pid}/bloquear", {"motivo": "Incumple plazos"}, expect=f"{BASE}/{pid}")
        page = self.html(f"{BASE}/{pid}")
        history = page.split('id="historial-estados"')[1]
        rows = re.findall(r"<tr>.*?</tr>", history.split("</table>")[0], re.S)
        body = [" ".join(re.sub(r"<[^>]+>", " ", row).split()) for row in rows[1:]]
        self.assertEqual(2, len(body))
        self.assertIn("Aprobado Bloqueado", body[0])  # the newest first
        self.assertIn("Incumple plazos", body[0])
        self.assertIn("Ana Pérez", body[0])  # the administrator's own person
        self.assertIn("Pendiente Aprobado", body[1])
        self.login(OPERATIVO)  # every role reads it
        self.assertIn("Incumple plazos", self.html(f"{BASE}/{pid}"))


class ProcessFlagScreensTestCase(ProviderScreensBase):
    def test_the_process_page_derives_the_flag_and_the_form_no_longer_offers_it(self) -> None:
        compras = self.process("Compras")
        self.login(ADMIN)
        page = self.html(f"/procesos/{compras}")
        self.assertRegex(page, r"Control de proveedores externos.*?No")
        self.provider(procesos=[compras])
        page = self.html(f"/procesos/{compras}")
        self.assertRegex(re.sub(r"\s+", " ", page), r"Control de proveedores externos</span>"
                                                    r"<span class=\"list__secondary\">\s*Sí")
        form = self.html(f"/procesos/{compras}/editar")
        self.assertNotIn('name="control_proveedor"', form)
        self.assertNotIn("Requiere control de proveedores externos", form)
        # A posted value is ignored and the process still saves.
        self.post(f"/procesos/{compras}/editar", {
            "proceso": "Compras", "tipo": "", "responsable_id": "", "entradas": "Pedidos",
            "salidas": "", "recursos": "", "criterio_calidad": "", "criterios_aceptacion": "",
            "control_proveedor": "y", "no_conformidad": ""}, expect=f"/procesos/{compras}")
        with self.app.app_context():
            from app.models import ProcesoOperacion
            found = db.session.get(ProcesoOperacion, compras)
            self.assertEqual(("Pedidos", False), (found.entradas, found.control_proveedor))


class McpTestCase(McpDbCase):
    def seed_provider_and_person(self) -> None:
        self.seed("evaluaciones_proveedor")

    async def test_verifications_are_a_module_and_the_provider_reads_back_its_history(self) -> None:
        who = mcp_actor(ADMIN)
        modules = await self.call(who, "qms_modules")
        found = {m["slug"]: m for m in modules.structured_content["modules"]}
        self.assertEqual({"proveedor_id", "fecha", "descripcion", "metodo", "resultado",
                          "verificador_id", "no_conformidad_id", "comentario"},
                         {f["name"] for f in found["verificaciones_proveedor"]["fields"]})
        self.assertEqual({"read": True, "create": True, "update": True},
                         found["verificaciones_proveedor"]["permissions"])
        self.seed_provider_and_person()
        created = await self.call(who, "qms_create", {
            "module": "verificaciones_proveedor", "data": {
                "proveedor_id": 1, "fecha": "2026-10-01", "descripcion": "Lote 1",
                "metodo": "certificado", "resultado": "conforme", "verificador_id": 1}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual(("Certificado del proveedor", "Conforme"), (
            created.structured_content["metodo"], created.structured_content["resultado"]))
        listed = await self.call(who, "qms_list", {"module": "verificaciones_proveedor",
                                                   "filters": {"proveedor_id": 1}})
        self.assertEqual(1, listed.structured_content["total"])
        future = await self.call(who, "qms_create", {
            "module": "verificaciones_proveedor", "data": {
                "proveedor_id": 1, "fecha": "2999-01-01", "descripcion": "Lote 2",
                "metodo": "otro", "resultado": "conforme", "verificador_id": 1}})
        self.assertTrue(future.is_error)
        self.assertIn("no puede ser futura", future.content[0].text)
        providers.block(db.session, SYSTEM, 1, "Incumple", today=date(2026, 10, 2))
        db.session.commit()
        shown = await self.call(who, "qms_get", {"module": "proveedores", "id": 1})
        (line,) = shown.structured_content["historial_estados"]
        self.assertEqual(("Pendiente", "Bloqueado", "2026-10-02", "Incumple"), (
            line["estado_anterior"], line["estado_nuevo"], line["fecha"], line["motivo"]))

    async def test_the_nonconformity_link_needs_its_read_grant_in_the_tools(self) -> None:
        who = mcp_actor(ADMIN)
        self.seed_provider_and_person()
        nc = self.seed("no_conformidades")
        created = await self.call(who, "qms_create", {
            "module": "verificaciones_proveedor", "data": {
                "proveedor_id": 1, "fecha": "2026-10-01", "descripcion": "Lote 1",
                "metodo": "otro", "resultado": "no_conforme", "verificador_id": 1,
                "no_conformidad_id": nc}})
        self.assertEqual(nc, created.structured_content["no_conformidad_id"])
        with _without_read(Resource.NONCONFORMITIES, ADMIN):
            shown = await self.call(who, "qms_get", {"module": "verificaciones_proveedor",
                                                     "id": created.structured_content["id"]})
            self.assertNotIn("no_conformidad_id", shown.structured_content)
            refused = await self.call(who, "qms_update", {
                "module": "verificaciones_proveedor", "id": created.structured_content["id"],
                "data": {"no_conformidad_id": None}})
            self.assertTrue(refused.is_error)

    async def test_the_process_module_derives_the_flag_and_no_longer_writes_it(self) -> None:
        who = mcp_actor(ADMIN)
        process = self.seed("procesos")
        fields = {f["name"] for m in (await self.call(who, "qms_modules")).structured_content[
            "modules"] if m["slug"] == "procesos" for f in m["fields"]}
        self.assertNotIn("control_proveedor", fields)
        shown = await self.call(who, "qms_get", {"module": "procesos", "id": process})
        self.assertIs(False, shown.structured_content["control_proveedor"])
        refused = await self.call(who, "qms_update", {"module": "procesos", "id": process,
                                                      "data": {"control_proveedor": True}})
        self.assertTrue(refused.is_error)
        await self.call(who, "qms_create", {"module": "proveedores", "data": {
            "nombre": "Aceros", "tipo_suministro": "producto", "procesos": [process]}})
        shown = await self.call(who, "qms_get", {"module": "procesos", "id": process})
        self.assertIs(True, shown.structured_content["control_proveedor"])


# -- D18: «Proponer mejora» and the effectiveness trend -------------------------------------


class Sources:
    """The five records an improvement can cite, created through their services."""

    def sources(self, session, eva: int) -> dict[str, int]:
        nc = nonconformities.create(session, SYSTEM, {
            "descripcion": "Lote con rebabas", "fecha_detectada": date(2026, 10, 12)})
        audit = audits.create(session, SYSTEM, {
            "area_auditada": "Compras", "fecha": date(2026, 10, 1), "auditor": "Luis",
            "resultado": "Correcta"}, today=date(2026, 12, 31))
        finding = audit_findings.create(session, SYSTEM, {
            "auditoria_id": audit.id, "tipo": "observacion", "descripcion": "Registro sin firmar"})
        review = mr.reviews.create(session, SYSTEM, {
            "fecha": date(2026, 7, 10), "periodo_desde": date(2026, 4, 1),
            "periodo_hasta": date(2026, 6, 30), "asistente_ids": []})
        action = mr.actions.create(session, SYSTEM, {
            "revision_id": review.id, "tipo": "mejora", "descripcion": "Automatizar pedidos",
            "responsable_id": eva, "fecha_limite": date(2026, 12, 31)}, today=TODAY)
        opportunity = risks.opportunities.create(session, SYSTEM, {
            "titulo": "Nuevo mercado", "descripcion": "Entrar en Portugal", "origen": "interno",
            "responsable_id": eva}, today=TODAY)
        objective = quality_objectives.objectives.create(session, SYSTEM, {
            "titulo": "Entregas a tiempo", "indicador": "% a tiempo", "meta": 95,
            "sentido": "mayor_igual", "responsable_id": eva, "fecha_inicio": date(2026, 1, 1),
            "fecha_limite": date(2026, 12, 31), "frecuencia": "mensual"})
        session.commit()
        return {"no_conformidad_id": nc.id, "hallazgo_id": finding.id,
                "accion_revision_id": action.id, "oportunidad_id": opportunity.id,
                "objetivo_id": objective.id}


TEXTS = {"no_conformidad_id": "Lote con rebabas", "hallazgo_id": "Registro sin firmar",
         "accion_revision_id": "Automatizar pedidos", "oportunidad_id": "Nuevo mercado",
         "objetivo_id": "Entregas a tiempo"}
ORIGINS = {"no_conformidad_id": "no_conformidad", "hallazgo_id": "auditoria",
           "accion_revision_id": "revision_direccion", "oportunidad_id": "oportunidad",
           "objetivo_id": "objetivo"}


class ProposeServiceTestCase(Sources, ServiceBase):
    def setUp(self) -> None:
        super().setUp()
        self.eva = people.create(db.session, SYSTEM, {"nombre": "Eva"}).id
        db.session.commit()
        self.made = self.sources(db.session, self.eva)

    def test_each_source_creates_its_linked_improvement_prefilled(self) -> None:
        for column, source_id in self.made.items():
            with self.subTest(column=column):
                created = improvements.propose(db.session, actor(ADMIN), column, source_id,
                                               today=TODAY)
                db.session.commit()
                self.assertEqual(
                    (TEXTS[column], ORIGINS[column], source_id, TODAY, "propuesta"),
                    (created.descripcion, created.origen.name, getattr(created, column),
                     created.fecha_identificacion, created.estado.name))
                self.assertIsNone(created.responsable_id)  # the user has no person
        self.assertEqual(5, Mejora.query.count())
        self.assertEqual(5, len([r for r in self.audit_rows() if r.entity_type == "mejoras"]))

    def test_the_owner_is_the_users_person_when_there_is_one_and_active(self) -> None:
        from app.models import RoleEnum, User
        user = User(username="ana", password="x", role=RoleEnum.OPERATIVO)
        db.session.add(user)
        db.session.flush()
        ana = people.create(db.session, SYSTEM, {"nombre": "Ana", "user_id": user.id}).id
        db.session.commit()
        column = "no_conformidad_id"
        created = improvements.propose(db.session, actor(OPERATIVO, user_id=user.id), column,
                                       self.made[column], today=TODAY)
        self.assertEqual(ana, created.responsable_id)
        improvements.cancel(db.session, actor(ADMIN), created.id_mejora, motivo="Duplicada", today=TODAY)
        people.update(db.session, SYSTEM, ana, {"activo": False})
        db.session.commit()
        again = improvements.propose(db.session, actor(OPERATIVO, user_id=user.id), column,
                                     self.made[column], today=TODAY)
        self.assertIsNone(again.responsable_id)  # an inactive person is never chosen

    def test_a_source_in_a_state_without_sense_or_unreadable_is_refused(self) -> None:
        cancelled = nonconformities.create(db.session, SYSTEM, {
            "descripcion": "Duplicada", "fecha_detectada": date(2026, 10, 12)})
        nonconformities.cancel(db.session, actor(ADMIN), cancelled.id, "Duplicada",
                               today=TODAY)
        db.session.commit()
        with self.assertRaises(ValidationError) as caught:
            improvements.propose(db.session, actor(ADMIN), "no_conformidad_id", cancelled.id,
                                 today=TODAY)
        self.assertIn("cancelada", caught.exception.message)
        self.assertFalse(improvements.may_propose(actor(ADMIN), "no_conformidad_id", cancelled))
        with self.assertRaises(NotFound):
            improvements.propose(db.session, actor(ADMIN), "no_conformidad_id", 999, today=TODAY)
        with self.assertRaises(ValidationError):
            improvements.propose(db.session, actor(ADMIN), "origen", 1, today=TODAY)
        with _without_read(Resource.NONCONFORMITIES, ADMIN), \
                self.assertRaises(PermissionDenied):
            improvements.propose(db.session, actor(ADMIN), "no_conformidad_id",
                                 self.made["no_conformidad_id"], today=TODAY)
        with self.assertRaises(PermissionDenied):
            improvements.propose(db.session, actor(ADMIN, scopes={"read"}), "no_conformidad_id",
                                 self.made["no_conformidad_id"], today=TODAY)
        self.assertEqual(0, Mejora.query.count())


class ProposeFromCancelledAuditTestCase(Sources, ServiceBase):
    def test_a_finding_of_a_cancelled_audit_is_refused(self) -> None:
        from app.models import EstadoAuditoriaEnum, HallazgoAuditoria
        eva = people.create(db.session, SYSTEM, {"nombre": "Eva"}).id
        db.session.commit()
        made = self.sources(db.session, eva)
        finding = db.session.get(HallazgoAuditoria, made["hallazgo_id"])
        audits.update(db.session, SYSTEM, finding.auditoria_id,
                      {"estado": EstadoAuditoriaEnum.CANCELADA}, today=TODAY)
        db.session.commit()
        with self.assertRaises(ValidationError) as caught:
            improvements.propose(db.session, actor(ADMIN), "hallazgo_id", finding.id, today=TODAY)
        self.assertIn("cancelada", caught.exception.message)
        self.assertFalse(improvements.may_propose(actor(ADMIN), "hallazgo_id", finding,
                                                  session=db.session))
        self.assertEqual(0, Mejora.query.count())


class ProposeOnceTestCase(Sources, ServiceBase):
    """A source has at most one open improvement: a second proposal opens that one."""

    def setUp(self) -> None:
        super().setUp()
        self.eva = people.create(db.session, SYSTEM, {"nombre": "Eva"}).id
        db.session.commit()
        self.made = self.sources(db.session, self.eva)
        self.column = "no_conformidad_id"

    def propose(self):
        return improvements.propose(db.session, actor(ADMIN), self.column, self.made[self.column],
                                    today=TODAY)

    def test_proposing_twice_returns_the_open_improvement_without_a_duplicate(self) -> None:
        first = self.propose()
        db.session.commit()
        self.assertEqual(first.id_mejora, improvements.open_for(
            db.session, self.column, self.made[self.column]).id_mejora)
        self.assertEqual(first.id_mejora, self.propose().id_mejora)
        db.session.commit()
        self.assertEqual(1, Mejora.query.count())
        self.assertEqual(1, len([r for r in self.audit_rows() if r.entity_type == "mejoras"]))

    def test_a_cancelled_improvement_allows_a_new_proposal(self) -> None:
        first = self.propose()
        improvements.cancel(db.session, actor(ADMIN), first.id_mejora, motivo="Duplicada", today=TODAY)
        db.session.commit()
        self.assertIsNone(improvements.open_for(db.session, self.column, self.made[self.column]))
        second = self.propose()
        db.session.commit()
        self.assertNotEqual(first.id_mejora, second.id_mejora)
        self.assertEqual(2, Mejora.query.count())

    def test_an_effectiveness_reviewed_improvement_allows_a_new_proposal(self) -> None:
        luis = people.create(db.session, SYSTEM, {"nombre": "Luis"}).id
        db.session.execute(Mejora.__table__.insert().values(
            descripcion="Ya revisada", origen="no_conformidad", responsable_id=self.eva,
            fecha_identificacion=date(2026, 1, 1), estado="eficacia_revisada",
            aprobado_por_id=self.eva, fecha_aprobacion=date(2026, 1, 2),
            fecha_implementacion=date(2026, 2, 1), eficacia="eficaz",
            fecha_eficacia=date(2026, 3, 1), revisor_eficacia_id=luis,
            comentario_eficacia="x", **{self.column: self.made[self.column]}))
        db.session.commit()
        self.assertIsNone(improvements.open_for(db.session, self.column, self.made[self.column]))
        second = self.propose()
        db.session.commit()
        self.assertEqual(("propuesta", 2), (second.estado.name, Mejora.query.count()))

    def test_other_sources_are_independent(self) -> None:
        self.propose()
        other = improvements.propose(db.session, actor(ADMIN), "oportunidad_id",
                                     self.made["oportunidad_id"], today=TODAY)
        db.session.commit()
        self.assertEqual(2, Mejora.query.count())
        self.assertEqual("oportunidad", other.origen.name)


class TrendData:
    """Improvements implemented on known days (the people 1 and 2 exist)."""

    def improvement(self, implemented: date, result: str | None = None) -> None:
        values = dict(descripcion=f"Mejora {implemented}", origen="otro", responsable_id=1,
                      fecha_identificacion=date(2025, 1, 1), estado="implantada",
                      aprobado_por_id=1, fecha_aprobacion=date(2025, 1, 2),
                      fecha_implementacion=implemented)
        if result:
            values |= dict(estado="eficacia_revisada", eficacia=result, fecha_eficacia=implemented,
                           revisor_eficacia_id=2, comentario_eficacia="x")
        db.session.execute(Mejora.__table__.insert().values(**values))
        db.session.commit()

    def seed_trend(self) -> None:
        for implemented, result in (
                (date(2025, 12, 31), "eficaz"), (date(2026, 2, 10), "eficaz"),
                (date(2026, 3, 20), "no_eficaz"), (date(2026, 5, 5), None),
                (date(2026, 6, 30), "eficaz")):
            self.improvement(implemented, result)
        db.session.execute(Mejora.__table__.insert().values(
            descripcion="Sin implantar", origen="otro", fecha_identificacion=date(2026, 1, 1),
            estado="propuesta"))
        db.session.commit()


class TrendTestCase(TrendData, ServiceBase):
    def setUp(self) -> None:
        super().setUp()
        for name in ("Ana", "Eva"):
            db.session.execute(Person.__table__.insert().values(nombre=name, activo=True))
        db.session.commit()

    def test_the_trend_counts_by_year_and_quarter_with_the_effectiveness_rate(self) -> None:
        self.seed_trend()
        trend = improvements.trend(db.session, actor(OPERATIVO))
        quarters = [(q["anio"], q["trimestre"], q["implantadas"], q["eficaces"],
                     q["no_eficaces"], q["pendientes"], q["tasa_eficacia"])
                    for q in trend["trimestres"]]
        self.assertEqual([(2025, 4, 1, 1, 0, 0, 100.0), (2026, 1, 2, 1, 1, 0, 50.0),
                          (2026, 2, 2, 1, 0, 1, 100.0)], quarters)
        years = [(y["anio"], y["implantadas"], y["eficaces"], y["no_eficaces"], y["pendientes"],
                  y["tasa_eficacia"]) for y in trend["anios"]]
        self.assertEqual([(2025, 1, 1, 0, 0, 100.0), (2026, 4, 2, 1, 1, 66.7)], years)

    def test_a_period_without_reviews_has_no_rate_and_an_empty_register_no_rows(self) -> None:
        self.assertEqual({"trimestres": [], "anios": []},
                         improvements.trend(db.session, actor(OPERATIVO)))
        self.improvement(date(2026, 2, 10))
        (quarter,) = improvements.trend(db.session, actor(OPERATIVO))["trimestres"]
        self.assertEqual((1, 0, 0, 1, None), (quarter["implantadas"], quarter["eficaces"],
                                              quarter["no_eficaces"], quarter["pendientes"],
                                              quarter["tasa_eficacia"]))
        with self.assertRaises(PermissionDenied):
            improvements.trend(db.session, actor(ADMIN, scopes={"write"}))

    def test_quarter_boundaries_fall_on_the_last_and_first_day(self) -> None:
        for day in (date(2025, 12, 31), date(2026, 1, 1), date(2026, 3, 31), date(2026, 4, 1),
                    date(2026, 9, 30), date(2026, 10, 1)):
            self.improvement(day)
        quarters = improvements.trend_of(db.session)["trimestres"]
        self.assertEqual([(2025, 4, 1), (2026, 1, 2), (2026, 2, 1), (2026, 3, 1), (2026, 4, 1)],
                         [(q["anio"], q["trimestre"], q["implantadas"]) for q in quarters])
        for until, last in ((date(2025, 12, 31), (2025, 4)), (date(2026, 1, 1), (2026, 1)),
                            (date(2026, 3, 31), (2026, 1)), (date(2026, 4, 1), (2026, 2)),
                            (date(2026, 9, 30), (2026, 3)), (date(2026, 10, 1), (2026, 4))):
            with self.subTest(until=until):
                found = improvements.trend_of(db.session, until=until)["trimestres"]
                self.assertEqual(last, (found[-1]["anio"], found[-1]["trimestre"]))
                self.assertEqual(until >= date(2026, 3, 31) and until < date(2026, 4, 1),
                                 [q["implantadas"] for q in found][-1] == 2)

    def test_quarters_keeps_the_last_ones_and_the_years_follow_them(self) -> None:
        for day in (date(2025, 12, 31), date(2026, 1, 1), date(2026, 9, 30), date(2026, 10, 1)):
            self.improvement(day)
        trend = improvements.trend_of(db.session, quarters=2)
        self.assertEqual([(2026, 3), (2026, 4)],
                         [(q["anio"], q["trimestre"]) for q in trend["trimestres"]])
        self.assertEqual([2026], [y["anio"] for y in trend["anios"]])
        both = improvements.trend_of(db.session, until=date(2026, 9, 30), quarters=1)
        self.assertEqual([(2026, 3)], [(q["anio"], q["trimestre"]) for q in both["trimestres"]])

    def test_the_yearly_totals_cover_the_whole_year_even_when_quarters_trims_it(self) -> None:
        for day in (date(2025, 2, 1), date(2025, 11, 1), date(2025, 12, 31), date(2026, 1, 15)):
            self.improvement(day)
        trend = improvements.trend_of(db.session, quarters=2)
        self.assertEqual([(2025, 4), (2026, 1)],
                         [(q["anio"], q["trimestre"]) for q in trend["trimestres"]])
        self.assertEqual([(2025, 3), (2026, 1)],
                         [(y["anio"], y["implantadas"]) for y in trend["anios"]])

    def test_the_management_review_input_carries_the_trend_next_to_the_improvements(self) -> None:
        self.seed_trend()
        found = mr.inputs(db.session, actor(AUDITOR), date(2026, 4, 1), date(2026, 6, 30),
                          today=TODAY, review=None)["mejoras"]
        self.assertEqual(2, found["total"])  # the old figures are unchanged
        self.assertEqual([(2025, 4), (2026, 1), (2026, 2)],
                         [(q["anio"], q["trimestre"]) for q in found["tendencia"]["trimestres"]])
        self.assertEqual([2025, 2026], [y["anio"] for y in found["tendencia"]["anios"]])
        # Only the quarters up to the end of the period are shown.
        early = mr.inputs(db.session, actor(AUDITOR), date(2026, 1, 1), date(2026, 3, 31),
                          today=TODAY, review=None)["mejoras"]
        self.assertEqual([(2025, 4), (2026, 1)],
                         [(q["anio"], q["trimestre"]) for q in early["tendencia"]["trimestres"]])


class ReviewInputsScreenTestCase(unittest.TestCase):
    """The minutes' improvements section shows the trend of the frozen inputs."""

    TREND = {"trimestres": [
        {"anio": 2026, "trimestre": 1, "implantadas": 2, "eficaces": 1, "no_eficaces": 1,
         "pendientes": 0, "tasa_eficacia": 50.0},
        {"anio": 2026, "trimestre": 2, "implantadas": 1, "eficaces": 0, "no_eficaces": 0,
         "pendientes": 1, "tasa_eficacia": None}],
        "anios": [{"anio": 2026, "implantadas": 3, "eficaces": 1, "no_eficaces": 1,
                   "pendientes": 1, "tasa_eficacia": 50.0}]}

    @staticmethod
    def blocks(datos):
        from app.routes.management_review_routes import input_sections
        (section,) = [s for s in input_sections(datos) if s["comentario"] == "comentario_mejora"]
        return section["bloques"]

    def test_the_trend_is_a_block_next_to_the_improvements(self) -> None:
        blocks = self.blocks({"mejoras": {"total": 3, "lista": [], "tendencia": self.TREND}})
        self.assertEqual(["Mejoras", "Tendencia de la eficacia de las mejoras"],
                         [b["titulo"] for b in blocks])
        self.assertEqual(
            [("2026 T1", "2", "1", "1", "0", "50,0 %"), ("2026 T2", "1", "0", "0", "1", "—"),
             ("Año 2026", "3", "1", "1", "1", "50,0 %")],
            [tuple(row) for row in blocks[1]["filas"]])

    def test_inputs_frozen_before_the_trend_still_render(self) -> None:
        blocks = self.blocks({"mejoras": {"total": 1, "lista": []}})
        self.assertEqual(["Mejoras"], [b["titulo"] for b in blocks])
        self.assertEqual(["Mejoras"], [b["titulo"] for b in self.blocks({})])


class ProposeScreensTestCase(Sources, ScreensBase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch("app.routes.mejora_routes.local_today", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        with self.app.app_context():
            self.made = self.sources(db.session, self.eva)
        self.pages = {
            "no_conformidad_id": f"/no_conformidades/{self.made['no_conformidad_id']}",
            "hallazgo_id": None,
            "accion_revision_id": None,
            "oportunidad_id": f"/oportunidades/{self.made['oportunidad_id']}",
            "objetivo_id": f"/objetivos-calidad/{self.made['objetivo_id']}",
        }
        with self.app.app_context():
            from app.models import AccionRevision, HallazgoAuditoria
            self.pages["hallazgo_id"] = "/auditorias/{}".format(
                db.session.get(HallazgoAuditoria, self.made["hallazgo_id"]).auditoria_id)
            self.pages["accion_revision_id"] = "/revisiones-direccion/{}".format(
                db.session.get(AccionRevision, self.made["accion_revision_id"]).revision_id)

    def test_each_source_page_offers_the_button_and_it_opens_the_new_improvement(self) -> None:
        self.login(ADMIN)
        for column, source_id in self.made.items():
            with self.subTest(column=column):
                action = f"/mejoras/proponer/{column}/{source_id}"
                self.assertIn(f'action="{action}"', self.html(self.pages[column]))
                self.assertIn("Proponer mejora", self.html(self.pages[column]))
                response = self.client.post(action)
                self.assertEqual(302, response.status_code, response.get_data(as_text=True)[:300])
                self.assertRegex(response.headers["Location"], r"^/mejoras/editar/\d+$")
                self.assertIn(("success", "Mejora propuesta a partir del registro de origen."),
                              self.flashes())
                edit = self.html(response.headers["Location"])
                self.assertIn(TEXTS[column], edit)
        with self.app.app_context():
            self.assertEqual(5, Mejora.query.count())

    def test_the_button_follows_the_state_of_the_source(self) -> None:
        self.login(ADMIN)
        with self.app.app_context():
            nonconformities.cancel(db.session, SYSTEM, self.made["no_conformidad_id"],
                                   "Duplicada", today=TODAY)
            db.session.commit()
        self.assertNotIn("/mejoras/proponer/", self.html(self.pages["no_conformidad_id"]))
        response = self.client.post(
            f"/mejoras/proponer/no_conformidad_id/{self.made['no_conformidad_id']}",
            data={"next": self.pages["no_conformidad_id"]})
        self.assertEqual(302, response.status_code)
        self.assertEqual(self.pages["no_conformidad_id"], response.headers["Location"])
        self.assertTrue(any(kind == "danger" or kind == "warning"
                            for kind, _ in self.flashes()))
        with self.app.app_context():
            self.assertEqual(0, Mejora.query.count())

    def test_the_owner_is_the_users_person(self) -> None:
        self.login(ADMIN)  # the administrator is Ana
        column = "oportunidad_id"
        response = self.client.post(f"/mejoras/proponer/{column}/{self.made[column]}")
        self.assertEqual(302, response.status_code)
        with self.app.app_context():
            self.assertEqual(self.ana, Mejora.query.one().responsable_id)

    def test_a_foreign_return_address_is_ignored(self) -> None:
        self.login(ADMIN)
        with self.app.app_context():
            nonconformities.cancel(db.session, SYSTEM, self.made["no_conformidad_id"],
                                   "Duplicada", today=TODAY)
            db.session.commit()
        for target in ("https://example.com/", "//example.com/", "mejoras"):
            response = self.client.post(
                f"/mejoras/proponer/no_conformidad_id/{self.made['no_conformidad_id']}",
                data={"next": target})
            self.assertEqual("/mejoras/", response.headers["Location"])

    def test_a_double_click_opens_the_open_improvement_instead_of_a_second_one(self) -> None:
        self.login(ADMIN)
        column = "oportunidad_id"
        action = f"/mejoras/proponer/{column}/{self.made[column]}"
        first = self.client.post(action)
        self.assertIn(("success", "Mejora propuesta a partir del registro de origen."),
                      self.flashes())
        second = self.client.post(action)
        self.assertEqual(302, second.status_code)
        self.assertEqual(first.headers["Location"], second.headers["Location"])
        self.assertIn(("info", "Ya hay una mejora abierta para este registro."), self.flashes())
        with self.app.app_context():
            (found,) = Mejora.query.all()
            improvements.cancel(db.session, actor(ADMIN), found.id_mejora, motivo="Cancelada",
                                today=TODAY)
            db.session.commit()
        third = self.client.post(action)
        self.assertNotEqual(first.headers["Location"], third.headers["Location"])
        with self.app.app_context():
            self.assertEqual(2, Mejora.query.count())

    def test_a_bad_source_column_or_a_non_numeric_id_is_a_404_without_a_row(self) -> None:
        self.login(ADMIN)
        for url in ("/mejoras/proponer/responsable_id/1", "/mejoras/proponer/id_mejora/1",
                    f"/mejoras/proponer/no_conformidad_id/abc"):
            with self.subTest(url=url):
                self.assertEqual(404, self.client.post(url).status_code)
        with self.app.app_context():
            self.assertEqual(0, Mejora.query.count())

    def test_an_operativo_cannot_propose_from_a_finding_or_a_review_action(self) -> None:
        self.login(OPERATIVO)
        for column in ("hallazgo_id", "accion_revision_id"):
            with self.subTest(column=column):
                response = self.client.post(f"/mejoras/proponer/{column}/{self.made[column]}")
                self.assertEqual(302, response.status_code)
        with self.app.app_context():
            self.assertEqual(0, Mejora.query.count())

    def test_an_unknown_source_kind_is_a_404(self) -> None:
        self.login(ADMIN)
        self.assertEqual(404, self.client.post("/mejoras/proponer/origen/1").status_code)


class TrendScreenTestCase(TrendData, ScreensBase):
    """The improvements page shows the trend table."""

    def setUp(self) -> None:
        super().setUp()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def test_the_improvements_page_shows_the_effectiveness_trend(self) -> None:
        self.seed_trend()
        self.login(OPERATIVO)
        page = self.html("/mejoras/")
        section = page.split('id="tendencia"')[1]
        text = " ".join(re.sub(r"<[^>]+>", " ", section).split())
        for expected in ("2025 T4 1 1 0 0 100,0 %", "2026 T1 2 1 1 0 50,0 %",
                         "2026 T2 2 1 0 1 100,0 %", "Año 2026 4 2 1 1 66,7 %"):
            self.assertIn(expected, text)

    def test_the_trend_is_absent_without_implemented_improvements(self) -> None:
        self.login(OPERATIVO)
        self.assertNotIn('id="tendencia"', self.html("/mejoras/"))


# -- D19: the legacy audit indicators register is read-only ------------------------------


class LegacyIndicatorsTestCase(RegisterScreensBase):
    def indicator(self) -> int:
        with self.app.app_context():
            found = audit_indicators.create(db.session, SYSTEM, {
                "area_auditoria": "Compras", "resultado": "Conforme"})
            db.session.commit()
            return found.id_auditoria

    def test_the_web_refuses_new_entries_and_edits_and_points_to_objectives(self) -> None:
        indicator = self.indicator()
        base = "/indicadores-auditoria"
        for role in (ADMIN, AUDITOR):
            self.login(role)
            for method, url in (("get", f"{base}/nuevo"), ("post", f"{base}/nuevo"),
                                ("get", f"{base}/{indicator}/editar"),
                                ("post", f"{base}/{indicator}/editar")):
                with self.subTest(role=role.name, method=method, url=url):
                    response = getattr(self.client, method)(url, data={
                        "area_auditoria": "Nueva", "fecha_auditoria": "2026-10-05",
                        "resultado": "x", "accion_correctiva": "", "indicador_desempeno": ""})
                    self.assertEqual(302, response.status_code)
                    self.assertEqual(base + "/", response.headers["Location"])
                    kind, message = self.flashes()[-1]
                    self.assertIn("objetivos de calidad", message)
        with self.app.app_context():
            found = AuditoriaIndicador.query.one()
            self.assertEqual(("Compras", "Conforme"), (found.area_auditoria, found.resultado))

    def test_the_entries_stay_readable_without_creation_or_edit_links(self) -> None:
        indicator = self.indicator()
        for role in (ADMIN, AUDITOR, OPERATIVO):
            self.login(role)
            listing = self.html("/indicadores-auditoria/")
            page = self.html(f"/indicadores-auditoria/{indicator}")
            with self.subTest(role=role.name):
                self.assertIn("Compras", listing)
                self.assertIn("Conforme", page)
                self.assertNotIn("/indicadores-auditoria/nuevo", listing)
                self.assertNotIn("/editar", listing + page)
                self.assertIn("objetivos de calidad", listing)
                self.assertEqual(role is ADMIN, "/eliminar" in page)

    def test_an_administrator_still_deletes_an_entry_with_a_reason(self) -> None:
        indicator = self.indicator()
        self.login(ADMIN)
        self.post(f"/indicadores-auditoria/{indicator}/eliminar", expect="/indicadores-auditoria/")
        with self.app.app_context():
            self.assertEqual(0, AuditoriaIndicador.query.count())
            row = AuditLog.query.filter_by(entity_type="auditorias_indicadores",
                                           action="delete").one()
            self.assertEqual("Motivo de prueba", row.motivo)

    def test_the_json_api_reads_and_deletes_but_refuses_creating_and_editing(self) -> None:
        indicator = self.indicator()
        self.login(ADMIN)
        self.assertEqual(200, self.client.get("/auditoria_indicador/").status_code)
        for call in (lambda: self.client.post("/auditoria_indicador/",
                                              json={"area_auditoria": "Nueva"}),
                     lambda: self.client.put(f"/auditoria_indicador/{indicator}",
                                             json={"resultado": "x"})):
            response = call()
            self.assertEqual(422, response.status_code)
            self.assertIn("objetivos de calidad", response.get_json()["error"])
        with self.app.app_context():
            found = AuditoriaIndicador.query.one()
            self.assertEqual("Conforme", found.resultado)
        self.assertEqual(200, self.client.delete(f"/auditoria_indicador/{indicator}").status_code)


class LegacyIndicatorsMcpTestCase(McpDbCase):
    async def test_the_module_is_read_only_and_reads_still_work(self) -> None:
        who = mcp_actor(ADMIN)
        created = audit_indicators.create(db.session, SYSTEM, {"area_auditoria": "Compras"})
        db.session.commit()
        modules = await self.call(who, "qms_modules")
        found = {m["slug"]: m for m in modules.structured_content["modules"]}["indicadores_auditoria"]
        self.assertEqual({"read": True, "create": False, "update": False}, found["permissions"])
        self.assertEqual([], found["fields"])
        self.assertIn("objetivos_calidad", found["label"])
        for tool, arguments in (
                ("qms_create", {"module": "indicadores_auditoria",
                                "data": {"area_auditoria": "Nueva"}}),
                ("qms_update", {"module": "indicadores_auditoria", "id": created.id_auditoria,
                                "data": {"resultado": "x"}})):
            refused = await self.call(who, tool, arguments)
            self.assertTrue(refused.is_error)
            self.assertIn("solo lectura", refused.content[0].text)
            self.assertIn("objetivos de calidad", refused.content[0].text)
        listed = await self.call(who, "qms_list", {"module": "indicadores_auditoria"})
        self.assertEqual(1, listed.structured_content["total"])
        shown = await self.call(who, "qms_get", {"module": "indicadores_auditoria",
                                                 "id": created.id_auditoria})
        self.assertEqual("Compras", shown.structured_content["area_auditoria"])
