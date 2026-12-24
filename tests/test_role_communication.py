"""Roles communicated and understood, and roles cited by QMS changes (5.3, S7).

Awareness sessions cite the roles whose responsibilities and authorities were
communicated (``role_ids``), editable only while the session is a draft, like
its document revisions (A14); QMS changes cite the roles they affect
(``roles``) under the rules of their processes and documents (A16). The role
page shows, for each person holding the role, their latest closed session
citing it where they attended, or «Pendiente», and lists the changes citing it,
each only to users who may read them (A15). A role either table cites cannot be
deleted (A17). Service, web and MCP rules, and one preservation test for each
existing command the change touches.
"""

from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

from mcp_support import ADMIN, AUDITOR, OPERATIVO, McpDbCase, mcp_actor
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from test_awareness import RESULT, seed_people
from test_awareness import VALID as SESSION
from test_change_screens import BASE as CHANGES
from test_change_screens import CHANGE_FORM, ChangeScreensBase
from test_communication_independent import hashes
from test_nonconformity_service import ServiceBase, actor, errors
from test_qms_changes import Helpers

from app.extensions import db
from app.mcp_server import registry
from app.models import AwarenessResult, CambioSGC, RolResponsabilidad
from app.services import people
from app.services import policy as central_policy
from app.services.actor import Actor
from app.services.policy import Action, Resource

WEB = Actor(None, "test", ADMIN, "web", reason="Motivo de prueba")
SESSIONS, ROLES = "/sensibilizacion", "/roles"
INVALID_ROLE = "El campo «{key}» no corresponde a ningún rol."
NOT_A_LIST = "El campo «role_ids» debe ser una lista de identificadores."
ROLES_NOT_A_LIST = "El campo «roles» debe ser una lista de identificadores de rol."
REINFORCE = dict(result="requiere_refuerzo", method="pregunta", reinforcement_action="Repetir")


def aw():
    from app.services import awareness

    return awareness


def qc():
    from app.services import qms_changes

    return qms_changes


def rr():
    from app.services import roles_responsibilities

    return roles_responsibilities


def new_role(name: str = "Calidad", **values) -> int:
    """Core insert of a role, which is not under test."""
    result = db.session.execute(RolResponsabilidad.__table__.insert().values(rol=name, **values))
    db.session.commit()
    return result.inserted_primary_key[0]


def links(table: str) -> int:
    return db.session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def results_of(attendees, outcomes=None) -> dict:
    """A closed session's results: understood unless ``outcomes`` says it needs reinforcement."""
    outcomes = outcomes or {}
    return {str(pid): dict(REINFORCE) if outcomes.get(pid) == "refuerzo" else dict(RESULT)
            for pid in attendees}


class AwarenessRolesBase(ServiceBase):
    def setUp(self) -> None:
        super().setUp()
        seed_people()  # 1 presenter, 2 attendee, 3 inactive

    def session(self, **changes):
        row = aw().create(db.session, WEB, SESSION | changes)
        db.session.commit()
        return row

    def closed(self, day: date, role_ids, attendees, outcomes=None):
        row = self.session(fecha=day, role_ids=list(role_ids), attendee_ids=list(attendees),
                           evidence="Acta", results=results_of(attendees, outcomes))
        aw().close(db.session, WEB, row.id)
        db.session.commit()
        return row

    def rows(self, entity: str):
        return [row for row in self.audit_rows() if row.entity_type == entity]

    def reject(self, message: str, call) -> None:
        before = hashes()
        with self.assertRaises(errors().ValidationError) as caught:
            call()
        self.assertEqual(message, caught.exception.message)
        self.assertEqual(before, hashes())  # nothing stored, nothing audited
        db.session.rollback()


