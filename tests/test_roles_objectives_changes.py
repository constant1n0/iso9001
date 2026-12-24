"""Roles, objectives and changes: the three gaps of clauses 5.3, 6.2 and 6.3 (T7).

D12 (5.3): a role cites the processes it is responsible for, and keeps its responsibilities and
authorities as separate list items (the old free text stays, read-only).
D13 (6.2): a quality objective has planned actions with an owner, a due date, a state and a
result, and cites the quality policy version it supports and the risks and opportunities it
addresses.
D14 (6.3): an affected document of a QMS change can cite the revision that implements it, and
each change of the planned date is kept with its previous value, date, person and reason.

Every service test runs with the audit flush guard (``ScreensBase``); the screens and the MCP
tools are checked through their public interfaces.
"""

from __future__ import annotations

import re
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from test_audit_screens import ADMIN, AUDITOR, OPERATIVO, SYSTEM
from test_change_screens import CHANGE_FORM, TODAY, ChangeScreensBase
from test_delete_forms import _PostForms
from test_nonconformity_links_screens import _without_read

from app.extensions import db
from app.models import (AuditLog, CambioSGC, Document, DocumentCategory, DocumentRevision,
                        HistorialFechaPrevista, ObjetivoCalidad, RolResponsabilidad,
                        cambio_documentos)
from app.services import (audit, process_operations, qms_changes, quality_objectives, risks,
                          roles_responsibilities as roles)
from app.services.actor import Actor
from app.services.errors import Conflict, PermissionDenied, ValidationError
from app.services.policy import Resource

OBJECTIVES = "/objetivos-calidad"
ROUTES = ("app.routes.change_routes", "app.routes.quality_objective_routes")
OBJECTIVE = {"titulo": "Entregas a tiempo", "indicador": "% a tiempo", "meta": 95,
             "sentido": "mayor_igual", "fecha_inicio": date(2026, 1, 1),
             "fecha_limite": date(2026, 12, 31), "frecuencia": "mensual"}
ACTION_FORM = {"descripcion": "Contratar un repartidor", "fecha_limite": "2026-11-30",
               "estado": "pendiente", "fecha_completada": "", "resultado": ""}


class Base(ChangeScreensBase):
    routes = ROUTES

    def role_ids(self, rol_id: int) -> tuple[list[int], dict[str, list[str]]]:
        with self.app.app_context():
            found = db.session.get(RolResponsabilidad, rol_id)
            return found.proceso_ids, roles.items_of(db.session, rol_id)

    def legacy_role(self, nombre: str, **texts: str | None) -> int:
        """A role written before the items existed: the legacy text set straight in the table."""
        rol_id = self.role(nombre)
        with self.app.app_context():
            db.session.execute(RolResponsabilidad.__table__.update().where(
                RolResponsabilidad.id_rol == rol_id).values(**texts))
            db.session.commit()
        return rol_id

    def objective(self, **values) -> int:
        data = OBJECTIVE | {"responsable_id": self.eva} | values
        with self.app.app_context():
            found = quality_objectives.objectives.create(db.session, SYSTEM, data)
            db.session.commit()
            return found.id

    def action(self, objective_id: int, **values) -> int:
        data = {"objetivo_id": objective_id, "descripcion": "Contratar un repartidor",
                "responsable_id": self.eva, "fecha_limite": date(2026, 11, 30)} | values
        with self.app.app_context():
            found = quality_objectives.actions.create(db.session, SYSTEM, data, today=TODAY)
            db.session.commit()
            return found.id

    def risk(self, register: str = "risks", titulo: str = "Retraso del transportista") -> int:
        with self.app.app_context():
            found = getattr(risks, register).create(db.session, SYSTEM, {
                "titulo": titulo, "descripcion": "d", "origen": "interno",
                "responsable_id": self.eva}, today=TODAY)
            db.session.commit()
            return found.id

    def policy(self, estados=("vigente",), category=DocumentCategory.POLITICA_CALIDAD) -> list[int]:
        """A quality policy document with one revision per state; the revision ids."""
        with self.app.app_context():
            document_id = db.session.execute(Document.__table__.insert().values(
                title="Política de calidad", code=f"POL-{len(estados)}-{category.name}",
                category=category)).inserted_primary_key[0]
            ids = [db.session.execute(DocumentRevision.__table__.insert().values(
                document_id=document_id, numero=number, content="c", estado=estado,
                effective_from=TODAY, author_id=self.ana)).inserted_primary_key[0]
                for number, estado in enumerate(estados, start=1)]
            db.session.commit()
            return ids

    def revision(self, document_id: int, estado: str = "vigente", numero: int = 2) -> int:
        with self.app.app_context():
            found = db.session.execute(DocumentRevision.__table__.insert().values(
                document_id=document_id, numero=numero, content="c", estado=estado,
                author_id=self.ana)).inserted_primary_key[0]
            db.session.commit()
            return found


