"""Requirements of each interested party and whether the QMS addresses them (4.2 c, S6).

Service, web and MCP rules of ``stakeholder_requirements``, the party delete
that refuses a party with requirements (A12), and one preservation test for each
existing behaviour the change touches.
"""

from __future__ import annotations

import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

from mcp_support import ADMIN, OPERATIVO, McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_nonconformity_service import ServiceBase, actor, errors

from app.extensions import db
from app.models import AuditLog, ParteInteresada, RoleEnum, StakeholderRequirement
from app.services import policy as central_policy
from app.services import stakeholders
from app.services.policy import Action, Resource

BASE = "/partes_interesadas"
TEXT = "Entregas en plazo"
HOW = "Objetivo de calidad «Entregas a tiempo»"
VALID = {"requirement": TEXT, "addressed": True, "how_addressed": HOW}
NEEDED = "Indica si el SGC aborda el requisito."


def requirements():
    from app.services import stakeholder_requirements

    return stakeholder_requirements


def only_writes_to_parties_denied(actor_, action, resource, real=central_policy.can):
    """The policy as it is, except that nobody writes interested parties."""
    if Resource(resource) is Resource.INTERESTED_PARTIES and Action(action) is not Action.READ:
        return False
    return real(actor_, action, resource)


class RequirementServiceTestCase(ServiceBase):
    def party(self, nombre="Clientes", **extra) -> int:
        result = db.session.execute(ParteInteresada.__table__.insert().values(
            nombre=nombre, **extra))
        db.session.commit()
        return result.inserted_primary_key[0]

    def create(self, party_id: int, **overrides):
        return requirements().items.create(
            db.session, actor(), VALID | {"stakeholder_id": party_id} | overrides)

    def test_create_stores_the_requirement_attributes_and_audits_it(self) -> None:
        party_id = self.party()
        created = self.create(party_id)
        db.session.commit()
        stored = db.session.get(StakeholderRequirement, created.id)
        self.assertEqual((party_id, TEXT, True, HOW, 7, 7),
                         (stored.stakeholder_id, stored.requirement, stored.addressed,
                          stored.how_addressed, stored.created_by_id, stored.updated_by_id))
        self.assertEqual([("create", "stakeholder_requirements")],
                         [(r.action, r.entity_type) for r in self.audit_rows()])

    def test_a_requirement_the_qms_does_not_address_says_why(self) -> None:
        created = self.create(self.party(), addressed=False, how_addressed="Fuera del alcance")
        self.assertEqual((False, "Fuera del alcance"), (created.addressed, created.how_addressed))

    def test_update_changes_the_fields_and_an_unchanged_update_writes_nothing(self) -> None:
        created = self.create(self.party())
        db.session.commit()
        before = len(self.audit_rows())
        requirements().items.update(db.session, actor(), created.id, dict(VALID))
        db.session.commit()
        self.assertEqual(before, len(self.audit_rows()))
        updated = requirements().items.update(db.session, actor(), created.id, {
            "addressed": False, "how_addressed": "Sin recursos este año"})
        db.session.commit()
        self.assertEqual((TEXT, False, "Sin recursos este año"),
                         (updated.requirement, updated.addressed, updated.how_addressed))
        self.assertEqual("update", self.audit_rows()[-1].action)

    def test_delete_removes_the_requirement_and_keeps_an_audit_snapshot(self) -> None:
        created = self.create(self.party())
        db.session.commit()
        requirements().items.delete(db.session, actor(RoleEnum.ADMINISTRADOR), created.id)
        db.session.commit()
        self.assertEqual(0, db.session.query(StakeholderRequirement).count())
        self.assertEqual("delete", self.audit_rows()[-1].action)
        with self.assertRaises(errors().NotFound):
            requirements().items.get(db.session, actor(), created.id)

    def test_invalid_input_is_refused_with_a_message_and_stores_nothing(self) -> None:
        party_id = self.party()
        full = {"stakeholder_id": party_id} | VALID

        def without(key):
            return {k: v for k, v in full.items() if k != key}

        cases = (
            ("requirement missing", without("requirement"), "Faltan campos obligatorios: requirement."),
            ("requirement blank", full | {"requirement": "  "}, "El campo «requirement» es obligatorio."),
            ("addressed missing", without("addressed"), "Faltan campos obligatorios: addressed."),
            ("addressed null", full | {"addressed": None}, "El campo «addressed» debe ser verdadero o falso."),
            ("addressed number", full | {"addressed": 1}, "El campo «addressed» debe ser verdadero o falso."),
            ("addressed text", full | {"addressed": "si"}, "El campo «addressed» debe ser verdadero o falso."),
            ("how missing", without("how_addressed"), "Faltan campos obligatorios: how_addressed."),
            ("how blank", full | {"how_addressed": ""}, "El campo «how_addressed» es obligatorio."),
            ("unknown party", full | {"stakeholder_id": 999},
             "El campo «stakeholder_id» no corresponde a ninguna parte interesada."),
            ("party not a number", full | {"stakeholder_id": "1"},
             "El campo «stakeholder_id» debe ser un número entero."),
        )
        for label, data, message in cases:
            with self.subTest(label):
                with self.assertRaises(errors().ValidationError) as caught:
                    requirements().items.create(db.session, actor(), data)
                self.assertEqual(message, caught.exception.message)
                db.session.rollback()
                self.assertEqual((0, 0), (db.session.query(StakeholderRequirement).count(),
                                          db.session.query(AuditLog).count()))

    def test_an_update_with_invalid_input_changes_nothing(self) -> None:
        created = self.create(self.party())
        db.session.commit()
        for change in ({"addressed": None}, {"how_addressed": " "}, {"requirement": ""},
                       {"stakeholder_id": 999}):
            with self.subTest(change=change):
                with self.assertRaises(errors().ValidationError):
                    requirements().items.update(db.session, actor(), created.id, change)
                db.session.rollback()
                stored = db.session.get(StakeholderRequirement, created.id)
                self.assertEqual((TEXT, True, HOW), (stored.requirement, stored.addressed,
                                                     stored.how_addressed))

    def test_the_list_filters_by_party_and_by_whether_the_qms_addresses_it(self) -> None:
        one, two = self.party("Clientes"), self.party("Bancos")
        first = self.create(one)
        second = self.create(one, addressed=False, how_addressed="No procede")
        third = self.create(two)
        db.session.commit()

        def ids(**filters):
            return [r.id for r in requirements().items.list_(db.session, actor(), **filters)]

        self.assertEqual([first.id, second.id, third.id], ids())
        self.assertEqual([first.id, second.id], ids(stakeholder_id=one))
        self.assertEqual([first.id, third.id], ids(addressed=True))
        self.assertEqual([second.id], ids(addressed=False))
        self.assertEqual([second.id], ids(stakeholder_id=one, addressed=False))
        self.assertEqual([], ids(stakeholder_id=999))
        self.assertEqual([first.id, second.id], [r.id for r in requirements().by_party(
            db.session, actor(), one)])
        with self.assertRaises(errors().ValidationError):
            ids(addressed="si")

    def test_users_who_may_not_write_interested_parties_cannot_write_requirements(self) -> None:
        party_id = self.party()
        created = self.create(party_id)
        db.session.commit()
        before = len(self.audit_rows())
        with patch.object(central_policy, "can", only_writes_to_parties_denied):
            for label, call in (
                ("create", lambda: self.create(party_id)),
                ("update", lambda: requirements().items.update(
                    db.session, actor(), created.id, {"requirement": "Otro"})),
                ("delete", lambda: requirements().items.delete(
                    db.session, actor(RoleEnum.ADMINISTRADOR), created.id)),
            ):
                with self.subTest(label), self.assertRaises(errors().PermissionDenied):
                    call()
            # Reading stays open.
            self.assertEqual(1, len(requirements().items.list_(db.session, actor())))
        db.session.rollback()
        self.assertEqual(before, len(self.audit_rows()))
        stored = db.session.get(StakeholderRequirement, created.id)
        self.assertEqual((TEXT, True), (stored.requirement, stored.addressed))

    def test_a_read_only_token_cannot_write_requirements(self) -> None:
        party_id = self.party()
        with self.assertRaises(errors().PermissionDenied):
            requirements().items.create(db.session, actor(scopes=("read",)),
                                        VALID | {"stakeholder_id": party_id})
        self.assertEqual(0, db.session.query(StakeholderRequirement).count())

    def test_a_party_with_requirements_cannot_be_deleted_until_they_are(self) -> None:
        party_id = self.party()
        created = self.create(party_id)
        db.session.commit()
        admin = actor(RoleEnum.ADMINISTRADOR)
        with self.assertRaises(errors().Conflict) as caught:
            stakeholders.delete(db.session, admin, party_id)
        self.assertEqual(stakeholders.HAS_REQUIREMENTS, caught.exception.message)
        self.assertEqual("No se puede eliminar una parte interesada que tiene requisitos; "
                         "elimina antes sus requisitos.", caught.exception.message)
        db.session.rollback()
        self.assertIsNotNone(db.session.get(ParteInteresada, party_id))
        requirements().items.delete(db.session, admin, created.id)
        stakeholders.delete(db.session, admin, party_id)
        db.session.commit()
        self.assertIsNone(db.session.get(ParteInteresada, party_id))

    def test_a_requirement_added_after_the_check_still_refuses_the_party_delete(self) -> None:
        # A requirement inserted between the pre-check and the flush breaks the
        # foreign key; PostgreSQL names it, and the delete reports the same reason.
        party_id = self.party()
        db.session.commit()
        violation = IntegrityError("DELETE", {}, SimpleNamespace(
            diag=SimpleNamespace(constraint_name="fk_stakeholder_requirements_stakeholder_id")))
        raced = errors().Conflict("generic")
        raced.__cause__ = violation
        with patch.object(stakeholders.crud, "delete", side_effect=raced), \
                self.assertRaises(errors().Conflict) as caught:
            stakeholders.delete(db.session, actor(RoleEnum.ADMINISTRADOR), party_id)
        self.assertEqual(stakeholders.HAS_REQUIREMENTS, caught.exception.message)
        self.assertIs(violation, caught.exception.__cause__)

    def test_the_requirements_leave_the_free_text_of_the_party_untouched(self) -> None:
        party_id = self.party(requisitos_identificados="Texto libre de siempre")
        created = self.create(party_id)
        requirements().items.update(db.session, actor(), created.id, {"requirement": "Otro"})
        db.session.commit()
        self.assertEqual("Texto libre de siempre",
                         db.session.get(ParteInteresada, party_id).requisitos_identificados)

    def test_a_party_without_requirements_is_still_deleted_as_before(self) -> None:
        party_id = self.party()
        stakeholders.delete(db.session, actor(RoleEnum.ADMINISTRADOR), party_id)
        db.session.commit()
        self.assertIsNone(db.session.get(ParteInteresada, party_id))
        self.assertEqual("delete", self.audit_rows()[-1].action)