class SessionRolesTestCase(AwarenessRolesBase):
    def test_a_draft_cites_roles_stored_in_order_and_audited(self) -> None:
        direccion, calidad = new_role("Dirección"), new_role("Calidad")
        row = self.session(role_ids=[calidad, direccion, calidad])
        self.assertEqual([direccion, calidad], row.role_ids)
        created = self.rows("awareness_sessions")[-1]
        self.assertEqual(("create", [direccion, calidad]),
                         (created.action, created.after["role_ids"]))
        self.assertEqual(2, links("awareness_roles"))

    def test_a_draft_replaces_and_drops_its_roles_and_an_unchanged_list_writes_nothing(self) -> None:
        direccion, calidad = new_role("Dirección"), new_role("Calidad")
        row = self.session(role_ids=[direccion, calidad])
        aw().update(db.session, WEB, row.id, {"role_ids": [calidad]})
        db.session.commit()
        self.assertEqual([calidad], row.role_ids)
        changed = self.rows("awareness_sessions")[-1]
        self.assertEqual(("update", [direccion, calidad], [calidad]),
                         (changed.action, changed.before["role_ids"], changed.after["role_ids"]))
        before = hashes()
        aw().update(db.session, WEB, row.id, {"role_ids": [calidad, calidad]})
        db.session.commit()
        self.assertEqual(before, hashes())
        aw().update(db.session, WEB, row.id, {"role_ids": []})
        db.session.commit()
        self.assertEqual(([], 0), (row.role_ids, links("awareness_roles")))
        dropped = self.rows("awareness_sessions")[-1]
        self.assertEqual(([calidad], []), (dropped.before["role_ids"], dropped.after["role_ids"]))

    def test_a_closed_session_freezes_its_roles(self) -> None:
        direccion, calidad = new_role("Dirección"), new_role("Calidad")
        row = self.closed(date(2026, 11, 1), [direccion], [1])
        for call in (lambda: aw().update(db.session, WEB, row.id, {"role_ids": []}),
                     lambda: aw().update(db.session, WEB, row.id, {"role_ids": [calidad]}),
                     lambda: aw().delete(db.session, WEB, row.id)):
            self.reject(aw().IMMUTABLE, call)
        self.assertEqual([direccion], row.role_ids)

    def test_unknown_and_malformed_role_ids_are_refused_and_store_nothing(self) -> None:
        calidad = new_role()
        row = self.session()
        for value, message in (
                ([999], INVALID_ROLE.format(key="role_ids")),
                ([calidad, 0], INVALID_ROLE.format(key="role_ids")),
                ([True], NOT_A_LIST), ("1", NOT_A_LIST), ([str(calidad)], NOT_A_LIST),
                (calidad, NOT_A_LIST)):
            with self.subTest(value=value):
                self.reject(message, lambda: aw().create(db.session, WEB,
                                                         SESSION | {"role_ids": value}))
                self.reject(message, lambda: aw().update(db.session, WEB, row.id,
                                                         {"role_ids": value}))
        self.assertEqual(1, db.session.query(type(row)).count())

    def test_deleting_a_draft_drops_its_citations_and_keeps_the_roles(self) -> None:
        calidad = new_role()
        row = self.session(role_ids=[calidad])
        aw().delete(db.session, WEB, row.id)
        db.session.commit()
        self.assertEqual((0, 1), (links("awareness_roles"),
                                  db.session.query(RolResponsabilidad).count()))
        self.assertEqual("delete", self.rows("awareness_sessions")[-1].action)

    def test_sessions_without_roles_keep_creating_updating_and_closing(self) -> None:
        """Preservation: create, update and close work as before with no roles given."""
        calidad = new_role()
        plain = self.session()
        self.assertEqual([], plain.role_ids)
        self.assertEqual([], self.rows("awareness_sessions")[-1].after["role_ids"])
        aw().update(db.session, WEB, plain.id, {"evidence": "Acta", "results": {"1": RESULT}})
        aw().close(db.session, WEB, plain.id)
        db.session.commit()
        self.assertEqual(("cerrada", []), (plain.state.name, plain.role_ids))
        cited = self.session(role_ids=[calidad])
        aw().update(db.session, WEB, cited.id, {"evidence": "Acta", "results": {"1": RESULT}})
        db.session.commit()
        self.assertEqual([calidad], cited.role_ids)  # an update that names no roles keeps them
        aw().close(db.session, WEB, cited.id)
        db.session.commit()
        self.assertEqual(("cerrada", [calidad]), (cited.state.name, cited.role_ids))