class RoleProcessesTestCase(Base):
    def test_a_role_cites_the_processes_it_is_responsible_for_and_the_process_lists_it(self) -> None:
        compras, ventas = self.process("Compras"), self.process("Ventas")
        with self.app.app_context():
            created = roles.create(db.session, SYSTEM, {"rol": "Responsable de compras",
                                                        "procesos": [ventas, compras]})
            db.session.commit()
            rol_id = created.id_rol
            self.assertEqual(sorted([compras, ventas]), created.proceso_ids)
            self.assertEqual(sorted([compras, ventas]), audit_after(rol_id)["procesos"])
            roles.update(db.session, SYSTEM, rol_id, {"procesos": [compras]})
            db.session.commit()
            self.assertEqual([compras], db.session.get(RolResponsabilidad, rol_id).proceso_ids)
            for bad in ([999], "x", [True], [compras, 999]):
                with self.assertRaises(ValidationError):
                    roles.update(db.session, SYSTEM, rol_id, {"procesos": bad})
                db.session.rollback()
            roles.update(db.session, SYSTEM, rol_id, {"descripcion_politica_calidad": "x"})
            db.session.commit()  # a key left out keeps the links
            self.assertEqual([compras], db.session.get(RolResponsabilidad, rol_id).proceso_ids)
        self.login(ADMIN)
        page = self.html(f"/procesos/{compras}")
        self.assertIn("Responsable de compras", page)
        self.assertIn(f"/roles/{rol_id}", page)
        self.assertNotIn("Responsable de compras", self.html(f"/procesos/{ventas}"))
        self.assertIn("Compras", self.html(f"/roles/{rol_id}"))

    def test_a_process_a_role_cites_cannot_be_deleted_and_neither_can_the_role(self) -> None:
        compras = self.process("Compras")
        rol_id = self.role("Compras", procesos=[compras])
        with self.app.app_context():
            with self.assertRaises(Conflict) as caught:
                process_operations.delete(db.session, SYSTEM, compras)
            self.assertIn("roles", caught.exception.message)
            db.session.rollback()
            with self.assertRaises(Conflict) as caught:
                roles.delete(db.session, SYSTEM, rol_id)
            self.assertIn("procesos", caught.exception.message)
            db.session.rollback()
            roles.update(db.session, SYSTEM, rol_id, {"procesos": []})
            roles.delete(db.session, SYSTEM, rol_id)  # no citation left: both can go
            process_operations.delete(db.session, SYSTEM, compras)
            db.session.commit()
        self.login(ADMIN)
        again = self.process("Ventas")
        self.role("Ventas", procesos=[again])
        self.assertNotIn("/eliminar", self.html(f"/procesos/{again}"))

    def test_responsibilities_and_authorities_are_ordered_items(self) -> None:
        rol_id = self.role("Calidad", lista_responsabilidades=["Mantener el SGC", "Auditar"],
                           lista_autoridades=["Detener envíos"])
        self.assertEqual(([], {"lista_responsabilidades": ["Mantener el SGC", "Auditar"],
                               "lista_autoridades": ["Detener envíos"]}), self.role_ids(rol_id))
        with self.app.app_context():
            roles.update(db.session, SYSTEM, rol_id, {
                "lista_responsabilidades": ["  Auditar  ", "Mantener el SGC", "Formar"]})
            db.session.commit()
            after = audit_after(rol_id)
            self.assertEqual(["Auditar", "Mantener el SGC", "Formar"],
                             after["lista_responsabilidades"])
            self.assertNotIn("lista_autoridades", after)  # an update stores what changed
            for bad in ([" "], ["x" * 501], "una", [3], [None], ["a"] * 51):
                with self.assertRaises(ValidationError):
                    roles.update(db.session, SYSTEM, rol_id, {"lista_autoridades": bad})
                db.session.rollback()
            roles.update(db.session, SYSTEM, rol_id, {"lista_autoridades": None})
            db.session.commit()
            self.assertEqual([], roles.items_of(db.session, rol_id)["lista_autoridades"])
            roles.delete(db.session, SYSTEM, rol_id)  # the items go with their role
            db.session.commit()

    def test_the_old_free_text_stays_read_only_and_the_form_edits_the_items(self) -> None:
        rol_id = self.legacy_role("Calidad", responsabilidades="Mantener el SGC",
                                  autoridades="Detener envíos no conformes")
        compras = self.process("Compras")
        self.login(ADMIN)
        page = self.html(f"/roles/{rol_id}")
        self.assertIn("Texto anterior", page)
        self.assertIn("Mantener el SGC", page)
        form = self.html(f"/roles/{rol_id}/editar")
        for name in ("lista_responsabilidades", "lista_autoridades", "procesos"):
            self.assertIn(f'name="{name}"', form)
        self.assertNotIn('name="responsabilidades"', form)
        self.assertNotIn('name="autoridades"', form)
        self.assertIn("Mantener el SGC", form)  # shown read-only as the previous text
        self.post(f"/roles/{rol_id}/editar", {
            "rol": "Calidad", "reporta_a_id": "", "compromiso_calidad": "y",
            "lista_responsabilidades": "Mantener el SGC\r\n\r\n  Auditar \r\n",
            "lista_autoridades": "Detener envíos", "procesos": [str(compras)],
            "descripcion_politica_calidad": ""}, expect=f"/roles/{rol_id}")
        self.assertEqual(([compras], {"lista_responsabilidades": ["Mantener el SGC", "Auditar"],
                                      "lista_autoridades": ["Detener envíos"]}),
                         self.role_ids(rol_id))
        shown = self.html(f"/roles/{rol_id}")
        self.assertIn("<li>Auditar</li>", shown)
        with self.app.app_context():
            stored = db.session.get(RolResponsabilidad, rol_id)
            self.assertEqual(("Mantener el SGC", "Detener envíos no conformes"),
                             (stored.responsabilidades, stored.autoridades))
        long = self.rerendered(f"/roles/{rol_id}/editar", {
            "rol": "Calidad", "reporta_a_id": "", "lista_responsabilidades": "x" * 501,
            "lista_autoridades": "", "descripcion_politica_calidad": ""})
        self.assertIn("500", long)

    def test_roles_without_the_new_data_behave_as_before(self) -> None:
        with self.app.app_context():
            created = roles.create(db.session, SYSTEM, {"rol": "Dirección"})
            db.session.commit()
            self.assertEqual((None, None, [], []),
                             (created.responsabilidades, created.autoridades, created.proceso_ids,
                              roles.items_of(db.session, created.id_rol)["lista_autoridades"]))
            roles.update(db.session, SYSTEM, created.id_rol, {"compromiso_calidad": True})
            roles.delete(db.session, SYSTEM, created.id_rol)
            db.session.commit()

    def test_the_legacy_text_is_refused_when_sent_changed_and_accepted_unchanged(self) -> None:
        rol_id = self.legacy_role("Calidad", responsabilidades="Mantener\nel SGC")
        with self.app.app_context():
            for key, value in (("responsabilidades", "Otra cosa"), ("autoridades", "Aprobar"),
                               ("responsabilidades", "")):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(
                        ValidationError, "texto libre son un campo heredado"):
                    roles.update(db.session, SYSTEM, rol_id, {key: value})
            for key in ("responsabilidades", "autoridades"):
                with self.subTest(create=key), self.assertRaisesRegex(
                        ValidationError, "escríbelas como elementos"):
                    roles.create(db.session, SYSTEM, {"rol": "Nuevo", key: "Texto"})
            db.session.rollback()
            roles.update(db.session, SYSTEM, rol_id, {
                "responsabilidades": "Mantener\r\nel SGC", "autoridades": "  ",
                "lista_autoridades": ["Detener envíos"]})
            roles.create(db.session, SYSTEM, {"rol": "Nuevo", "responsabilidades": "",
                                              "autoridades": None})
            db.session.commit()
            self.assertEqual("Mantener\nel SGC",
                             db.session.get(RolResponsabilidad, rol_id).responsabilidades)
            self.assertEqual(["Detener envíos"],
                             roles.items_of(db.session, rol_id)["lista_autoridades"])