class RequirementWebTestCase(RegisterRoutesBase):
    BASE = BASE

    def setUp(self) -> None:
        super().setUp()
        self.party_id = self.seed_with(stakeholders, {"nombre": "Clientes"})

    def requirement(self, **overrides) -> int:
        return self.seed_with(requirements().items, {"stakeholder_id": self.party_id} | VALID
                              | overrides)

    def form(self, **overrides) -> dict:
        return {"requirement": TEXT, "addressed": "si", "how_addressed": HOW} | overrides

    def page(self, party_id: int | None = None) -> str:
        response = self.client.get(f"{BASE}/{party_id or self.party_id}")
        self.assertEqual(200, response.status_code)
        return response.get_data(as_text=True)

    def test_a_requirement_is_added_from_the_party_page_and_shown_with_its_decision(self) -> None:
        self.login()
        new = self.client.get(f"{BASE}/{self.party_id}/requisitos/nuevo")
        self.assertEqual(200, new.status_code)
        for label in ("Requisito", "¿Lo aborda el SGC?", "Cómo lo aborda el SGC o por qué no"):
            self.assertIn(label, new.get_data(as_text=True))
        response = self.client.post(f"{BASE}/{self.party_id}/requisitos/nuevo", data=self.form())
        self.assertEqual((302, f"{BASE}/{self.party_id}"),
                         (response.status_code, response.headers["Location"]))
        self.assertIn(("success", "Requisito registrado."), self.flashes())
        self.client.post(f"{BASE}/{self.party_id}/requisitos/nuevo", data=self.form(
            requirement="Cumplir la normativa", addressed="no", how_addressed="Fuera del alcance"))
        with self.app.app_context():
            rows = StakeholderRequirement.query.order_by(StakeholderRequirement.id).all()
            self.assertEqual([(self.party_id, TEXT, True, HOW, self.ids[RoleEnum.OPERATIVO]),
                              (self.party_id, "Cumplir la normativa", False, "Fuera del alcance",
                               self.ids[RoleEnum.OPERATIVO])],
                             [(r.stakeholder_id, r.requirement, r.addressed, r.how_addressed,
                               r.created_by_id) for r in rows])
        self.assertEqual(["create", "create", "create"], self.actions()[:3])  # the party, then both
        html = self.page()
        self.assertIn("Requisitos de la parte interesada", html)
        for requirement, decision, how in ((TEXT, "Sí", HOW),
                                           ("Cumplir la normativa", "No", "Fuera del alcance")):
            with self.subTest(requirement):  # each row shows its own decision
                self.assertRegex(html, rf"<td>{re.escape(requirement)}</td>\s*"
                                       rf"<td>{decision}</td>\s*<td>{re.escape(how)}</td>")

    def test_a_requirement_is_edited_and_an_unchanged_edit_writes_nothing(self) -> None:
        record_id = self.requirement()
        self.login()
        url = f"{BASE}/{self.party_id}/requisitos/{record_id}/editar"
        form = self.client.get(url).get_data(as_text=True)
        self.assertIn(TEXT, form)
        self.assertIn(HOW, form)
        self.assertRegex(form, r'<option selected value="si">')
        before = self.actions()
        self.assertEqual(302, self.client.post(url, data=self.form()).status_code)
        self.assertEqual(before, self.actions())
        self.assertEqual(302, self.client.post(url, data=self.form(
            addressed="no", how_addressed="Sin recursos")).status_code)
        self.assertIn(("success", "Requisito actualizado."), self.flashes())
        found = self.fetch(StakeholderRequirement, record_id)
        self.assertEqual((TEXT, False, "Sin recursos"),
                         (found.requirement, found.addressed, found.how_addressed))
        self.assertEqual("update", self.actions()[-1])

    def test_a_requirement_is_deleted_by_an_administrator(self) -> None:
        record_id = self.requirement()
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertIn(f"/requisitos/{record_id}/eliminar", self.page())
        response = self.client.post(f"{BASE}/{self.party_id}/requisitos/{record_id}/eliminar")
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "Requisito eliminado."), self.flashes())
        self.assertEqual(0, self.count(StakeholderRequirement))
        self.assertEqual("delete", self.actions()[-1])
        self.assertNotIn(TEXT, self.page())

    def test_who_may_not_delete_does_not_see_or_use_the_delete_button(self) -> None:
        record_id = self.requirement()
        self.login()  # operativo: writes parties but does not delete
        self.assertNotIn(f"/requisitos/{record_id}/eliminar", self.page())
        self.client.post(f"{BASE}/{self.party_id}/requisitos/{record_id}/eliminar")
        self.assertEqual(1, self.count(StakeholderRequirement))

    def test_users_who_may_not_write_parties_cannot_write_requirements(self) -> None:
        record_id = self.requirement()
        self.login(RoleEnum.ADMINISTRADOR)
        before = self.actions()
        with patch.object(central_policy, "can", only_writes_to_parties_denied):
            html = self.page()
            self.assertIn(TEXT, html)
            self.assertNotIn("/requisitos/nuevo", html)
            self.assertNotIn(f"/requisitos/{record_id}/editar", html)
            self.assertNotIn(f"/requisitos/{record_id}/eliminar", html)
            for method, url, data in (
                ("post", f"{BASE}/{self.party_id}/requisitos/nuevo", self.form()),
                ("post", f"{BASE}/{self.party_id}/requisitos/{record_id}/editar",
                 self.form(requirement="Otro")),
                ("post", f"{BASE}/{self.party_id}/requisitos/{record_id}/eliminar", {}),
            ):
                with self.subTest(url=url):
                    self.assertEqual(302, getattr(self.client, method)(url, data=data).status_code)
        self.assertEqual(before, self.actions())
        found = self.fetch(StakeholderRequirement, record_id)
        self.assertEqual(TEXT, found.requirement)
        self.assertEqual(1, self.count(StakeholderRequirement))

    def test_invalid_forms_rerender_with_the_reason_and_store_nothing(self) -> None:
        self.login()
        url = f"{BASE}/{self.party_id}/requisitos/nuevo"
        for label, change, message in (
            ("no requirement", {"requirement": ""}, "Este campo es obligatorio."),
            ("no decision", {"addressed": ""}, NEEDED),
            ("no explanation", {"how_addressed": ""}, "Este campo es obligatorio."),
            ("a made-up decision", {"addressed": "quizás"}, NEEDED),
        ):
            with self.subTest(label):
                response = self.client.post(url, data=self.form(**change))
                self.assertEqual(200, response.status_code)
                html = response.get_data(as_text=True)
                self.assertIn(message, html)
                self.assertEqual(0, self.count(StakeholderRequirement))
        kept = self.client.post(url, data=self.form(addressed="", requirement="Se conserva"))
        self.assertIn("Se conserva", kept.get_data(as_text=True))
        self.assertEqual([], self.actions()[1:])  # only the seeded party

    def test_a_requirement_of_another_party_or_an_unknown_party_is_a_404(self) -> None:
        other = self.seed_with(stakeholders, {"nombre": "Bancos"})
        record_id = self.requirement()
        self.login(RoleEnum.ADMINISTRADOR)
        for method, url in (
            ("get", f"{BASE}/{other}/requisitos/{record_id}/editar"),
            ("post", f"{BASE}/{other}/requisitos/{record_id}/editar"),
            ("post", f"{BASE}/{other}/requisitos/{record_id}/eliminar"),
            ("get", f"{BASE}/999/requisitos/nuevo"),
            ("get", f"{BASE}/{self.party_id}/requisitos/999/editar"),
        ):
            with self.subTest(url=url):
                self.assertEqual(404, getattr(self.client, method)(url).status_code)
        self.assertEqual(1, self.count(StakeholderRequirement))

    def test_a_party_with_requirements_cannot_be_deleted_from_the_web_until_they_are(self) -> None:
        record_id = self.requirement()
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.client.post(f"{BASE}/eliminar/{self.party_id}")
        self.assertEqual(302, response.status_code)
        self.assertIn(("danger", stakeholders.HAS_REQUIREMENTS), self.flashes())
        self.assertEqual(1, self.count(ParteInteresada))
        self.client.post(f"{BASE}/{self.party_id}/requisitos/{record_id}/eliminar")
        self.client.post(f"{BASE}/eliminar/{self.party_id}")
        self.assertIn(("success", "Parte interesada eliminada correctamente"), self.flashes())
        self.assertEqual(0, self.count(ParteInteresada))

    def test_the_party_page_without_requirements_keeps_its_sections_and_shows_an_empty_state(self) -> None:
        self.login()
        html = self.page()
        for section in ("Identificación", "Necesidades y expectativas", "Requisitos identificados",
                        "Objetivo estratégico", "Difusiones de la política recibidas",
                        "Sin requisitos registrados."):
            self.assertIn(section, html)
        self.assertIn("/requisitos/nuevo", html)
        self.assertEqual(200, self.client.get(BASE + "/").status_code)


