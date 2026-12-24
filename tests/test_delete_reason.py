"""Every permanent delete needs a written reason, kept in the audit log with the snapshot (D8)."""

from __future__ import annotations

import dataclasses
from datetime import date

from sqlalchemy.exc import IntegrityError

from mcp_support import McpDbCase, mcp_actor
from register_routes import RegisterRoutesBase
from test_audit_log_screen import AuditLogScreenBase
from test_clientes_screens import BASE, FORM
from test_delete_forms import _PostForms
from test_nonconformity_service import ServiceBase, actor, errors

from app.extensions import db
from app.models import AuditLog, Cliente, Person, RolResponsabilidad, RoleEnum, SatisfaccionCliente
from app.services import awareness, clientes, corrective_actions, nonconformities, people

ADMIN = RoleEnum.ADMINISTRADOR
REASON = "Registro duplicado por error"
MISSING = "Indica el motivo del borrado."


def without_reason(who):
    return dataclasses.replace(who, reason=None)


class ServiceReasonTestCase(ServiceBase):
    def customer(self, **values):
        found = clientes.create(db.session, actor(ADMIN), {"nombre": "Farmacia Sol"} | values)
        db.session.commit()
        return found

    def add_action(self, nc, who):
        owner = people.create(db.session, who, {"nombre": "Ana"})
        corrective_actions.create(db.session, who, {
            "no_conformidad_id": nc.id, "descripcion": "Afilar", "responsable_id": owner.id,
            "fecha_prevista": date(2026, 10, 20)})
        db.session.commit()

    def deletions(self):
        return [row for row in self.audit_rows() if row.action == "delete"]

    def test_a_delete_without_a_reason_is_refused_and_writes_nothing(self):
        found = self.customer()
        for blank in (None, "", "   \n"):
            with self.subTest(reason=blank):
                who = dataclasses.replace(actor(ADMIN), reason=blank)
                with self.assertRaises(errors().ValidationError) as caught:
                    clientes.delete(db.session, who, found.id)
                self.assertEqual(MISSING, caught.exception.message)
                db.session.rollback()
                self.assertEqual(1, Cliente.query.count())
                self.assertEqual([], self.deletions())

    def test_a_reason_over_500_characters_is_refused(self):
        found = self.customer()
        with self.assertRaises(errors().ValidationError):
            clientes.delete(db.session, dataclasses.replace(actor(ADMIN), reason="x" * 501), found.id)
        db.session.rollback()
        self.assertEqual(1, Cliente.query.count())
        clientes.delete(db.session, dataclasses.replace(actor(ADMIN), reason="x" * 500), found.id)
        db.session.commit()
        self.assertEqual("x" * 500, self.deletions()[0].motivo)

    def test_a_delete_with_a_reason_stores_it_next_to_the_snapshot(self):
        found = self.customer(nif="B12345678")
        clientes.delete(db.session, dataclasses.replace(actor(ADMIN), reason=f"  {REASON}  "), found.id)
        db.session.commit()
        row, = self.deletions()
        self.assertEqual(REASON, row.motivo)
        self.assertEqual("B12345678", row.before["nif"])
        self.assertEqual({None}, {r.motivo for r in self.audit_rows() if r.action != "delete"})

    def test_the_reason_is_never_stored_on_create_or_update(self):
        found = self.customer()
        clientes.update(db.session, dataclasses.replace(actor(ADMIN), reason=REASON), found.id,
                        {"nombre": "Otra"})
        db.session.commit()
        self.assertEqual({None}, {row.motivo for row in self.audit_rows()})

    def test_the_table_refuses_a_reason_on_a_row_that_is_not_a_delete(self):
        for action, motivo in (("create", "Motivo"), ("delete", "   "), ("delete", "x" * 501)):
            with self.subTest(action=action, motivo=motivo[:5]):
                db.session.add(AuditLog(entity_type="x", action=action, actor_label="a",
                                        channel="web", motivo=motivo))
                with self.assertRaises(IntegrityError):
                    db.session.commit()
                db.session.rollback()

    def test_a_cascaded_child_delete_records_the_same_reason(self):
        who = actor(ADMIN)
        nc = self.seed()
        self.add_action(nc, who)
        nonconformities.delete(db.session, dataclasses.replace(who, reason=REASON), nc.id)
        db.session.commit()
        rows = self.deletions()
        self.assertEqual({"acciones_correctivas", "no_conformidades"}, {r.entity_type for r in rows})
        self.assertEqual({REASON}, {r.motivo for r in rows})

    def test_a_cascaded_child_without_a_reason_writes_nothing(self):
        nc = self.seed()
        self.add_action(nc, actor(ADMIN))
        with self.assertRaises(errors().ValidationError):
            nonconformities.delete(db.session, without_reason(actor(ADMIN)), nc.id)
        db.session.rollback()
        self.assertEqual([], self.deletions())

    def test_a_citation_refusal_keeps_its_message_when_a_reason_is_given(self):
        found = self.customer()
        db.session.execute(SatisfaccionCliente.__table__.insert().values(
            cliente_id=found.id, fecha_encuesta=date(2026, 1, 1), puntuacion=8))
        db.session.commit()
        with self.assertRaises(errors().Conflict) as caught:
            clientes.delete(db.session, actor(ADMIN), found.id)
        self.assertEqual(clientes.HAS_SURVEYS, caught.exception.message)

    def test_the_grants_are_unchanged(self):
        found = self.customer()
        for who in (actor(RoleEnum.AUDITOR), actor(ADMIN, channel="mcp")):
            with self.assertRaises(errors().PermissionDenied):
                clientes.delete(db.session, who, found.id)