class ObjectiveActionsTestCase(Base):
    def test_an_action_has_owner_due_date_state_and_a_result_when_completed(self) -> None:
        objective = self.objective()
        with self.app.app_context():
            created = quality_objectives.actions.create(db.session, SYSTEM, {
                "objetivo_id": objective, "descripcion": "Contratar un repartidor",
                "responsable_id": self.eva, "fecha_limite": date(2026, 11, 30)}, today=TODAY)
            db.session.commit()
            self.assertEqual(("pendiente", None, None), (created.estado.name,
                                                         created.fecha_completada,
                                                         created.resultado))
            action_id = created.id
            for data in ({"estado": "completada"},
                         {"estado": "completada", "fecha_completada": TODAY},
                         {"estado": "completada", "fecha_completada": date(2026, 10, 24),
                          "resultado": "Hecho"},
                         {"fecha_completada": TODAY},
                         {"resultado": " ", "estado": "completada",
                          "fecha_completada": TODAY},
                         {"responsable_id": 999}, {"fecha_limite": None}, {"descripcion": " "},
                         {"estado": "cerrada"}, {"objetivo_id": 999}):
                with self.assertRaises(ValidationError, msg=data):
                    quality_objectives.actions.update(db.session, SYSTEM, action_id, data,
                                                      today=TODAY)
                db.session.rollback()
            done = quality_objectives.actions.update(db.session, SYSTEM, action_id, {
                "estado": "completada", "fecha_completada": TODAY,
                "resultado": "Repartidor contratado"}, today=TODAY)
            db.session.commit()
            self.assertEqual(("completada", TODAY, "Repartidor contratado"),
                             (done.estado.name, done.fecha_completada, done.resultado))
            self.assertEqual(["create", "update"], [
                r.action for r in db.session.query(AuditLog).filter_by(
                    entity_type="acciones_objetivo")])
            for bad in ({"descripcion": "", "objetivo_id": objective}, {"objetivo_id": 999}):
                with self.assertRaises(ValidationError):
                    quality_objectives.actions.create(db.session, SYSTEM, bad | {
                        "responsable_id": self.eva, "fecha_limite": date(2026, 11, 30)},
                        today=TODAY)
                db.session.rollback()

    def test_actions_are_added_only_to_an_active_objective_and_never_move(self) -> None:
        first, second = self.objective(), self.objective(titulo="Otro")
        action = self.action(first)
        with self.app.app_context():
            with self.assertRaises(ValidationError):
                quality_objectives.actions.update(db.session, SYSTEM, action, {
                    "objetivo_id": second}, today=TODAY)
            db.session.rollback()
            quality_objectives.objectives.update(db.session, SYSTEM, second, {"estado": "cancelado"})
            db.session.commit()
            with self.assertRaises(ValidationError):
                quality_objectives.actions.create(db.session, SYSTEM, {
                    "objetivo_id": second, "descripcion": "x", "responsable_id": self.eva,
                    "fecha_limite": date(2026, 11, 30)}, today=TODAY)
            db.session.rollback()
            quality_objectives.objectives.update(db.session, SYSTEM, first, {"estado": "alcanzado"})
            quality_objectives.actions.update(db.session, SYSTEM, action, {
                "estado": "en_curso"}, today=TODAY)  # follow-up goes on after the objective closes
            db.session.commit()

    def test_overdue_actions_are_flagged_filtered_and_counted(self) -> None:
        objective = self.objective()
        late = self.action(objective, fecha_limite=date(2026, 10, 1))
        self.action(objective, fecha_limite=date(2026, 12, 1))
        done = self.action(objective, fecha_limite=date(2026, 9, 1))
        with self.app.app_context():
            quality_objectives.actions.update(db.session, SYSTEM, done, {
                "estado": "completada", "fecha_completada": TODAY, "resultado": "Hecho"},
                today=TODAY)
            db.session.commit()
            listed = quality_objectives.actions.list_(db.session, SYSTEM, vencida=True,
                                                      today=TODAY)
            self.assertEqual([late], [a.id for a in listed])
            self.assertEqual(2, len(quality_objectives.actions.list_(
                db.session, SYSTEM, vencida=False, today=TODAY)))
            self.assertEqual(3, len(quality_objectives.actions.list_(
                db.session, SYSTEM, objetivo_id=objective, today=TODAY)))
            found = db.session.get(ObjetivoCalidad, objective)
            self.assertEqual((3, 1), quality_objectives.action_counts(db.session, found,
                                                                      today=TODAY))
        self.login(ADMIN)
        page = self.html(f"{OBJECTIVES}/{objective}")
        self.assertIn("Contratar un repartidor", page)
        self.assertEqual(1, len(re.findall(r'class="badge[^"]*"[^>]*>Vencida<', page)), page[-3000:])

    def test_an_objective_with_actions_cannot_be_deleted_and_deleting_an_action_needs_a_reason(
            self) -> None:
        objective, action = self.objective(), None
        action = self.action(objective)
        with self.app.app_context():
            with self.assertRaises(Conflict) as caught:
                quality_objectives.objectives.delete(db.session, SYSTEM, objective)
            self.assertIn("acciones", caught.exception.message)
            db.session.rollback()
            blank = Actor(None, "seed", ADMIN, "system", reason=None)
            with self.assertRaises(ValidationError):
                quality_objectives.actions.delete(db.session, blank, action)
            db.session.rollback()
            quality_objectives.actions.delete(db.session, SYSTEM, action)
            db.session.commit()
            row = db.session.query(AuditLog).filter_by(
                entity_type="acciones_objetivo", action="delete").one()
            self.assertEqual("Motivo de prueba", row.motivo)
            self.assertEqual("Contratar un repartidor", row.before["descripcion"])
            quality_objectives.objectives.delete(db.session, SYSTEM, objective)
            db.session.commit()

    def test_actions_are_added_edited_and_deleted_on_the_objective_page(self) -> None:
        objective = self.objective()
        self.login(ADMIN)
        form = self.html(f"{OBJECTIVES}/{objective}/acciones/nueva")
        for name in ("descripcion", "responsable_id", "fecha_limite", "estado", "resultado"):
            self.assertIn(f'name="{name}"', form)
        self.post(f"{OBJECTIVES}/{objective}/acciones/nueva",
                  ACTION_FORM | {"responsable_id": str(self.eva)}, expect=f"{OBJECTIVES}/{objective}")
        with self.app.app_context():
            (stored,) = quality_objectives.actions.list_(db.session, SYSTEM, today=TODAY)
            action = stored.id
        bad = self.rerendered(f"{OBJECTIVES}/{objective}/acciones/{action}/editar",
                              ACTION_FORM | {"responsable_id": str(self.eva),
                                             "estado": "completada"})
        self.assertIn("fecha de finalización", bad)
        self.post(f"{OBJECTIVES}/{objective}/acciones/{action}/editar",
                  ACTION_FORM | {"responsable_id": str(self.eva), "estado": "completada",
                                 "fecha_completada": "2026-10-20", "resultado": "Contratado"},
                  expect=f"{OBJECTIVES}/{objective}")
        page = self.html(f"{OBJECTIVES}/{objective}")
        self.assertIn("Contratado", page)
        forms = _PostForms()
        forms.feed(page)
        (delete,) = [f for f in forms.forms if f["action"].endswith(f"/acciones/{action}/eliminar")]
        self.assertIn("motivo", delete["fields"])
        self.post(delete["action"], delete["fields"], expect=f"{OBJECTIVES}/{objective}")
        with self.app.app_context():
            self.assertEqual([], quality_objectives.actions.list_(db.session, SYSTEM, today=TODAY))
        self.login(OPERATIVO)
        self.denied("get", f"{OBJECTIVES}/{objective}/acciones/nueva")

    def test_the_annual_pdf_shows_the_actions(self) -> None:
        objective = self.objective(titulo="Entregas a tiempo")
        self.action(objective, descripcion="Contratar un repartidor",
                    fecha_limite=date(2026, 10, 1))
        self.login(AUDITOR)
        html = self.pdf_html(f"{OBJECTIVES}/pdf?anio=2026", "app.routes.quality_objective_routes")
        self.assertIn("Contratar un repartidor", html)
        self.assertIn("Vencida", html)

    def test_existing_objective_rules_still_hold(self) -> None:
        objective = self.objective()
        with self.app.app_context():
            quality_objectives.measurements.create(db.session, SYSTEM, {
                "objetivo_id": objective, "fecha": date(2026, 2, 1), "valor": 90}, today=TODAY)
            db.session.commit()
            with self.assertRaises(ValidationError):
                quality_objectives.objectives.update(db.session, SYSTEM, objective, {"meta": 99})
            db.session.rollback()
            with self.assertRaises(Conflict):
                quality_objectives.objectives.delete(db.session, SYSTEM, objective)
            db.session.rollback()
            found = db.session.get(ObjetivoCalidad, objective)
            state = quality_objectives.summary(
                found, quality_objectives.measurements_of(db.session, objective), today=TODAY)
            self.assertEqual((90, False), (state["ultimo_valor"], state["cumple"]))