class RoleCommunicationTestCase(AwarenessRolesBase):
    def test_each_holder_gets_the_latest_closed_session_citing_the_role_they_attended(self) -> None:
        calidad, otro = new_role("Calidad"), new_role("Otro")
        first = self.closed(date(2026, 1, 10), [calidad], [1, 2], {2: "refuerzo"})
        self.closed(date(2026, 3, 1), [calidad], [1], {1: "refuerzo"})
        tie = self.closed(date(2026, 3, 1), [calidad], [1])  # same date: the higher id wins
        self.session(fecha=date(2026, 6, 1), role_ids=[calidad], attendee_ids=[1, 2])  # a draft
        self.closed(date(2026, 5, 1), [otro], [2])  # cites another role
        holders = people.list_(db.session, WEB)
        found = aw().role_communication(db.session, WEB, calidad, holders)
        self.assertEqual([p.id for p in holders], [s.person.id for s in found])
        self.assertEqual(
            {1: (tie.id, AwarenessResult.comprende),
             2: (first.id, AwarenessResult.requiere_refuerzo), 3: (None, None)},
            {s.person.id: (getattr(s.latest_session, "id", None), s.result) for s in found})

    def test_a_tie_on_the_date_goes_to_the_higher_id_and_an_unattended_later_session_is_ignored(self) -> None:
        calidad = new_role()
        self.closed(date(2026, 3, 1), [calidad], [1], {1: "refuerzo"})
        higher = self.closed(date(2026, 3, 1), [calidad], [1])
        self.closed(date(2026, 4, 1), [calidad], [2])  # later, but person 1 did not attend
        found = aw().role_communication(db.session, WEB, calidad, [people.get(db.session, WEB, 1)])
        self.assertEqual([(higher.id, AwarenessResult.comprende)],
                         [(s.latest_session.id, s.result) for s in found])

    def test_it_needs_the_read_grant_of_awareness_and_no_holders_means_no_rows(self) -> None:
        calidad = new_role()
        holders = people.list_(db.session, WEB)
        with self.assertRaises(errors().PermissionDenied):
            aw().role_communication(db.session, actor(scopes={"write"}), calidad, holders)
        self.assertEqual([], aw().role_communication(db.session, WEB, calidad, []))


class ChangeRolesTestCase(Helpers, ServiceBase):
    def test_the_list_replaces_the_links_and_travels_in_the_audit_rows(self) -> None:
        direccion, calidad, compras = new_role("Dirección"), new_role("Calidad"), new_role(
            "Compras")
        change = self.change(roles=[direccion])
        self.assertEqual([direccion], change.rol_ids)
        self.assertEqual([direccion], self.rows("cambios_sgc")[-1].after["roles"])
        edited = self.edit(change.id, {"roles": [compras, calidad]})
        self.assertEqual(sorted([calidad, compras]), edited.rol_ids)
        self.assertEqual(["Calidad", "Compras"], [role.rol for role in edited.roles])
        row = self.rows("cambios_sgc")[-1]
        self.assertEqual(("update", ({"roles": [direccion]}, {"roles": sorted([calidad, compras])})),
                         (row.action, self.diff(row)))
        cleared = self.edit(change.id, {"roles": None})
        self.assertEqual(([], 0), (cleared.rol_ids, links("cambio_roles")))
        self.assertEqual(({"roles": sorted([calidad, compras])}, {"roles": []}),
                         self.diff(self.rows("cambios_sgc")[-1]))

    def test_an_unchanged_list_writes_nothing(self) -> None:
        calidad = new_role()
        change = self.change(roles=[calidad])
        self.edit(change.id, {"roles": [calidad, calidad], "titulo": change.titulo})
        self.assertEqual(["create"], [row.action for row in self.rows("cambios_sgc")])

    def test_unknown_and_malformed_ids_are_refused(self) -> None:
        calidad = new_role()
        change = self.change()
        for value, expected in (
                ([calidad, 999, 998], "Roles desconocidos en «roles»: 998, 999."),
                ([0], "Roles desconocidos en «roles»: 0."),
                ("1", ROLES_NOT_A_LIST), ([True], ROLES_NOT_A_LIST),
                ([str(calidad)], ROLES_NOT_A_LIST), (calidad, ROLES_NOT_A_LIST)):
            with self.subTest(value=value):
                for call, args in ((qc().changes.create, (self.base(change) | {"roles": value},)),
                                   (qc().changes.update, (change.id, {"roles": value}))):
                    self.assertEqual(expected, self.refused(
                        errors().ValidationError, call, actor(ADMIN), *args, today=date(2026, 10, 21)))
        self.assertEqual((1, 0), (db.session.query(CambioSGC).count(), links("cambio_roles")))

    @staticmethod
    def base(change) -> dict:
        from test_qms_changes import CHANGE

        return CHANGE | {"responsable_id": change.responsable_id}

    def test_an_approved_change_still_takes_roles_and_a_closed_one_does_not(self) -> None:
        direccion, calidad = new_role("Dirección"), new_role("Calidad")
        approved = self.approved()
        message = self.refused(errors().ValidationError, qc().changes.update, actor(ADMIN),
                               approved.id, {"titulo": "Otro"}, today=date(2026, 10, 21))
        self.assertEqual(qc().PLAN_FIXED.format(campos="«titulo»"), message)
        self.assertIn("los roles", message)
        edited = self.edit(approved.id, {"roles": [direccion]})
        self.assertEqual([direccion], edited.rol_ids)
        for make in (self.implemented, self.cancelled):
            closed = make()
            message = self.refused(errors().ValidationError, qc().changes.update, actor(ADMIN),
                                   closed.id, {"roles": [calidad]}, today=date(2026, 10, 21))
            self.assertEqual(qc().READ_ONLY[closed.estado], message)
            self.assertEqual([], closed.rol_ids)

    def test_a_proposed_change_goes_with_its_role_links_audited(self) -> None:
        calidad = new_role()
        change = self.change(roles=[calidad])
        kept = self.change(titulo="Otro", roles=[calidad])
        qc().changes.delete(db.session, actor(ADMIN), change.id)
        db.session.commit()
        self.assertEqual((1, 1), (links("cambio_roles"), db.session.query(RolResponsabilidad).count()))
        row = self.rows("cambios_sgc")[-1]
        self.assertEqual(("delete", change.id, [calidad]),
                         (row.action, row.entity_id, row.before["roles"]))
        self.assertEqual([kept.id], self.ids(db.session.query(CambioSGC).all()))

    def test_changes_without_roles_keep_creating_and_updating(self) -> None:
        """Preservation: create and update work as before with no roles given."""
        calidad = new_role()
        plain = self.change()
        self.assertEqual(([], []), (plain.rol_ids, self.rows("cambios_sgc")[-1].after["roles"]))
        cited = self.change(titulo="Con rol", roles=[calidad])
        edited = self.edit(cited.id, {"titulo": "Con rol y otro título"})  # names no roles
        self.assertEqual(([calidad], "Con rol y otro título"), (edited.rol_ids, edited.titulo))
        self.assertEqual(self.diff(self.rows("cambios_sgc")[-1])[0].keys(), {"titulo"})

    def test_the_changes_citing_a_role_come_in_the_registers_order(self) -> None:
        calidad, otro = new_role("Calidad"), new_role("Otro")
        old = self.change(titulo="Antiguo", roles=[calidad], fecha_propuesta=date(2026, 10, 1))
        recent = self.change(titulo="Reciente", roles=[calidad, otro],
                             fecha_propuesta=date(2026, 10, 5))
        self.change(titulo="Ajeno", roles=[otro])
        closed = self.cancelled(roles=[calidad], titulo="Cancelado",
                                fecha_propuesta=date(2026, 10, 2))
        found = qc().citing_role(db.session, actor(OPERATIVO), calidad)
        self.assertEqual([recent.id, closed.id, old.id], self.ids(found))
        self.assertEqual([], qc().citing_role(db.session, actor(OPERATIVO), 999))
        with self.assertRaises(errors().PermissionDenied):
            qc().citing_role(db.session, actor(scopes={"write"}), calidad)