class RequirementMcpTestCase(McpDbCase):
    def party(self, nombre="Clientes") -> int:
        return self.seed("partes_interesadas", nombre=nombre)

    async def create(self, party_id: int, role=ADMIN, **overrides):
        return await self.call(mcp_actor(role), "qms_create", {
            "module": "stakeholder_requirements",
            "data": VALID | {"stakeholder_id": party_id} | overrides})

    async def test_the_module_describes_its_fields_and_filters(self) -> None:
        result = await self.call(mcp_actor(ADMIN), "qms_modules")
        module = next(m for m in result.structured_content["modules"]
                      if m["slug"] == "stakeholder_requirements")
        self.assertEqual({"stakeholder_id", "requirement", "addressed", "how_addressed"},
                         {f["name"] for f in module["fields"]})
        self.assertEqual({"stakeholder_id", "requirement", "addressed", "how_addressed"},
                         {f["name"] for f in module["fields"] if f["required"]})
        self.assertEqual({"stakeholder_id", "addressed"}, {f["name"] for f in module["filters"]})

    async def test_create_update_get_and_list_go_through_the_service(self) -> None:
        party_id = self.party()
        created = await self.create(party_id)
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        self.assertEqual((party_id, TEXT, True, HOW),
                         (record["stakeholder_id"], record["requirement"], record["addressed"],
                          record["how_addressed"]))
        updated = await self.call(mcp_actor(ADMIN), "qms_update", {
            "module": "stakeholder_requirements", "id": record["id"],
            "data": {"addressed": False, "how_addressed": "Sin recursos"}})
        self.assertFalse(updated.is_error, updated.content)
        got = await self.call(mcp_actor(ADMIN), "qms_get", {
            "module": "stakeholder_requirements", "id": record["id"]})
        self.assertEqual((False, "Sin recursos", TEXT), (
            got.structured_content["addressed"], got.structured_content["how_addressed"],
            got.structured_content["requirement"]))
        db.session.expire_all()
        rows = db.session.query(AuditLog).filter_by(entity_type="stakeholder_requirements").all()
        self.assertEqual((["create", "update"], {"mcp"}, {7}),
                         ([r.action for r in rows], {r.channel for r in rows},
                          {r.actor_user_id for r in rows}))

    async def test_the_list_filters_by_party_and_by_addressed(self) -> None:
        one, two = self.party("Clientes"), self.party("Bancos")
        first = (await self.create(one)).structured_content["id"]
        second = (await self.create(one, addressed=False, how_addressed="No procede")
                  ).structured_content["id"]
        third = (await self.create(two)).structured_content["id"]

        async def ids(**filters):
            result = await self.call(mcp_actor(ADMIN), "qms_list", {
                "module": "stakeholder_requirements", "filters": filters})
            self.assertFalse(result.is_error, result.content)
            return [item["id"] for item in result.structured_content["items"]]

        self.assertEqual([first, second, third], await ids())
        self.assertEqual([first, second], await ids(stakeholder_id=one))
        self.assertEqual([second], await ids(addressed=False))
        self.assertEqual([first, third], await ids(addressed=True))
        self.assertEqual([third], await ids(stakeholder_id=two, addressed=True))
        self.assertEqual([], await ids(stakeholder_id=999))

    async def test_invalid_input_is_refused_with_a_message_and_stores_nothing(self) -> None:
        party_id = self.party()
        for label, data, message in (
            ("no text", {"requirement": ""}, "es obligatorio"),
            ("no decision", {"addressed": None}, "debe ser verdadero o falso"),
            ("a text decision", {"addressed": "si"}, "debe ser verdadero o falso"),
            ("no explanation", {"how_addressed": " "}, "es obligatorio"),
            ("unknown party", {"stakeholder_id": 999}, "no corresponde a ninguna parte interesada"),
        ):
            with self.subTest(label):
                result = await self.create(party_id, **data)
                self.assertTrue(result.is_error)
                self.assertIn(message, result.content[0].text)
        missing = await self.call(mcp_actor(ADMIN), "qms_create", {
            "module": "stakeholder_requirements",
            "data": {"stakeholder_id": party_id, "requirement": TEXT}})
        self.assertTrue(missing.is_error)
        self.assertIn("addressed", missing.content[0].text)
        self.assertEqual(0, db.session.query(StakeholderRequirement).count())
        self.assertEqual([], db.session.query(AuditLog).filter_by(
            entity_type="stakeholder_requirements").all())

    async def test_a_read_only_token_cannot_write_and_nobody_deletes_through_mcp(self) -> None:
        party_id = self.party()
        denied = await self.call(mcp_actor(ADMIN, scopes=("read",)), "qms_create", {
            "module": "stakeholder_requirements", "data": VALID | {"stakeholder_id": party_id}})
        self.assertTrue(denied.is_error)
        self.assertIn("No tienes permiso", denied.content[0].text)
        self.assertEqual(0, db.session.query(StakeholderRequirement).count())
        tools = {t.name for t in await self.list_tools()}
        self.assertFalse({name for name in tools if "delete" in name})
        created = (await self.create(party_id)).structured_content["id"]
        for role in (ADMIN, OPERATIVO):
            with patch.object(central_policy, "can", only_writes_to_parties_denied):
                result = await self.call(mcp_actor(role), "qms_update", {
                    "module": "stakeholder_requirements", "id": created,
                    "data": {"requirement": "Otro"}})
            self.assertTrue(result.is_error)
        self.assertEqual(TEXT, db.session.get(StakeholderRequirement, created).requirement)

    async def test_the_interested_parties_module_keeps_its_fields_and_behaviour(self) -> None:
        from app.mcp_server.registry import MODULES

        module = MODULES["partes_interesadas"]
        self.assertEqual(
            ["nombre", "necesidades_expectativas", "requisitos_identificados",
             "objetivo_estrategico", "tipo", "pertinente", "responsable_id", "fecha_revision",
             "requisitos_climaticos"], [f.name for f in module.fields])
        self.assertEqual((), module.filters)
        created = await self.call(mcp_actor(ADMIN), "qms_create", {
            "module": "partes_interesadas", "data": {"nombre": "Bancos"}})
        self.assertFalse(created.is_error, created.content)
        listed = await self.call(mcp_actor(ADMIN), "qms_list", {"module": "partes_interesadas"})
        self.assertEqual(["Bancos"], [i["nombre"] for i in listed.structured_content["items"]])
        self.assertNotIn("requisitos", created.structured_content)


if __name__ == "__main__":
    unittest.main()