class ActionOwnerTestCase(Base):
    def test_the_owner_of_an_objective_action_cannot_be_deleted(self) -> None:
        from app.services import people
        from app.services.errors import Conflict

        objective = self.objective()
        with self.app.app_context():
            owner = people.create(db.session, SYSTEM, {"nombre": "Lola Ruiz"}).id
            quality_objectives.actions.create(db.session, SYSTEM, {
                "objetivo_id": objective, "descripcion": "Revisar el plan",
                "responsable_id": owner, "fecha_limite": date(2026, 11, 30)}, today=TODAY)
            db.session.commit()
            with self.assertRaises(Conflict):
                people.delete(db.session, SYSTEM, owner)


class ObjectiveLinksTestCase(Base):
    def test_an_objective_cites_the_policy_revision_risks_and_opportunities(self) -> None:
        vigente, obsoleto, borrador = self.policy(("obsoleto", "vigente", "borrador"))
        other_policy = self.policy(("vigente",), DocumentCategory.OTRO)[0]
        risk, opportunity = self.risk("risks"), self.risk("opportunities", "Nuevo mercado")
        with self.app.app_context():
            created = quality_objectives.objectives.create(db.session, SYSTEM, OBJECTIVE | {
                "responsable_id": self.eva, "politica_revision_id": vigente,
                "riesgos": [risk], "oportunidades": [opportunity]})
            db.session.commit()
            objective = created.id
            self.assertEqual((vigente, [risk], [opportunity]),
                             (created.politica_revision_id, created.riesgo_ids,
                              created.oportunidad_ids))
            after = audit_after(objective, "objetivos_calidad")
            self.assertEqual(([risk], [opportunity]), (after["riesgos"], after["oportunidades"]))
            quality_objectives.objectives.update(db.session, SYSTEM, objective, {
                "politica_revision_id": obsoleto, "riesgos": []})
            db.session.commit()  # an obsolete revision is still a version of the policy
            self.assertEqual((obsoleto, [], [opportunity]), (
                created.politica_revision_id, created.riesgo_ids, created.oportunidad_ids))
            for bad in ({"politica_revision_id": borrador}, {"politica_revision_id": other_policy},
                        {"politica_revision_id": 999}, {"riesgos": [999]}, {"riesgos": "x"},
                        {"oportunidades": [risk, 999]}, {"riesgos": [True]}):
                with self.assertRaises(ValidationError, msg=bad):
                    quality_objectives.objectives.update(db.session, SYSTEM, objective, bad)
                db.session.rollback()
            quality_objectives.objectives.update(db.session, SYSTEM, objective, {
                "politica_revision_id": None})
            db.session.commit()
            self.assertIsNone(created.politica_revision_id)
            citing = quality_objectives.citing_opportunity(db.session, SYSTEM, opportunity)
            self.assertEqual([objective], [o.id for o in citing])
            quality_objectives.objectives.delete(db.session, SYSTEM, objective)
            db.session.commit()  # the links go with the objective

    def test_a_risk_or_opportunity_an_objective_cites_cannot_be_deleted(self) -> None:
        risk, opportunity = self.risk("risks"), self.risk("opportunities", "Nuevo mercado")
        objective = self.objective(riesgos=[risk], oportunidades=[opportunity])
        with self.app.app_context():
            for register, record in ((risks.risks, risk), (risks.opportunities, opportunity)):
                with self.assertRaises(Conflict) as caught:
                    register.delete(db.session, SYSTEM, record, )
                self.assertIn("objetivos", caught.exception.message)
                db.session.rollback()
                self.assertTrue(risks.deletion_blocked(db.session, SYSTEM, register, record))
        self.login(AUDITOR)  # reads objectives and risks
        page = self.html(f"/riesgos/{risk}")
        self.assertIn("Entregas a tiempo", page)
        self.assertIn(f"{OBJECTIVES}/{objective}", page)
        self.assertNotIn(f"/riesgos/{risk}/eliminar", page)
        self.assertIn("Retraso del transportista", self.html(f"{OBJECTIVES}/{objective}"))
        with self.app.app_context():
            quality_objectives.objectives.update(db.session, SYSTEM, objective, {
                "riesgos": [], "oportunidades": []})
            db.session.commit()
            risks.risks.delete(db.session, SYSTEM, risk)
            db.session.commit()

    def test_the_objective_form_offers_the_policy_and_the_links(self) -> None:
        vigente = self.policy()[0]
        risk = self.risk()
        self.login(ADMIN)
        form = self.html(f"{OBJECTIVES}/nuevo")
        for name in ("politica_revision_id", "riesgos", "oportunidades"):
            self.assertIn(f'name="{name}"', form)
        self.post(f"{OBJECTIVES}/nuevo", {
            "titulo": "Menos reclamaciones", "descripcion": "", "proceso_id": "", "indicador": "n",
            "unidad": "", "meta": "2", "sentido": "menor_igual", "valor_inicial": "",
            "responsable_id": str(self.eva), "anio": "", "fecha_inicio": "2026-01-01",
            "fecha_limite": "2026-12-31", "frecuencia": "mensual", "recursos": "",
            "evaluacion": "", "politica_revision_id": str(vigente), "riesgos": [str(risk)]})
        with self.app.app_context():
            (created,) = quality_objectives.objectives.list_(db.session, SYSTEM)
            self.assertEqual((vigente, [risk]), (created.politica_revision_id, created.riesgo_ids))
        self.assertIn("Política de calidad", self.html(f"{OBJECTIVES}/{created.id}"))

    def test_the_objective_form_lists_the_links_for_a_reader_of_the_register(self) -> None:
        risk, opportunity = self.risk(), self.risk("opportunities", "Nuevo mercado")
        self.login(ADMIN)
        page = self.html(f"{OBJECTIVES}/nuevo")
        self.assertIn("Retraso del transportista", self.select(page, "riesgos"))
        self.assertIn("Nuevo mercado", self.select(page, "oportunidades"))
        self.assertIn(f'value="{risk}"', self.select(page, "riesgos"))
        self.assertIn(f'value="{opportunity}"', self.select(page, "oportunidades"))

    def test_the_objective_form_works_without_the_risk_read_grant_and_keeps_the_links(self) -> None:
        risk, opportunity = self.risk(), self.risk("opportunities", "Nuevo mercado")
        objective = self.objective(riesgos=[risk], oportunidades=[opportunity])
        self.login(ADMIN)
        with _without_read(Resource.RISKS_OPPORTUNITIES, ADMIN):
            for url in (f"{OBJECTIVES}/nuevo", f"{OBJECTIVES}/{objective}/editar"):
                page = self.html(url)
                self.assertNotIn("Retraso del transportista", page)
                self.assertNotIn("<option", self.select(page, "riesgos"))
                self.assertNotIn("<option", self.select(page, "oportunidades"))
            self.post(f"{OBJECTIVES}/{objective}/editar", {
                "titulo": "Entregas puntuales", "descripcion": "", "proceso_id": "",
                "indicador": "% a tiempo", "unidad": "", "meta": "95", "sentido": "mayor_igual",
                "valor_inicial": "", "responsable_id": str(self.eva), "anio": "",
                "fecha_inicio": "2026-01-01", "fecha_limite": "2026-12-31",
                "frecuencia": "mensual", "recursos": "", "evaluacion": ""})
            created = self.post(f"{OBJECTIVES}/nuevo", {
                "titulo": "Sin riesgos", "descripcion": "", "proceso_id": "", "indicador": "n",
                "unidad": "", "meta": "2", "sentido": "menor_igual", "valor_inicial": "",
                "responsable_id": str(self.eva), "anio": "", "fecha_inicio": "2026-01-01",
                "fecha_limite": "2026-12-31", "frecuencia": "mensual", "recursos": "",
                "evaluacion": ""})
        self.assertEqual(302, created.status_code)
        with self.app.app_context():
            kept = db.session.get(ObjetivoCalidad, objective)
            self.assertEqual(("Entregas puntuales", [risk], [opportunity]),
                             (kept.titulo, kept.riesgo_ids, kept.oportunidad_ids))