class RoleDeleteTestCase(Helpers, ServiceBase):
    def cite_in_session(self, rol_id: int) -> None:
        owner = self.person("Titular")
        aw().create(db.session, WEB, {"fecha": date(2026, 11, 1), "presenter_id": owner,
                                      "topic_a": True, "attendee_ids": [owner],
                                      "role_ids": [rol_id]})
        db.session.commit()

    def test_a_role_cited_by_a_session_or_a_change_cannot_be_deleted(self) -> None:
        for name, cite in (("sesión", self.cite_in_session),
                           ("cambio", lambda rol_id: self.change(roles=[rol_id]))):
            with self.subTest(citing=name):
                rol_id = new_role(f"Rol {name}")
                cite(rol_id)
                audits = len(self.rows("roles_responsabilidades"))
                self.assertEqual(rr().CITED_AS_EVIDENCE, self.refused(
                    errors().Conflict, rr().delete, WEB, rol_id))
                self.assertIsNotNone(db.session.get(RolResponsabilidad, rol_id))
                self.assertEqual(audits, len(self.rows("roles_responsabilidades")))
        for word in ("sesiones de sensibilización", "cambios del SGC", "en borrador",
                     "como evidencia"):
            self.assertIn(word, rr().CITED_AS_EVIDENCE)
        self.assertEqual(
            "No se puede eliminar un rol que citan requisitos de competencia; "
            "elimínalos o asígnalos a otro rol antes.", rr().IN_USE)  # unchanged

    def test_the_foreign_keys_of_the_citations_map_to_their_own_refusal(self) -> None:
        self.assertEqual({"fk_awareness_roles_rol_id_roles_responsabilidades",
                          "fk_cambio_roles_rol_id_roles_responsabilidades"}, rr().CITATION_FKS)

    def test_a_citation_added_after_the_check_meets_the_foreign_key(self) -> None:
        for name, cite in (("sesión", self.cite_in_session),
                           ("cambio", lambda rol_id: self.change(roles=[rol_id]))):
            with self.subTest(citing=name):
                rol_id = new_role(f"Rol tardío {name}")
                cite(rol_id)
                db.session.execute(text("PRAGMA foreign_keys=ON"))
                with patch.object(rr(), "_in_use", return_value=False), \
                        patch.object(rr(), "cited_by_records", return_value=False):
                    with self.assertRaises(errors().Conflict) as caught:
                        rr().delete(db.session, WEB, rol_id)
                db.session.rollback()
                db.session.execute(text("PRAGMA foreign_keys=OFF"))
                self.assertIsInstance(caught.exception.__cause__, IntegrityError)
                # SQLite does not name the violated key; PostgreSQL does (see below).
                self.assertEqual(rr().IN_USE, caught.exception.message)
                self.assertIsNotNone(db.session.get(RolResponsabilidad, rol_id))
                for named in rr().CITATION_FKS:
                    with patch.object(rr(), "_violated_constraint", return_value=named):
                        self.assertEqual(rr().CITED_AS_EVIDENCE, self.late_message(rol_id))

    def late_message(self, rol_id: int) -> str:
        db.session.execute(text("PRAGMA foreign_keys=ON"))
        with patch.object(rr(), "_in_use", return_value=False), \
                patch.object(rr(), "cited_by_records", return_value=False):
            with self.assertRaises(errors().Conflict) as caught:
                rr().delete(db.session, WEB, rol_id)
        db.session.rollback()
        db.session.execute(text("PRAGMA foreign_keys=OFF"))
        return caught.exception.message

    def tearDown(self) -> None:
        db.session.rollback()
        db.session.execute(text("PRAGMA foreign_keys=OFF"))
        db.session.commit()
        super().tearDown()

    def test_an_uncited_role_is_still_deleted_and_audited(self) -> None:
        """Preservation: the delete of a role nothing cites."""
        rol_id = new_role("Sin citas")
        rr().delete(db.session, WEB, rol_id)
        db.session.commit()
        self.assertIsNone(db.session.get(RolResponsabilidad, rol_id))
        self.assertEqual("delete", self.rows("roles_responsabilidades")[-1].action)


