"""Interested parties taking part in design, and information for the intended use (8.3, S8).

A design project cites the interested parties (4.2) that take part in it
(``stakeholder_ids``) and one text on how they take part
(``stakeholder_participation``), editable in the states in which its other fields
are (A18). The party page lists the projects citing it, only to users who may read
design (A21); a party a project cites cannot be deleted (A19). The new output type
«información para el uso previsto» goes through versions, acceptance criteria and
approval like the others (A20). Service, web and MCP rules, and one preservation
test for each existing behaviour the change touches.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mcp_support import AUDITOR, OPERATIVO, McpDbCase, mcp_actor
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from test_communication_independent import hashes
from test_design import PROJECT, TODAY, DesignCase
from test_design_changes import ChangeCase
from test_design_io import OUTPUT
from test_design_screens import FORM
from register_routes import RegisterRoutesBase

from app.extensions import db
from app.mcp_server import registry
from app.models import (AuditLog, DesignOutputType, DesignProject, ParteInteresada, RoleEnum)
from app.services import design, design_io, people, stakeholders
from app.services import policy as central_policy
from app.services.errors import Conflict, NotFound, ValidationError
from app.services.policy import Action, Resource

LIST_MESSAGE = "El campo «stakeholder_ids» debe ser una lista de identificadores."
UNKNOWN = "El campo «stakeholder_ids» no corresponde a ninguna parte interesada."
PARTICIPATION = "Revisan las salidas y validan el uso previsto."
CITED = ("No se puede eliminar una parte interesada que citan proyectos de diseño: quita la "
         "cita de los proyectos que aún se pueden editar; los proyectos completados o "
         "cancelados la conservan como evidencia.")
NEW_KIND = "intended_use_information"
LABEL = "información para el uso previsto"


def links() -> int:
    return db.session.execute(text("SELECT count(*) FROM design_stakeholders")).scalar_one()


class Parties:
    """Core-free party creation through the public service."""

    def party(self, name: str = "Clientes") -> int:
        row = stakeholders.create(db.session, self.who, {"nombre": name})
        db.session.commit()
        return row.id_interesado

    def audit_rows(self, action: str | None = None) -> list[AuditLog]:
        rows = db.session.query(AuditLog).filter_by(entity_type="design_projects")
        return [r for r in rows.order_by(AuditLog.id) if action in (None, r.action)]


class ServiceTests(Parties, DesignCase):
    def test_a_project_cites_parties_stored_in_order_with_its_text_and_audited(self) -> None:
        first, second = self.party("Clientes"), self.party("Proveedores")
        row = self.create(stakeholder_ids=[second, first, second],
                          stakeholder_participation=PARTICIPATION)
        db.session.expire_all()
        stored = db.session.get(DesignProject, row.id)
        self.assertEqual(([first, second], PARTICIPATION),
                         (stored.stakeholder_ids, stored.stakeholder_participation))
        self.assertEqual(2, links())
        (audited,) = self.audit_rows("create")
        self.assertEqual(([first, second], PARTICIPATION), (
            audited.after["stakeholder_ids"], audited.after["stakeholder_participation"]))

    def test_an_open_project_replaces_and_drops_parties_and_sets_or_clears_the_text(self) -> None:
        first, second = self.party("Clientes"), self.party("Proveedores")
        row = self.create(stakeholder_ids=[first])
        self.stage(row)
        for state in ("borrador", "planificado", "en_curso"):
            if state != "borrador":
                self.design.transition(db.session, self.who, row.id, state)
                db.session.commit()
            wanted = [second] if state == "planificado" else [first, second]
            updated = self.design.projects.update(db.session, self.who, row.id, {
                "stakeholder_ids": wanted, "stakeholder_participation": f"En {state}"})
            db.session.commit()
            self.assertEqual((wanted, f"En {state}"),
                             (updated.stakeholder_ids, updated.stakeholder_participation), state)
            (after,) = [r for r in self.audit_rows("update")[-1:]]
            self.assertEqual(wanted, after.after["stakeholder_ids"])
            self.assertNotEqual(after.before["stakeholder_ids"], after.after["stakeholder_ids"])
        cleared = self.design.projects.update(db.session, self.who, row.id, {
            "stakeholder_ids": [], "stakeholder_participation": None})
        db.session.commit()
        self.assertEqual(([], None), (cleared.stakeholder_ids, cleared.stakeholder_participation))
        self.assertEqual((0, 2), (links(), db.session.query(ParteInteresada).count()))

    def test_an_unchanged_citation_writes_nothing(self) -> None:
        party = self.party()
        row = self.create(stakeholder_ids=[party], stakeholder_participation=PARTICIPATION)
        before = hashes()
        same = self.design.projects.update(db.session, self.who, row.id, {
            "stakeholder_ids": [party, party], "stakeholder_participation": PARTICIPATION})
        db.session.commit()
        self.assertEqual(([party], before), (same.stakeholder_ids, hashes()))

    def test_completed_and_cancelled_projects_keep_their_parties_read_only(self) -> None:
        party, other = self.party(), self.party("Otros")
        for state, message in (("cancelado", "Un proyecto cancelado es de solo lectura."),
                               ("completado", "Un proyecto completado es de solo lectura.")):
            with self.subTest(state=state):
                row = self.create(stakeholder_ids=[party], stakeholder_participation="Antes")
                db.session.execute(text("UPDATE design_projects SET state = :s, "
                                        "cancellation_reason = 'x' WHERE id = :i"),
                                   {"s": state, "i": row.id})
                db.session.commit()
                same = {"stakeholder_ids": [party], "stakeholder_participation": "Antes"}
                for data in ({"stakeholder_ids": [other]}, {"stakeholder_ids": []},
                             {"stakeholder_participation": "Después"},
                             *([same] if state == "completado" else [])):
                    self.reject(lambda: self.design.projects.update(
                        db.session, self.who, row.id, data), message)
                db.session.expire_all()
                self.assertEqual(([party], "Antes"), (db.session.get(
                    DesignProject, row.id).stakeholder_ids, db.session.get(
                    DesignProject, row.id).stakeholder_participation))

    def test_unknown_and_malformed_party_ids_are_refused_and_store_nothing(self) -> None:
        party = self.party()
        row = self.create(stakeholder_ids=[party])
        cases = (([party, 999], UNKNOWN), ([0], UNKNOWN), ([-1], UNKNOWN),
                 ([2 ** 70], UNKNOWN), (["1"], LIST_MESSAGE), ([True], LIST_MESSAGE),
                 ([1.0], LIST_MESSAGE), ("1", LIST_MESSAGE), (1, LIST_MESSAGE),
                 (None, LIST_MESSAGE))
        for value, message in cases:
            with self.subTest(value=value):
                self.reject(lambda: self.design.projects.update(
                    db.session, self.who, row.id, {"stakeholder_ids": value}), message)
                self.reject(lambda: self.design.projects.create(
                    db.session, self.who, PROJECT | {"stakeholder_ids": value}), message)
        self.reject(lambda: self.design.projects.update(
            db.session, self.who, row.id, {"stakeholder_participation": 5}),
            "El campo «stakeholder_participation» debe ser texto.")
        self.assertEqual([party], db.session.get(DesignProject, row.id).stakeholder_ids)

    def test_a_rejected_mixed_update_changes_nothing(self) -> None:
        """Regression probe: valid fields beside a bad party list are not half-applied."""
        party = self.party()
        row = self.create(stakeholder_ids=[party], stakeholder_participation="A")
        for value, message in (([party, 999], UNKNOWN), ([party, True], LIST_MESSAGE),
                               ([party, 2 ** 31], UNKNOWN), ([party, 2 ** 70], UNKNOWN)):
            with self.subTest(value=value):
                self.reject(lambda: self.design.projects.update(db.session, self.who, row.id, {
                    "title": "Nuevo", "stakeholder_participation": "B",
                    "stakeholder_ids": value}), message)
        db.session.expire_all()
        stored = db.session.get(DesignProject, row.id)
        self.assertEqual((PROJECT["title"], "A", [party], 1), (
            stored.title, stored.stakeholder_participation, stored.stakeholder_ids, links()))
        self.assertEqual(["create"], [r.action for r in self.audit_rows()])

    def test_a_completed_project_refuses_before_judging_the_party_ids(self) -> None:
        """Regression probe: the read-only check runs before the unknown-id check."""
        party = self.party()
        row = self.create(stakeholder_ids=[party], stakeholder_participation="A")
        db.session.execute(text("UPDATE design_projects SET state = 'completado' WHERE id = :i"),
                           {"i": row.id})
        db.session.commit()
        for data in ({"stakeholder_participation": None}, {"stakeholder_ids": []},
                     {"stakeholder_ids": [999]}):
            with self.subTest(data=data):
                self.reject(lambda: self.design.projects.update(
                    db.session, self.who, row.id, data),
                    "Un proyecto completado es de solo lectura.")
        db.session.expire_all()
        stored = db.session.get(DesignProject, row.id)
        self.assertEqual(([party], "A"), (stored.stakeholder_ids, stored.stakeholder_participation))

    def test_a_cancelled_project_judges_the_party_ids_first_like_its_processes(self) -> None:
        """A cancelled project, unlike a completed one, judges the ids before its state.

        Only a completed project refuses an unchanged edit, so only it checks first;
        process ids follow the same order. Either way nothing is stored.
        """
        party = self.party()
        row = self.create(stakeholder_ids=[party], stakeholder_participation="A")
        db.session.execute(text("UPDATE design_projects SET state = 'cancelado', "
                                "cancellation_reason = 'x' WHERE id = :i"), {"i": row.id})
        db.session.commit()
        self.reject(lambda: self.design.projects.update(
            db.session, self.who, row.id, {"stakeholder_ids": [999]}),
            "El campo «stakeholder_ids» no corresponde a ninguna parte interesada.")
        self.reject(lambda: self.design.projects.update(
            db.session, self.who, row.id, {"stakeholder_ids": []}),
            "Un proyecto cancelado es de solo lectura.")
        db.session.expire_all()
        stored = db.session.get(DesignProject, row.id)
        self.assertEqual(([party], "A"), (stored.stakeholder_ids, stored.stakeholder_participation))

    def test_the_participation_text_is_normalised(self) -> None:
        """Regression probe: blank text is stored as NULL and CRLF as LF."""
        row = self.create(stakeholder_participation="antes")
        for value in ("   ", "", None):
            with self.subTest(value=value):
                self.design.projects.update(db.session, self.who, row.id, {
                    "stakeholder_participation": "antes"})
                updated = self.design.projects.update(db.session, self.who, row.id, {
                    "stakeholder_participation": value})
                db.session.commit()
                self.assertIsNone(updated.stakeholder_participation)
        updated = self.design.projects.update(db.session, self.who, row.id, {
            "stakeholder_participation": "a\r\nb"})
        db.session.commit()
        self.assertEqual("a\nb", updated.stakeholder_participation)

    def test_a_party_with_a_requirement_and_a_citation_reports_the_requirement_first(
            self) -> None:
        """Regression probe: the requirement check comes before the design check."""
        party = self.party()
        self.create(stakeholder_ids=[party])
        db.session.execute(text(
            "INSERT INTO stakeholder_requirements (stakeholder_id, requirement, addressed, "
            "how_addressed) VALUES (:p, 'r', 1, 'h')"), {"p": party})
        db.session.commit()
        self.reject(lambda: stakeholders.delete(db.session, self.who, party),
                    stakeholders.HAS_REQUIREMENTS, Conflict)
        self.assertIsNotNone(db.session.get(ParteInteresada, party))
        self.assertEqual(1, links())

    def test_lock_existing_refuses_an_id_no_party_has(self) -> None:
        party = self.party()
        self.assertEqual(party, stakeholders.lock_existing(
            db.session, "stakeholder_ids", party).id_interesado)
        for value in (party + 1, 0, -3, "1", None, True, 2 ** 70):
            with self.subTest(value=value), self.assertRaises(ValidationError) as caught:
                stakeholders.lock_existing(db.session, "stakeholder_ids", value)
            self.assertEqual(UNKNOWN, caught.exception.message)

    def test_a_draft_deleted_under_the_existing_rules_takes_its_citations_with_it(self) -> None:
        party = self.party()
        row = self.create(stakeholder_ids=[party], stakeholder_participation=PARTICIPATION)
        self.design.projects.delete(db.session, self.who, row.id)
        db.session.commit()
        self.assertEqual((0, 1), (links(), db.session.query(ParteInteresada).count()))
        (audited,) = self.audit_rows("delete")
        self.assertEqual([party], audited.before["stakeholder_ids"])

    def test_a_project_without_parties_keeps_creating_updating_and_deleting(self) -> None:
        """Preservation: a project written with none of the new fields."""
        row = self.create()
        self.assertEqual(([], None), (row.stakeholder_ids, row.stakeholder_participation))
        updated = self.design.projects.update(db.session, self.who, row.id, {"title": "Otro"})
        db.session.commit()
        self.assertEqual(("Otro", []), (updated.title, updated.stakeholder_ids))
        self.design.projects.delete(db.session, self.who, row.id)
        db.session.commit()
        self.assertEqual(["create", "update", "delete"], [r.action for r in self.audit_rows()])

    def test_a_party_a_project_cites_cannot_be_deleted_until_the_citation_goes(self) -> None:
        party = self.party()
        row = self.create(stakeholder_ids=[party])
        self.reject(lambda: stakeholders.delete(db.session, self.who, party), CITED, Conflict)
        self.assertEqual(CITED, stakeholders.CITED_BY_DESIGN)
        self.assertIsNotNone(db.session.get(ParteInteresada, party))
        self.design.projects.update(db.session, self.who, row.id, {"stakeholder_ids": []})
        db.session.commit()
        stakeholders.delete(db.session, self.who, party)
        db.session.commit()
        self.assertIsNone(db.session.get(ParteInteresada, party))

    def test_a_party_cited_only_by_a_completed_project_still_cannot_be_deleted(self) -> None:
        party = self.party()
        row = self.create(stakeholder_ids=[party])
        db.session.execute(text("UPDATE design_projects SET state = 'completado' WHERE id = :i"),
                           {"i": row.id})
        db.session.commit()
        self.reject(lambda: stakeholders.delete(db.session, self.who, party), CITED, Conflict)

    def test_the_foreign_key_of_the_citation_maps_to_its_own_refusal(self) -> None:
        self.assertEqual("fk_design_stakeholders_stakeholder_id", stakeholders.DESIGN_FK)
        party = self.party()
        violation = IntegrityError("DELETE", {}, SimpleNamespace(
            diag=SimpleNamespace(constraint_name=stakeholders.DESIGN_FK)))
        raced = Conflict("generic")
        raced.__cause__ = violation
        with patch.object(stakeholders.crud, "delete", side_effect=raced), \
                self.assertRaises(Conflict) as caught:
            stakeholders.delete(db.session, self.who, party)
        self.assertEqual(CITED, caught.exception.message)
        self.assertIs(violation, caught.exception.__cause__)

    def test_other_refusals_of_the_party_delete_keep_their_messages(self) -> None:
        """Preservation: requirements and other violated keys are reported as before."""
        party = self.party()
        db.session.execute(text(
            "INSERT INTO stakeholder_requirements (stakeholder_id, requirement, addressed, "
            "how_addressed) VALUES (:p, 'r', 1, 'h')"), {"p": party})
        db.session.commit()
        self.reject(lambda: stakeholders.delete(db.session, self.who, party),
                    stakeholders.HAS_REQUIREMENTS, Conflict)
        other = self.party("Sin nada")
        stakeholders.delete(db.session, self.who, other)
        db.session.commit()
        self.assertIsNone(db.session.get(ParteInteresada, other))
        with self.assertRaises(NotFound):
            stakeholders.delete(db.session, self.who, other)
        db.session.rollback()


class OutputTypeTests(ChangeCase):
    def test_the_new_type_is_one_more_member_with_its_spanish_label(self) -> None:
        self.assertEqual(LABEL, DesignOutputType.intended_use_information.value)
        self.assertEqual(NEW_KIND, DesignOutputType.intended_use_information.name)
        self.assertEqual(["specification", "drawing", "procedure_instruction",
                          "prototype_sample", "software", NEW_KIND, "other"],
                         [m.name for m in DesignOutputType])

    def test_an_output_of_the_new_type_needs_criteria_is_versioned_and_approved_like_the_rest(
            self) -> None:
        self.reject(lambda: design_io.outputs.create(db.session, self.who, {
            "project_id": self.project.id, "kind": NEW_KIND, "text": "Instrucciones"}))
        output = self.output(kind=NEW_KIND, text="Instrucciones de uso y almacenamiento")
        self.assertEqual((NEW_KIND, 1, "draft"), (
            output.kind.name, output.version, output.approval_state.name))
        design_io.outputs.update(db.session, self.who, output.id, {"text": "Instrucciones v1"})
        db.session.commit()
        self.approve(output)
        self.assertEqual("approved", output.approval_state.name)
        self.reject(lambda: design_io.outputs.update(
            db.session, self.who, output.id, {"text": "Reescrito"}),
            "Una salida aprobada es de solo lectura; propone un cambio autorizado.")
        change = self.propose(output_ids=[output.id])
        self.changes.authorize(db.session, self.admin, change.id, today=TODAY)
        (new,) = self.changes.apply(db.session, self.who, change.id)
        db.session.commit()
        self.assertEqual((NEW_KIND, 2, output.id, "draft"), (
            new.kind.name, new.version, new.lineage_id, new.approval_state.name))
        self.assertEqual([output.id, new.id], [r.id for r in self.changes.history(
            db.session, self.who, output.id)])
        self.assertEqual([new.id], [r.id for r in design_io.outputs.list_(
            db.session, self.who, project_id=self.project.id, kind=NEW_KIND)][-1:])

    def test_the_existing_types_still_go_through_the_same_path(self) -> None:
        """Preservation: an output of an older type is created, approved and listed."""
        output = self.approve(self.output(kind="software"))
        self.assertEqual(("software", "approved"), (output.kind.name, output.approval_state.name))
        self.assertEqual([output.id], [r.id for r in design_io.outputs.list_(
            db.session, self.who, project_id=self.project.id, kind="software")])
        self.assertEqual([], design_io.outputs.list_(
            db.session, self.who, project_id=self.project.id, kind=NEW_KIND))


class WebTests(RegisterRoutesBase):
    def setUp(self) -> None:
        super().setUp()
        self.seed_with(people, {"nombre": "Owner"})
        self.clients = self.seed_with(stakeholders, {"nombre": "Clientes"})
        self.providers = self.seed_with(stakeholders, {"nombre": "Proveedores"})
        self.login(RoleEnum.ADMINISTRADOR)

    def html(self, path: str, status: int = 200) -> str:
        response = self.client.get(path)
        self.assertEqual(status, response.status_code, path)
        return response.get_data(as_text=True)

    def project(self, **values) -> int:
        response = self.client.post("/diseno/nuevo", data=FORM | values)
        self.assertEqual(302, response.status_code)
        return int(response.headers["Location"].rsplit("/", 1)[1])

    def stored(self, project_id: int):
        with self.app.app_context():
            db.session.expire_all()
            found = db.session.get(DesignProject, project_id)
            return found.stakeholder_ids, found.stakeholder_participation, found.state.name

    def test_the_form_cites_parties_and_their_text_and_the_page_lists_them(self) -> None:
        form = self.html("/diseno/nuevo")
        self.assertIn("Participación de las partes interesadas", form)
        self.assertIn('name="stakeholder_ids"', form)
        self.assertIn(">Proveedores</option>", form)
        project = self.project(stakeholder_ids=[str(self.providers), str(self.clients)],
                               stakeholder_participation=PARTICIPATION)
        self.assertEqual(([self.clients, self.providers], PARTICIPATION, "borrador"),
                         self.stored(project))
        page = self.html(f"/diseno/{project}")
        for party, name in ((self.clients, "Clientes"), (self.providers, "Proveedores")):
            self.assertIn(f'href="/partes_interesadas/{party}">{name}</a>', page)
        self.assertIn(PARTICIPATION, page)
        edit = self.html(f"/diseno/{project}/editar")
        self.assertIn(f'<option selected value="{self.clients}">Clientes</option>', edit)
        self.assertIn(PARTICIPATION, edit)
        self.assertEqual(302, self.client.post(f"/diseno/{project}/editar", data=FORM | {
            "stakeholder_ids": [str(self.providers)],
            "stakeholder_participation": "Solo proveedores"}).status_code)
        self.assertEqual(([self.providers], "Solo proveedores", "borrador"), self.stored(project))
        self.client.post(f"/diseno/{project}/editar", data=FORM | {
            "stakeholder_participation": ""})  # a browser posts an empty textarea
        self.assertEqual(([], None, "borrador"), self.stored(project))
        self.assertIn("Sin partes interesadas citadas.", self.html(f"/diseno/{project}"))

    def test_an_unchanged_edit_with_parties_writes_nothing(self) -> None:
        project = self.project(stakeholder_ids=[str(self.clients)],
                               stakeholder_participation=PARTICIPATION)
        before = self.actions()
        self.client.post(f"/diseno/{project}/editar", data=FORM | {
            "stakeholder_ids": [str(self.clients)], "stakeholder_participation": PARTICIPATION})
        self.assertEqual(before, self.actions())

    def test_an_unknown_party_is_refused_and_the_page_keeps_what_was_typed(self) -> None:
        response = self.client.post("/diseno/nuevo", data=FORM | {
            "stakeholder_ids": ["999"], "stakeholder_participation": PARTICIPATION})
        self.assertEqual(200, response.status_code)
        page = response.get_data(as_text=True)
        self.assertIn(PARTICIPATION, page)  # the typed text is shown again
        # The form refuses the unknown id on its field, before the service is called.
        self.assertIn("no es una opción válida para este campo.", page)
        self.assertEqual(0, self.count(DesignProject))

    def test_an_open_project_edits_and_a_closed_one_keeps_its_parties(self) -> None:
        project = self.project(stakeholder_ids=[str(self.clients)])
        self.client.post(f"/diseno/{project}/etapas/nueva",
                         data={"name": "Prototype", "owner_id": "1"})
        for target in ("planificado", "en_curso"):
            self.client.post(f"/diseno/{project}/transicion", data={"target": target})
            self.client.post(f"/diseno/{project}/editar", data=FORM | {
                "stakeholder_ids": [str(self.providers)], "stakeholder_participation": target})
            self.assertEqual(([self.providers], target, target), self.stored(project))
        self.client.post(f"/diseno/{project}/transicion", data={
            "target": "cancelado", "cancellation_reason": "Parado"})
        page = self.html(f"/diseno/{project}")
        self.assertIn("Proveedores</a>", page)
        self.assertNotIn(f"/diseno/{project}/editar", page)
        self.assertEqual(302, self.client.get(f"/diseno/{project}/editar").status_code)
        self.client.post(f"/diseno/{project}/editar", data=FORM)
        self.assertEqual(([self.providers], "en_curso", "cancelado"), self.stored(project))

    def test_the_party_page_lists_the_projects_citing_it_to_users_who_may_read_design(
            self) -> None:
        first = self.project(stakeholder_ids=[str(self.clients)], title="Primero")
        second = self.project(stakeholder_ids=[str(self.clients), str(self.providers)],
                              title="Segundo")
        self.project(title="Sin partes")
        page = self.html(f"/partes_interesadas/{self.clients}")
        self.assertIn("Proyectos de diseño que la citan", page)
        for project, title in ((first, "Primero"), (second, "Segundo")):
            self.assertIn(f'href="/diseno/{project}">{title}</a>', page)
        self.assertNotIn("Sin partes", page)
        self.assertLess(page.index("Primero"), page.index("Segundo"))
        self.assertNotIn("Primero", self.html(f"/partes_interesadas/{self.providers}"))
        self.assertIn("Ningún proyecto de diseño cita esta parte.", self.html(
            f"/partes_interesadas/{self.seed_with(stakeholders, {'nombre': 'Nadie'})}"))

    def test_the_citing_projects_show_only_to_users_who_may_read_design(self) -> None:
        self.project(stakeholder_ids=[str(self.clients)], title="Primero")
        real = central_policy.can

        def no_design(actor_, action, resource, real=real):
            if Resource(resource) is Resource.DESIGN and Action(action) is Action.READ:
                return False
            return real(actor_, action, resource)

        with patch("app.services.policy.can", no_design), \
                patch("app.utils.permissions.can", no_design):
            page = self.html(f"/partes_interesadas/{self.clients}")
        self.assertNotIn("Primero", page)
        self.assertNotIn("Proyectos de diseño que la citan", page)

    def test_the_party_page_keeps_showing_what_it_always_did(self) -> None:
        """Preservation: a party no project cites keeps its sections and its delete."""
        page = self.html(f"/partes_interesadas/{self.clients}")
        for section in ("Requisitos de la parte interesada", "Difusiones de la política recibidas"):
            self.assertIn(section, page)
        self.assertIn(f"/partes_interesadas/eliminar/{self.clients}", page)

    def test_a_cited_party_is_not_deleted_and_the_refusal_is_flashed(self) -> None:
        project = self.project(stakeholder_ids=[str(self.clients)])
        response = self.client.post(f"/partes_interesadas/eliminar/{self.clients}")
        self.assertEqual(302, response.status_code)
        self.assertIn(("danger", CITED), self.flashes())
        self.assertEqual(2, self.count(ParteInteresada))
        self.client.post(f"/diseno/{project}/editar", data=FORM)
        self.client.post(f"/partes_interesadas/eliminar/{self.clients}")
        self.assertEqual(1, self.count(ParteInteresada))

    def test_deleting_a_draft_project_takes_its_citations_with_it(self) -> None:
        project = self.project(stakeholder_ids=[str(self.clients)])
        self.client.post(f"/diseno/{project}/eliminar")
        self.assertEqual(0, self.count(DesignProject))
        with self.app.app_context():
            self.assertEqual(0, links())
        self.assertEqual(2, self.count(ParteInteresada))

    def test_the_output_form_offers_the_new_type(self) -> None:
        project = self.project()
        form = self.html(f"/diseno/{project}/salidas/nuevo")
        self.assertIn(f'value="{NEW_KIND}">{LABEL}</option>', form)
        self.assertEqual(302, self.client.post(f"/diseno/{project}/salidas/nuevo", data={
            "kind": NEW_KIND, "text": "Instrucciones", "acceptance_criteria": "Legibles",
            "revision_id": ""}).status_code)
        page = self.html(f"/diseno/{project}")
        self.assertIn(LABEL, page)


class McpTests(McpDbCase):
    def party(self, name: str = "Proveedores") -> int:
        return self.seed("partes_interesadas", nombre=name)

    async def test_projects_cite_parties_and_their_text_through_mcp_like_processes(self) -> None:
        self.seed("personas")
        first, second = self.seed("partes_interesadas"), self.party()
        who = mcp_actor(AUDITOR)
        data = {"title": "Envase", "description": "Contenedor", "owner_id": 1}
        created = await self.call(who, "qms_create", {"module": "design_projects", "data": data | {
            "stakeholder_ids": [second, first, second],
            "stakeholder_participation": PARTICIPATION}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual(([first, second], PARTICIPATION), (
            created.structured_content["stakeholder_ids"],
            created.structured_content["stakeholder_participation"]))
        pid = created.structured_content["id"]
        updated = await self.call(who, "qms_update", {
            "module": "design_projects", "id": pid, "data": {
                "stakeholder_ids": [second], "stakeholder_participation": None}})
        self.assertEqual(([second], None), (
            updated.structured_content["stakeholder_ids"],
            updated.structured_content["stakeholder_participation"]))
        got = await self.call(who, "qms_get", {"module": "design_projects", "id": pid})
        listed = await self.call(who, "qms_list", {"module": "design_projects"})
        self.assertEqual([second], got.structured_content["stakeholder_ids"])
        self.assertEqual([second], listed.structured_content["items"][0]["stakeholder_ids"])
        for value, message in (([999], UNKNOWN), (["1"], LIST_MESSAGE), ("1", LIST_MESSAGE)):
            refused = await self.call(who, "qms_update", {
                "module": "design_projects", "id": pid, "data": {"stakeholder_ids": value}})
            self.assertTrue(refused.is_error)
            self.assertIn(message, refused.content[0].text)
        self.assertEqual([second], db.session.get(DesignProject, pid).stakeholder_ids)
        module = registry.MODULES["design_projects"]
        fields = {f.name: f for f in module.fields}
        self.assertEqual("integer_list", fields["stakeholder_ids"].type)
        self.assertEqual("string", fields["stakeholder_participation"].type)
        self.assertEqual(design.PROJECT_WRITABLE | {"starter_stages"}, set(fields))

    async def test_a_closed_project_refuses_party_changes_through_mcp(self) -> None:
        self.seed("personas")
        party = self.party()
        pid = self.seed("design_projects", stakeholder_ids=[party])
        db.session.execute(text("UPDATE design_projects SET state = 'cancelado', "
                                "cancellation_reason = 'x' WHERE id = :i"), {"i": pid})
        db.session.commit()
        refused = await self.call(mcp_actor(AUDITOR), "qms_update", {
            "module": "design_projects", "id": pid, "data": {"stakeholder_ids": []}})
        self.assertTrue(refused.is_error)
        self.assertIn("Un proyecto cancelado es de solo lectura.", refused.content[0].text)
        self.assertEqual([party], db.session.get(DesignProject, pid).stakeholder_ids)

    async def test_mcp_never_deletes_and_outputs_take_the_new_type(self) -> None:
        self.seed("personas")
        pid = self.seed("design_projects")
        who = mcp_actor(AUDITOR)
        created = await self.call(who, "qms_create", {"module": "design_outputs", "data": {
            "project_id": pid, "kind": NEW_KIND, "text": "Instrucciones",
            "acceptance_criteria": "Legibles"}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual(LABEL, created.structured_content["kind"])
        listed = await self.call(who, "qms_list", {
            "module": "design_outputs", "filters": {"kind": NEW_KIND}})
        self.assertEqual(1, len(listed.structured_content["items"]))
        members = {f.name: f for f in registry.MODULES["design_outputs"].fields}["kind"].members
        self.assertIn(DesignOutputType.intended_use_information, list(members))

    async def test_projects_without_the_new_fields_read_back_empty(self) -> None:
        """Preservation: a project written with none of the new fields."""
        self.seed("personas")
        pid = self.seed("design_projects")
        got = await self.call(mcp_actor(OPERATIVO), "qms_get", {
            "module": "design_projects", "id": pid})
        self.assertEqual(([], None, [], "Design"), (
            got.structured_content["stakeholder_ids"],
            got.structured_content["stakeholder_participation"],
            got.structured_content["process_ids"], got.structured_content["title"]))


if __name__ == "__main__":
    unittest.main()