class ChangeRevisionsTestCase(Base):
    def implemented_with(self, document_id: int) -> int:
        return self.implemented("Nuevo ERP", documentos=[document_id])

    def test_a_document_link_cites_the_revision_that_implements_the_change(self) -> None:
        document = self.document("PR-01")
        change = self.implemented_with(document)
        newer, draft = self.revision(document, "obsoleto", 2), self.revision(document, "borrador", 3)
        other = self.document("PR-02")
        foreign = self.revision(other, "obsoleto", 2)
        with self.app.app_context():
            who = self.web(ADMIN)
            self.assertEqual({}, qms_changes.revisions_of(db.session, change))
            qms_changes.cite_revision(db.session, who, change, document, newer)
            db.session.commit()
            self.assertEqual({document: newer}, qms_changes.revisions_of(db.session, change))
            self.assertEqual({str(document): newer}, audit_after(change, "cambios_sgc")[
                "documentos_revisiones"])
            for args, error in (((document, draft), ValidationError),
                                ((document, foreign), ValidationError),
                                ((document, 999), ValidationError),
                                ((other, newer), ValidationError)):  # the document is not linked
                with self.assertRaises(error, msg=args):
                    qms_changes.cite_revision(db.session, who, change, *args)
                db.session.rollback()
            with self.assertRaises(PermissionDenied):
                qms_changes.cite_revision(db.session, self.web(OPERATIVO), change, document, newer)
            with self.assertRaises(PermissionDenied):
                qms_changes.cite_revision(db.session, Actor(self.ids[ADMIN], "mcp", ADMIN, "mcp"),
                                          change, document, newer)
            db.session.rollback()
            qms_changes.cite_revision(db.session, who, change, document, None)
            db.session.commit()
            self.assertEqual({}, qms_changes.revisions_of(db.session, change))
            # a change not yet implemented takes no revision
            approved = self.approved("Otro", documentos=[document])
            with self.assertRaises(ValidationError):
                qms_changes.cite_revision(db.session, who, approved, document, newer)
            db.session.rollback()

    def test_the_change_page_shows_and_sets_the_revision(self) -> None:
        document = self.document("PR-01")
        change = self.implemented_with(document)
        newer = self.revision(document, "obsoleto", 2)
        self.login(ADMIN)
        page = self.html(f"/cambios/{change}")
        self.assertIn(f"/cambios/{change}/documentos/{document}/revision", page)
        self.post(f"/cambios/{change}/documentos/{document}/revision",
                  {"revision_id": str(newer)}, expect=f"/cambios/{change}")
        shown = self.html(f"/cambios/{change}")
        self.assertIn("Revisión 2", shown)
        self.post(f"/cambios/{change}/documentos/{document}/revision", {"revision_id": "999"},
                  expect=f"/cambios/{change}")
        self.assertIn("revisión", " ".join(str(m[1]) for m in self.flashes()))
        self.login(OPERATIVO)
        self.denied("post", f"/cambios/{change}/documentos/{document}/revision")

    def test_a_document_that_leaves_the_change_loses_its_revision(self) -> None:
        document = self.document("PR-01")
        change = self.approved("Nuevo ERP", documentos=[document])
        with self.app.app_context():
            qms_changes.changes.update(db.session, SYSTEM, change, {"documentos": []},
                                       today=TODAY)
            db.session.commit()
            self.assertEqual([], db.session.execute(
                cambio_documentos.select().where(cambio_documentos.c.cambio_id == change)).all())