class WebTestCase(ChangeScreensBase):
    def session_form(self, **values) -> dict:
        return {"fecha": "2026-11-01", "presenter_id": str(self.ana), "topic_a": "y",
                "attendee_ids": [str(self.eva)], "revision_ids": [], "evidence": "Acta"} | values

    def session(self, role_ids=(), day=date(2026, 11, 1), attendees=None, close=True,
                outcomes=None) -> int:
        """A session through the service; closed unless ``close`` is false."""
        attendees = attendees or [self.eva]
        with self.app.app_context():
            row = aw().create(db.session, WEB, {
                "fecha": day, "presenter_id": self.ana, "topic_a": True,
                "attendee_ids": attendees, "role_ids": list(role_ids), "evidence": "Acta",
                "results": results_of(attendees, outcomes)})
            if close:
                aw().close(db.session, WEB, row.id)
            db.session.commit()
            return row.id

    def stored_session(self, session_id: int):
        with self.app.app_context():
            from app.models import AwarenessSession

            db.session.expire_all()
            return db.session.get(AwarenessSession, session_id).role_ids

    def holder(self, page: str, name: str) -> str:
        chunks = self.block(page, "titulares").split("<li")
        return next(chunk for chunk in chunks if name in chunk)

    def test_the_session_form_cites_roles_and_the_page_lists_them(self) -> None:
        direccion, calidad = self.role("Dirección"), self.role("Calidad")
        self.login(ADMIN)
        form = self.html(f"{SESSIONS}/nueva")
        self.assertIn(">Calidad</option>", self.select(form, "role_ids"))
        self.assertIn("multiple", self.select(form, "role_ids"))
        response = self.post(f"{SESSIONS}/nueva",
                             self.session_form(role_ids=[str(calidad), str(direccion)]))
        page_url = response.headers["Location"]
        session_id = int(page_url.rsplit("/", 1)[1])
        self.assertEqual([direccion, calidad], self.stored_session(session_id))
        page = self.html(page_url)
        for rol_id, name in ((direccion, "Dirección"), (calidad, "Calidad")):
            self.assertIn(f'href="{ROLES}/{rol_id}">{name}</a>', page)
        edit = self.html(f"{page_url}/editar")
        self.assertIn(f'<option selected value="{calidad}">Calidad</option>', edit)
        self.post(f"{page_url}/editar", self.session_form(role_ids=[str(calidad)]), expect=page_url)
        self.assertEqual([calidad], self.stored_session(session_id))
        self.post(f"{page_url}/editar", self.session_form(), expect=page_url)
        self.assertEqual([], self.stored_session(session_id))
        self.assertIn("Sin roles citados.", self.html(page_url))

    def test_a_closed_session_shows_its_roles_and_cannot_change_them(self) -> None:
        calidad = self.role("Calidad")
        closed = self.session([calidad])
        self.login(ADMIN)
        page = self.html(f"{SESSIONS}/{closed}")
        self.assertIn(f'href="{ROLES}/{calidad}">Calidad</a>', page)
        self.assertEqual(302, self.client.get(f"{SESSIONS}/{closed}/editar").status_code)
        self.post(f"{SESSIONS}/{closed}/editar", self.session_form(), expect=f"{SESSIONS}/{closed}")
        self.assertEqual([calidad], self.stored_session(closed))

    def test_the_change_form_cites_roles_and_the_page_and_plan_list_them(self) -> None:
        direccion, calidad = self.role("Dirección"), self.role("Calidad")
        self.login(ADMIN)
        form = self.html(f"{CHANGES}/nuevo")
        self.assertIn(">Calidad</option>", self.select(form, "roles"))
        change = self.created(self.form_of(roles=[str(calidad), str(direccion)]))
        with self.app.app_context():
            self.assertEqual([direccion, calidad], self.stored(change).rol_ids)
        page = self.html(f"{CHANGES}/{change}")
        for rol_id, name in ((direccion, "Dirección"), (calidad, "Calidad")):
            self.assertIn(f'href="{ROLES}/{rol_id}">{name}</a>', self.block(page, "roles"))
        plan = self.pdf_html(f"{CHANGES}/{change}/pdf", "app.routes.change_routes")
        self.assertIn("Calidad, Dirección", self.text(plan))  # by name
        edit = self.html(f"{CHANGES}/{change}/editar")
        self.assertIn(f'<option selected value="{calidad}">Calidad</option>',
                      self.select(edit, "roles"))
        self.post(f"{CHANGES}/{change}/editar", self.form_of(titulo="Portal"),
                  expect=f"{CHANGES}/{change}")
        with self.app.app_context():
            self.assertEqual([], self.stored(change).rol_ids)
        self.assertIn("No afecta a ningún rol.",
                      self.block(self.html(f"{CHANGES}/{change}"), "roles"))

    def test_an_approved_change_offers_and_takes_roles(self) -> None:
        calidad = self.role("Calidad")
        approved = self.approved("Aprobado")
        self.login(ADMIN)
        form = self.html(f"{CHANGES}/{approved}/editar")
        self.assertEqual(["comunicacion", "responsable_id", "fecha_prevista",
                          "motivo_fecha_prevista", "procesos", "documentos", "roles"],
                         self.names(form))
        self.post(f"{CHANGES}/{approved}/editar", {
            "comunicacion": "Correo", "responsable_id": str(self.ines),
            "fecha_prevista": "2027-01-31", "motivo_fecha_prevista": "Nueva fecha",
            "roles": [str(calidad)]},
            expect=f"{CHANGES}/{approved}")
        with self.app.app_context():
            self.assertEqual([calidad], self.stored(approved).rol_ids)

    def test_the_role_page_shows_each_holders_latest_session_and_result_or_pending(self) -> None:
        calidad, otro = self.role("Calidad"), self.role("Otro")
        for person in (self.eva, self.luis, self.ines):
            self.hold(calidad, person)
        self.session([calidad], date(2026, 3, 1), [self.eva])
        latest = self.session([calidad], date(2026, 6, 1), [self.eva, self.luis],
                              outcomes={self.eva: "refuerzo"})
        self.session([calidad], date(2026, 8, 1), [self.luis], close=False)  # a draft
        self.session([otro], date(2026, 9, 1), [self.luis, self.ines])  # another role
        self.session([calidad], date(2026, 9, 2), [self.eva, self.luis], close=False)
        self.login(ADMIN)
        page = self.html(f"{ROLES}/{calidad}")
        eva = self.holder(page, "Eva Ruiz")
        self.assertIn(f'href="{SESSIONS}/{latest}">01/06/2026</a>', eva)
        self.assertIn("Requiere refuerzo", self.text(eva))
        luis = self.holder(page, "Luis Gil")
        self.assertIn(f'href="{SESSIONS}/{latest}">01/06/2026</a>', luis)
        self.assertIn("Comprende", self.text(luis))
        ines = self.text(self.holder(page, "Inés Mora"))
        self.assertIn("Pendiente", ines)
        self.assertNotIn("/", ines)  # no date: nothing closed cites the role where she attended
        self.assertNotIn("Pendiente", self.text(eva) + self.text(luis))

    def test_the_status_and_the_changes_show_only_to_users_who_may_read_them(self) -> None:
        calidad = self.role("Calidad")
        self.hold(calidad, self.eva)
        self.session([calidad], date(2026, 6, 1), [self.eva])
        change = self.change("Cambio con rol", roles=[calidad])
        self.login(OPERATIVO)
        page = self.html(f"{ROLES}/{calidad}")
        self.assertIn("01/06/2026", self.holder(page, "Eva Ruiz"))
        self.assertIn(f'href="{CHANGES}/{change}">Cambio con rol</a>', self.block(page, "cambios"))
        real = central_policy.can

        def without(resource):
            def can(actor_, action, found):
                if Resource(found) is resource and Action(action) is Action.READ:
                    return False
                return real(actor_, action, found)
            return can

        with patch.object(central_policy, "can", without(Resource.AWARENESS)):
            page = self.html(f"{ROLES}/{calidad}")
        self.assertNotIn("01/06/2026", page)
        self.assertNotIn("Pendiente", page)
        self.assertIn("Eva Ruiz", self.block(page, "titulares"))
        self.assertIn("Cambio con rol", self.block(page, "cambios"))
        with patch.object(central_policy, "can", without(Resource.QMS_CHANGES)):
            page = self.html(f"{ROLES}/{calidad}")
        self.assertNotIn('id="cambios"', page)
        self.assertNotIn("Cambio con rol", page)
        self.assertIn("01/06/2026", self.holder(page, "Eva Ruiz"))

    def test_the_role_page_lists_the_changes_citing_it_or_says_there_are_none(self) -> None:
        calidad, otro = self.role("Calidad"), self.role("Otro")
        old = self.change("Antiguo", roles=[calidad], fecha_propuesta=date(2026, 10, 1))
        recent = self.change("Reciente", roles=[calidad], fecha_propuesta=date(2026, 10, 5))
        self.change("Ajeno", roles=[otro])
        self.login(ADMIN)
        block = self.block(self.html(f"{ROLES}/{calidad}"), "cambios")
        self.assertLess(block.index("Reciente"), block.index("Antiguo"))
        self.assertNotIn("Ajeno", block)
        self.assertIn(f'href="{CHANGES}/{old}"', block)
        self.assertIn(f'href="{CHANGES}/{recent}"', block)
        spare = self.role("Sin citas")
        self.assertIn("Ningún cambio del SGC cita este rol.",
                      self.block(self.html(f"{ROLES}/{spare}"), "cambios"))

    def test_a_cited_role_offers_no_delete_and_the_refusal_is_flashed(self) -> None:
        by_session, by_change, free = (self.role("Por sesión"), self.role("Por cambio"),
                                       self.role("Libre"))
        self.session([by_session])
        self.change("Cambio", roles=[by_change])
        self.login(ADMIN)
        for rol_id in (by_session, by_change):
            with self.subTest(role=rol_id):
                page = f"{ROLES}/{rol_id}"
                self.assertNotIn(f'action="{page}/eliminar"', self.html(page))
                self.post(f"{page}/eliminar", expect=page)
                self.assertIn(("danger", rr().CITED_AS_EVIDENCE), self.flashes())
                with self.app.app_context():
                    self.assertIsNotNone(db.session.get(RolResponsabilidad, rol_id))
        self.assertIn(f'action="{ROLES}/{free}/eliminar"', self.html(f"{ROLES}/{free}"))
        self.post(f"{ROLES}/{free}/eliminar", expect=f"{ROLES}/")
        self.assertIn(("success", "Rol eliminado."), self.flashes())

    def test_the_role_page_without_citations_shows_what_it_always_did(self) -> None:
        """Preservation: holders, line and requirements without sessions or changes."""
        direccion = self.role("Dirección")
        calidad = self.role("Calidad", reporta_a_id=direccion)
        self.hold(calidad, self.eva)
        self.requirement(calidad)
        self.login(ADMIN)
        page = self.html(f"{ROLES}/{calidad}")
        self.assertIn("Eva Ruiz", self.holder(page, "Eva Ruiz"))
        self.assertIn("Pendiente", self.text(self.holder(page, "Eva Ruiz")))
        self.assertIn("Auditor interno ISO 9001", self.block(page, "requisitos"))
        self.assertIn("Dirección", self.block(page, "linea"))
        self.assertNotIn(f'action="{ROLES}/{calidad}/eliminar"', page)  # its requirement cites it
        self.assertEqual(200, self.client.get(f"{ROLES}/").status_code)