class EmbeddedRemovalTestCase(ServiceBase):
    """A removal that is a side effect of an update (the attendees of a session) has no form."""

    def setUp(self):
        super().setUp()
        for name in ("Presenter", "Ana", "Luis"):
            db.session.execute(Person.__table__.insert().values(nombre=name, activo=True))
        db.session.commit()

    def replace_attendance(self, who):
        row = awareness.create(db.session, who, {
            "fecha": date(2026, 11, 29), "presenter_id": 1, "topic_a": True, "attendee_ids": [2, 3]})
        db.session.commit()
        awareness.update(db.session, who, row.id, {"attendee_ids": [2]})
        db.session.commit()
        return [r for r in self.audit_rows() if r.action == "delete"]

    def test_without_a_typed_reason_the_removal_records_a_fixed_one(self):
        row, = self.replace_attendance(without_reason(actor(ADMIN)))
        self.assertEqual(awareness.REPLACED_ATTENDEE_REASON, row.motivo)

    def test_a_typed_reason_is_kept(self):
        row, = self.replace_attendance(actor(ADMIN))
        self.assertEqual("Motivo de prueba", row.motivo)


class WebReasonTestCase(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.client.auto_reason = False  # these tests post exactly what they name

    def customer(self) -> int:
        self.login(ADMIN)
        response = self.client.post(f"{BASE}/nuevo", data=FORM)
        return int(response.headers["Location"].rsplit("/", 1)[-1])

    def test_a_web_delete_without_a_reason_is_refused_and_nothing_is_deleted(self):
        record_id = self.customer()
        for data in (None, {"motivo": ""}, {"motivo": "   "}, {"motivo": "x" * 501}):
            with self.subTest(data=data):
                response = self.client.post(f"{BASE}/{record_id}/eliminar", data=data,
                                            follow_redirects=True)
                self.assertEqual(200, response.status_code)
                self.assertEqual(1, self.count(Cliente))
                self.assertEqual(["create"], self.actions())
        self.assertIn(MISSING, self.client.post(f"{BASE}/{record_id}/eliminar",
                                                follow_redirects=True).get_data(as_text=True))

    def test_a_web_delete_with_a_reason_succeeds_and_keeps_it(self):
        record_id = self.customer()
        response = self.client.post(f"{BASE}/{record_id}/eliminar", data={"motivo": REASON})
        self.assertEqual(302, response.status_code)
        self.assertEqual(0, self.count(Cliente))
        with self.app.app_context():
            row = AuditLog.query.filter_by(action="delete").one()
            self.assertEqual(REASON, row.motivo)
            self.assertEqual("Farmacia Sol", row.before["nombre"])

    def test_a_reason_posted_to_another_route_is_never_used(self):
        record_id = self.customer()
        self.client.post(f"{BASE}/{record_id}/editar", data=FORM | {"nombre": "Sol SL", "motivo": "x"})
        with self.app.app_context():
            self.assertEqual({None}, {row.motivo for row in AuditLog.query})

    def test_the_delete_button_asks_for_the_reason(self):
        record_id = self.customer()
        page = _PostForms()
        page.feed(self.client.get(f"{BASE}/{record_id}").get_data(as_text=True))
        form, = page.forms
        self.assertIn("motivo", form["fields"])
        html = self.client.get(f"{BASE}/{record_id}").get_data(as_text=True)
        self.assertRegex(html, r'<input[^>]*name="motivo"[^>]*required|<input[^>]*required[^>]*name="motivo"')
        self.assertIn("Motivo del borrado", html)
        self.assertIn('maxlength="500"', html)

    def test_a_cited_record_is_refused_with_its_own_message_when_a_reason_is_given(self):
        with self.app.app_context():
            from mcp_support import survey_values
            values = survey_values("Con encuesta")
            record_id = values["cliente_id"]
            db.session.execute(SatisfaccionCliente.__table__.insert().values(
                **values, fecha_encuesta=date(2026, 1, 1), puntuacion=8))
            db.session.commit()
        self.login(ADMIN)
        response = self.client.post(f"{BASE}/{record_id}/eliminar", data={"motivo": REASON},
                                    follow_redirects=True)
        self.assertIn("tiene encuestas", response.get_data(as_text=True))
        self.assertEqual(1, self.count(Cliente))


class JsonApiReasonTestCase(RegisterRoutesBase):
    """The JSON API of a register is the same delete: it needs the reason too."""

    BASE = "/rol_responsabilidad/"

    def setUp(self):
        super().setUp()
        self.client.auto_reason = False
        from app.services import roles_responsibilities
        self.record_id = self.seed_with(roles_responsibilities, {"rol": "Responsable de calidad"})
        self.login(ADMIN)

    def test_a_delete_without_a_reason_is_refused_and_nothing_is_deleted(self):
        for kwargs in ({}, {"json": {"motivo": "  "}}, {"json": {"otro": "x"}}):
            with self.subTest(kwargs=kwargs):
                response = self.client.delete(f"{self.BASE}{self.record_id}",
                                              headers={"Accept": "application/json"}, **kwargs)
                self.assertEqual(422, response.status_code)
                self.assertEqual(1, self.count(RolResponsabilidad))
        self.assertEqual(["create"], self.actions())

    def test_a_json_or_form_reason_is_stored(self):
        self.client.delete(f"{self.BASE}{self.record_id}", json={"motivo": REASON})
        with self.app.app_context():
            self.assertEqual(REASON, AuditLog.query.filter_by(action="delete").one().motivo)
        self.assertEqual(0, self.count(RolResponsabilidad))


class AuditScreenReasonTestCase(AuditLogScreenBase):
    def add_delete(self, motivo):
        with self.app.app_context():
            row = AuditLog(entity_type="clientes", entity_id=3, action="delete", actor_label="Ana",
                           channel="web", before={"nombre": "X"}, motivo=motivo)
            db.session.add(row)
            db.session.commit()
            return row.id

    def test_the_entry_page_shows_the_reason_escaped(self):
        entry = self.add_delete("<b>Duplicado</b> & revisado")
        html = self.entry(entry).get_data(as_text=True)
        self.assertIn("Motivo del borrado", html)
        self.assertIn("&lt;b&gt;Duplicado&lt;/b&gt; &amp; revisado", html)
        self.assertNotIn("<b>Duplicado</b>", html)

    def test_the_list_shows_the_reason_and_other_entries_show_no_reason(self):
        entry = self.add_delete(REASON)
        other = self.add("risks", 1, "update", before={"a": 1}, after={"a": 2})
        self.assertIn(REASON, self.page())
        self.assertNotIn("Motivo del borrado", self.entry(other).get_data(as_text=True))
        self.assertIn(REASON, self.entry(entry).get_data(as_text=True))

    def test_an_old_delete_without_a_reason_still_opens(self):
        entry = self.add_delete(None)
        self.assertEqual(200, self.entry(entry).status_code)


class McpReasonTestCase(McpDbCase):
    async def test_registro_auditoria_returns_the_reason(self):
        rows = [AuditLog(entity_type="clientes", entity_id=1, action="delete", actor_label="Ana",
                         channel="web", before={"nombre": "X"}, motivo=REASON),
                AuditLog(entity_type="clientes", entity_id=2, action="create", actor_label="Ana",
                         channel="web", after={"nombre": "Y"})]
        db.session.add_all(rows)
        db.session.commit()
        who = mcp_actor(ADMIN, scopes=("read",))
        listed = await self.call(who, "qms_list", {"module": "registro_auditoria"})
        self.assertFalse(listed.is_error)
        by_id = {item["id"]: item for item in listed.structured_content["items"]}
        self.assertEqual([REASON, None], [by_id[r.id]["motivo"] for r in rows])
        got = await self.call(who, "qms_get", {"module": "registro_auditoria", "id": rows[0].id})
        self.assertEqual(REASON, got.structured_content["motivo"])