class PlannedDateHistoryTestCase(Base):
    def history(self, change: int) -> list[HistorialFechaPrevista]:
        with self.app.app_context():
            return qms_changes.date_history(db.session, change)

    def test_each_change_of_the_planned_date_is_kept_with_its_reason(self) -> None:
        change = self.change(fecha_prevista=date(2026, 12, 31))
        self.assertEqual([], self.history(change))  # the first value is not a change
        with self.app.app_context():
            who = self.web(ADMIN)
            qms_changes.changes.update(db.session, who, change, {
                "fecha_prevista": date(2027, 1, 31), "motivo_fecha_prevista": "Retraso del proveedor"},
                today=TODAY)
            qms_changes.changes.update(db.session, who, change, {"fecha_prevista": None},
                                       today=TODAY)  # proposed: no reason needed, clearing is a change
            qms_changes.changes.update(db.session, who, change, {"titulo": "Otro"}, today=TODAY)
            qms_changes.changes.update(db.session, who, change, {
                "fecha_prevista": None}, today=TODAY)  # no change at all
            db.session.commit()
            newest, oldest = qms_changes.date_history(db.session, change)
        self.assertEqual((date(2026, 12, 31), date(2027, 1, 31), TODAY, "Retraso del proveedor",
                          "administrador"), (oldest.fecha_anterior, oldest.fecha_nueva, oldest.fecha,
                                     oldest.motivo, oldest.autor))
        self.assertEqual((date(2027, 1, 31), None, None), (newest.fecha_anterior, newest.fecha_nueva,
                                                           newest.motivo))
        self.assertEqual(self.ana, oldest.persona_id)  # the administrator's own person
        with self.app.app_context():
            self.assertEqual("create", db.session.query(AuditLog).filter_by(
                entity_type="historial_fecha_prevista").first().action)

    def test_after_approval_a_new_planned_date_needs_a_reason(self) -> None:
        change = self.approved("Nuevo ERP")
        with self.app.app_context():
            who = self.web(ADMIN)
            for data in ({"fecha_prevista": date(2027, 2, 1)},
                         {"fecha_prevista": date(2027, 2, 1), "motivo_fecha_prevista": "  "},
                         {"fecha_prevista": None, "motivo_fecha_prevista": "x"},
                         {"motivo_fecha_prevista": "Sin cambio de fecha"}):
                with self.assertRaises(ValidationError, msg=data):
                    qms_changes.changes.update(db.session, who, change, data, today=TODAY)
                db.session.rollback()
            self.assertEqual([], qms_changes.date_history(db.session, change))
            qms_changes.changes.update(db.session, who, change, {
                "fecha_prevista": date(2027, 2, 1), "motivo_fecha_prevista": "Falta de licencias"},
                today=TODAY)
            db.session.commit()
            (entry,) = qms_changes.date_history(db.session, change)
            self.assertEqual((date(2026, 12, 31), date(2027, 2, 1), "Falta de licencias"),
                             (entry.fecha_anterior, entry.fecha_nueva, entry.motivo))
        self.login(ADMIN)
        page = self.html(f"/cambios/{change}")
        self.assertIn("Falta de licencias", page)
        self.assertIn("01/02/2027", page)
        edit = self.html(f"/cambios/{change}/editar")
        self.assertIn('name="motivo_fecha_prevista"', edit)
        self.rerendered(f"/cambios/{change}/editar", {
            "responsable_id": str(self.eva), "fecha_prevista": "2027-03-01",
            "motivo_fecha_prevista": "", "comunicacion": ""})
        self.post(f"/cambios/{change}/editar", {
            "responsable_id": str(self.eva), "fecha_prevista": "2027-03-01",
            "motivo_fecha_prevista": "Cambio de proveedor", "comunicacion": ""},
            expect=f"/cambios/{change}")
        self.assertEqual(2, len(self.history(change)))

    def test_a_proposed_change_is_deleted_with_its_history_and_the_form_posts_the_reason(
            self) -> None:
        self.login(ADMIN)
        response = self.post("/cambios/nuevo", CHANGE_FORM | {
            "responsable_id": str(self.eva), "fecha_prevista": "2026-12-31"})
        change = int(response.headers["Location"].rsplit("/", 1)[1])
        self.post(f"/cambios/{change}/editar", CHANGE_FORM | {
            "responsable_id": str(self.eva), "fecha_prevista": "2027-01-15",
            "motivo_fecha_prevista": "Nueva fecha"}, expect=f"/cambios/{change}")
        self.assertEqual(1, len(self.history(change)))
        self.post(f"/cambios/{change}/eliminar", {}, expect="/cambios/")
        with self.app.app_context():
            self.assertIsNone(db.session.get(CambioSGC, change))
            self.assertEqual(0, db.session.query(HistorialFechaPrevista).count())

    def test_the_history_is_immutable(self) -> None:
        change = self.change(fecha_prevista=date(2026, 12, 31))
        with self.app.app_context():
            qms_changes.changes.update(db.session, SYSTEM, change, {
                "fecha_prevista": date(2027, 1, 31)}, today=TODAY)
            db.session.commit()
            (entry,) = qms_changes.date_history(db.session, change)
            db.session.info[audit._SUSPEND_GUARD] = True
            entry.motivo = "otro"
            with self.assertRaises(ValueError):
                db.session.flush()
            db.session.rollback()

    def test_the_lifecycle_and_the_plan_rules_still_hold(self) -> None:
        change = self.approved("Nuevo ERP")
        with self.app.app_context():
            with self.assertRaises(ValidationError):  # PLANNED_DATE_KEPT
                qms_changes.changes.update(db.session, SYSTEM, change, {
                    "fecha_prevista": None, "motivo_fecha_prevista": "x"}, today=TODAY)
            db.session.rollback()
            with self.assertRaises(ValidationError):  # the plan is fixed once approved
                qms_changes.changes.update(db.session, SYSTEM, change, {"titulo": "x"},
                                           today=TODAY)
            db.session.rollback()
            qms_changes.changes.update(db.session, SYSTEM, change, {"comunicacion": "Todos"},
                                       today=TODAY)
            db.session.commit()
            self.assertEqual([], qms_changes.date_history(db.session, change))