class McpTestCase(McpDbCase):
    def role(self, name: str) -> int:
        row = rr().create(db.session, WEB, {"rol": name})
        db.session.commit()
        return row.id_rol

    async def test_awareness_cites_roles_through_mcp_like_revisions(self) -> None:
        self.seed("personas")
        first, second = self.seed("roles_responsabilidades"), self.role("Calidad")
        who = mcp_actor(OPERATIVO)
        created = await self.call(who, "qms_create", {"module": "sensibilizacion", "data": {
            "fecha": "2020-01-01", "presenter_id": 1, "topic_a": True, "attendee_ids": [1],
            "role_ids": [second, first, second]}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual([first, second], created.structured_content["role_ids"])
        sid = created.structured_content["id"]
        updated = await self.call(who, "qms_update", {
            "module": "sensibilizacion", "id": sid, "data": {"role_ids": [second]}})
        self.assertEqual([second], updated.structured_content["role_ids"])
        got = await self.call(who, "qms_get", {"module": "sensibilizacion", "id": sid})
        self.assertEqual([second], got.structured_content["role_ids"])
        for value, message in (([999], INVALID_ROLE.format(key="role_ids")),
                               (["1"], NOT_A_LIST)):
            refused = await self.call(who, "qms_update", {
                "module": "sensibilizacion", "id": sid, "data": {"role_ids": value}})
            self.assertTrue(refused.is_error)
            self.assertIn(message, refused.content[0].text)
        self.assertEqual([second], aw().get(db.session, WEB, sid).role_ids)
        field = {f.name: f for f in registry.MODULES["sensibilizacion"].fields}["role_ids"]
        self.assertEqual("integer_list", field.type)
        self.assertIn("roles", field.note.lower())

    async def test_a_closed_session_refuses_role_changes_through_mcp(self) -> None:
        self.seed("personas")
        role = self.seed("roles_responsabilidades")
        row = aw().create(db.session, WEB, {
            "fecha": date(2020, 1, 1), "presenter_id": 1, "topic_a": True, "attendee_ids": [1],
            "role_ids": [role], "evidence": "Acta", "results": {"1": RESULT}})
        aw().close(db.session, WEB, row.id)
        db.session.commit()
        refused = await self.call(mcp_actor(OPERATIVO), "qms_update", {
            "module": "sensibilizacion", "id": row.id, "data": {"role_ids": []}})
        self.assertTrue(refused.is_error)
        self.assertIn(aw().IMMUTABLE, refused.content[0].text)
        self.assertEqual([role], aw().get(db.session, WEB, row.id).role_ids)

    async def test_changes_cite_roles_through_mcp_like_processes_and_documents(self) -> None:
        self.seed("personas")
        first, second = self.seed("roles_responsabilidades"), self.role("Calidad")
        who = mcp_actor(AUDITOR)
        data = {"titulo": "Nuevo ERP", "descripcion": "Sustituir la hoja", "origen": "otro",
                "proposito": "Trazabilidad", "responsable_id": 1, "fecha_propuesta": "2026-10-01"}
        with patch("app.mcp_server.registry.local_today", return_value=date(2026, 10, 21)):
            created = await self.call(who, "qms_create", {
                "module": "cambios_sgc", "data": data | {"roles": [second, first]}})
            self.assertFalse(created.is_error, created.content)
            self.assertEqual([first, second], created.structured_content["roles"])
            cid = created.structured_content["id"]
            updated = await self.call(who, "qms_update", {
                "module": "cambios_sgc", "id": cid, "data": {"roles": [first]}})
            self.assertEqual([first], updated.structured_content["roles"])
            for value, message in (([999], "Roles desconocidos en «roles»: 999."),
                                   ("1", ROLES_NOT_A_LIST)):
                refused = await self.call(who, "qms_update", {
                    "module": "cambios_sgc", "id": cid, "data": {"roles": value}})
                self.assertTrue(refused.is_error)
                self.assertIn(message, refused.content[0].text)
            plain = await self.call(who, "qms_create", {
                "module": "cambios_sgc", "data": data | {"titulo": "Sin roles"}})
            self.assertEqual([], plain.structured_content["roles"])
        module = registry.MODULES["cambios_sgc"]
        self.assertEqual("integer_list", {f.name: f for f in module.fields}["roles"].type)
        self.assertEqual(qc().CHANGE_WRITABLE, {f.name for f in module.fields})

    async def test_the_modules_without_the_new_fields_behave_as_before(self) -> None:
        """Preservation: a session and a change written with no roles read back empty."""
        self.seed("personas")
        sid = self.seed("sensibilizacion")
        cid = self.seed("cambios_sgc")
        who = mcp_actor(OPERATIVO)
        session = await self.call(who, "qms_get", {"module": "sensibilizacion", "id": sid})
        change = await self.call(who, "qms_get", {"module": "cambios_sgc", "id": cid})
        self.assertEqual(([], [1]), (session.structured_content["role_ids"],
                                     session.structured_content["attendee_ids"]))
        self.assertEqual(([], []), (change.structured_content["roles"],
                                    change.structured_content["procesos"]))


if __name__ == "__main__":
    unittest.main()