class McpTestCase(McpDbCase):
    async def test_the_legacy_role_text_is_returned_but_not_writable(self) -> None:
        who = mcp_actor(ADMIN)
        role = self.seed("roles_responsabilidades")
        with self.app.app_context():
            db.session.execute(RolResponsabilidad.__table__.update().where(
                RolResponsabilidad.id_rol == role).values(responsabilidades="Mantener el SGC"))
            db.session.commit()
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        fields = {f["name"] for m in modules if m["slug"] == "roles_responsabilidades"
                  for f in m["fields"]}
        self.assertLessEqual({"lista_responsabilidades", "lista_autoridades"}, fields)
        self.assertFalse({"responsabilidades", "autoridades"} & fields)
        shown = await self.call(who, "qms_get", {"module": "roles_responsabilidades", "id": role})
        self.assertEqual("Mantener el SGC", shown.structured_content["responsabilidades"])
        changed = await self.call(who, "qms_update", {
            "module": "roles_responsabilidades", "id": role,
            "data": {"responsabilidades": "Otra cosa"}})
        self.assertTrue(changed.is_error)
        self.assertIn("texto libre", str(changed.content))
        echoed = await self.call(who, "qms_update", {
            "module": "roles_responsabilidades", "id": role, "data": {
                "responsabilidades": "Mantener el SGC", "compromiso_calidad": True}})
        self.assertFalse(echoed.is_error, echoed.content)
        self.assertTrue(echoed.structured_content["compromiso_calidad"])

    async def test_roles_carry_processes_and_items_and_objectives_their_actions(self) -> None:
        who = mcp_actor(ADMIN)
        process = self.seed("procesos")
        role = await self.call(who, "qms_create", {"module": "roles_responsabilidades", "data": {
            "rol": "Calidad", "procesos": [process],
            "lista_responsabilidades": ["Mantener el SGC", "Auditar"],
            "lista_autoridades": ["Detener envíos"]}})
        self.assertFalse(role.is_error, role.content)
        found = role.structured_content
        self.assertEqual(([process], ["Mantener el SGC", "Auditar"], ["Detener envíos"]), (
            found["procesos"], found["lista_responsabilidades"], found["lista_autoridades"]))
        bad = await self.call(who, "qms_update", {"module": "roles_responsabilidades",
                                                  "id": found["id"],
                                                  "data": {"lista_autoridades": ["x" * 501]}})
        self.assertTrue(bad.is_error)
        modules = (await self.call(who, "qms_modules")).structured_content["modules"]
        described = {m["slug"]: m for m in modules}
        fields = {f["name"]: f for f in described["roles_responsabilidades"]["fields"]}
        self.assertEqual(("integer_list", "string_list", "string_list"), (
            fields["procesos"]["type"], fields["lista_responsabilidades"]["type"],
            fields["lista_autoridades"]["type"]))
        objective = self.seed("objetivos_calidad")
        risk = self.seed("riesgos")
        linked = await self.call(who, "qms_update", {"module": "objetivos_calidad",
                                                     "id": objective, "data": {"riesgos": [risk]}})
        self.assertFalse(linked.is_error, linked.content)
        self.assertEqual(([risk], 0), (linked.structured_content["riesgos"],
                                       linked.structured_content["acciones_vencidas"]))
        action = await self.call(who, "qms_create", {"module": "acciones_objetivo", "data": {
            "objetivo_id": objective, "descripcion": "Contratar", "responsable_id": 1,
            "fecha_limite": "2020-01-01"}})
        self.assertFalse(action.is_error, action.content)
        self.assertTrue(action.structured_content["vencida"])
        listed = await self.call(who, "qms_list", {"module": "acciones_objetivo",
                                                   "filters": {"vencida": True}})
        self.assertEqual(1, listed.structured_content["total"])

    async def test_the_objective_links_need_the_risk_read_grant_in_the_tools(self) -> None:
        who = mcp_actor(ADMIN)
        risk, opportunity = self.seed("riesgos"), self.seed("oportunidades")
        objective = self.seed("objetivos_calidad")
        linked = await self.call(who, "qms_update", {"module": "objetivos_calidad", "id": objective,
                                                     "data": {"riesgos": [risk],
                                                              "oportunidades": [opportunity]}})
        self.assertFalse(linked.is_error, linked.content)
        with _without_read(Resource.RISKS_OPPORTUNITIES, ADMIN):
            shown = await self.call(who, "qms_get", {"module": "objetivos_calidad", "id": objective})
            listed = await self.call(who, "qms_list", {"module": "objetivos_calidad"})
            self.assertFalse(shown.is_error, shown.content)
            self.assertNotIn("riesgos", shown.structured_content)
            self.assertNotIn("oportunidades", shown.structured_content)
            for item in listed.structured_content["items"]:
                self.assertFalse({"riesgos", "oportunidades"} & item.keys())
            for key in ("riesgos", "oportunidades"):
                refused = await self.call(who, "qms_update", {
                    "module": "objetivos_calidad", "id": objective, "data": {key: []}})
                self.assertTrue(refused.is_error)
                self.assertIn("«riesgos» y «oportunidades»", str(refused.content))
            refused = await self.call(who, "qms_create", {"module": "objetivos_calidad", "data": {
                "titulo": "Otro", "indicador": "n", "meta": 1, "sentido": "mayor_igual",
                "responsable_id": 1, "fecha_inicio": "2026-01-01", "fecha_limite": "2026-12-31",
                "frecuencia": "mensual", "riesgos": [risk]}})
            self.assertTrue(refused.is_error)
            plain = await self.call(who, "qms_update", {"module": "objetivos_calidad",
                                                        "id": objective, "data": {"meta": 90}})
            self.assertFalse(plain.is_error, plain.content)
        again = await self.call(who, "qms_get", {"module": "objetivos_calidad", "id": objective})
        self.assertEqual(([risk], [opportunity]), (again.structured_content["riesgos"],
                                                   again.structured_content["oportunidades"]))

    async def test_a_change_reads_back_its_planned_date_history_and_revisions(self) -> None:
        who = mcp_actor(ADMIN)
        change = self.seed("cambios_sgc", fecha_prevista="2026-12-31")
        updated = await self.call(who, "qms_update", {"module": "cambios_sgc", "id": change, "data": {
            "fecha_prevista": "2027-01-31", "motivo_fecha_prevista": "Retraso"}})
        self.assertFalse(updated.is_error, updated.content)
        (entry,) = updated.structured_content["historial_fecha_prevista"]
        self.assertEqual(("2026-12-31", "2027-01-31", "Retraso"), (
            entry["fecha_anterior"], entry["fecha_nueva"], entry["motivo"]))
        self.assertEqual({}, updated.structured_content["documentos_revisiones"])
        fields = {f["name"] for f in next(m for m in (await self.call(who, "qms_modules")
                                                      ).structured_content["modules"]
                                          if m["slug"] == "cambios_sgc")["fields"]}
        self.assertIn("motivo_fecha_prevista", fields)


def audit_after(record_id: int, entity_type: str = "roles_responsabilidades") -> dict:
    """The ``after`` snapshot of the latest audit row of a record."""
    row = (db.session.query(AuditLog).filter_by(entity_type=entity_type,
                                                      entity_id=record_id)
           .order_by(AuditLog.id.desc()).first())
    return row.after


if __name__ == "__main__":
    import unittest

    unittest.main()
