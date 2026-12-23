"""Nonconformity links for clause 10.2: risks, opportunities and similar nonconformities.

A nonconformity cites the risks and opportunities updated because of it and the
other nonconformities similar to it (``riesgos``, ``oportunidades``, ``similares``;
tables ``nc_riesgos``, ``nc_oportunidades``, ``nc_similares``). The lists replace
the links, duplicates collapse, unknown ids and a self-citation are refused, and
they follow the update rule of the nonconformity (not once closed or cancelled).
The audit rows carry the cited ids before and after. A cited risk, opportunity or
similar nonconformity is never deleted; deleting a citing nonconformity removes
its citations. The MCP module accepts and returns the three lists as optional
fields. Every service case runs with the audit flush guard.
"""

from __future__ import annotations

import unittest
from datetime import date

from mcp_support import McpDbCase, mcp_actor
from test_nonconformity_service import ADMIN, OPERATIVO, VALID, ServiceBase, actor, errors, service

from app.extensions import db
from app.models import EstadoNoConformidad, NoConformidad, Oportunidad, Riesgo

TODAY = date(2026, 10, 17)
LISTS = ("riesgos", "oportunidades", "similares")


class LinksBase(ServiceBase):
    def risk(self, titulo: str = "Fallo de proveedor") -> int:
        return self.insert(Riesgo.__table__, titulo=titulo, descripcion="d", origen="interno",
                           fecha_identificacion=TODAY)

    def opportunity(self, titulo: str = "Nuevo mercado") -> int:
        return self.insert(Oportunidad.__table__, titulo=titulo, descripcion="d",
                           origen="externo", fecha_identificacion=TODAY)

    def insert(self, table, **values) -> int:
        result = db.session.execute(table.insert().values(**values))
        db.session.commit()
        return result.inserted_primary_key[0]

    def create(self, **links) -> NoConformidad:
        found = service().create(db.session, actor(ADMIN), VALID | links)
        db.session.commit()
        return found

    def update(self, nc_id: int, **data) -> NoConformidad:
        found = service().update(db.session, actor(ADMIN), nc_id, data)
        db.session.commit()
        return found

    def ids(self, nc_id: int) -> tuple[list[int], list[int], list[int]]:
        db.session.expire_all()
        found = db.session.get(NoConformidad, nc_id)
        return found.riesgo_ids, found.oportunidad_ids, found.similar_ids


class LinkRulesTestCase(LinksBase):
    def test_each_link_type_is_saved_on_create_and_read_back(self) -> None:
        risk, opportunity, similar = self.risk(), self.opportunity(), self.seed().id
        created = self.create(riesgos=[risk], oportunidades=[opportunity], similares=[similar])
        self.assertEqual(([risk], [opportunity], [similar]), self.ids(created.id))

    def test_update_replaces_each_list_and_an_empty_list_clears_it(self) -> None:
        first, second = self.risk("Uno"), self.risk("Dos")
        created = self.create(riesgos=[first])
        self.update(created.id, riesgos=[second], oportunidades=[self.opportunity()])
        self.assertEqual(([second], 1), (self.ids(created.id)[0], len(self.ids(created.id)[1])))
        self.update(created.id, riesgos=[], oportunidades=None)
        self.assertEqual(([], [], []), self.ids(created.id))

    def test_unknown_ids_are_refused_with_a_message_naming_them(self) -> None:
        known = self.risk()
        for key, message in (("riesgos", "Riesgos desconocidos en «riesgos»: 98, 99."),
                             ("oportunidades", "Oportunidades desconocidas en «oportunidades»: 99."),
                             ("similares", "No conformidades desconocidas en «similares»: 99.")):
            with self.subTest(key=key), self.assertRaises(errors().ValidationError) as caught:
                ids = [98, 99] if key == "riesgos" else [99]
                service().create(db.session, actor(ADMIN), VALID | {key: ids + [known] * (key == "riesgos")})
            self.assertEqual(message, caught.exception.message)
        self.assertEqual(0, db.session.query(NoConformidad).count())

    def test_malformed_lists_are_refused_not_raised(self) -> None:
        for value in ("1", [True], ["1"], [1.5], 3):
            with self.subTest(value=value), self.assertRaises(errors().ValidationError):
                service().create(db.session, actor(ADMIN), VALID | {"riesgos": value})

    def test_duplicate_ids_collapse(self) -> None:
        risk, similar = self.risk(), self.seed().id
        created = self.create(riesgos=[risk, risk, risk], similares=[similar, similar])
        self.assertEqual(([risk], [], [similar]), self.ids(created.id))

    def test_a_nonconformity_cannot_cite_itself_as_similar(self) -> None:
        created = self.create()
        with self.assertRaises(errors().ValidationError) as caught:
            service().update(db.session, actor(ADMIN), created.id, {"similares": [created.id]})
        self.assertEqual(service().SELF_SIMILAR, caught.exception.message)
        db.session.rollback()
        self.assertEqual(([], [], []), self.ids(created.id))

    def test_the_database_refuses_a_self_citation_too(self) -> None:
        from sqlalchemy.exc import IntegrityError
        from app.models import nc_similares

        created = self.create()
        with self.assertRaises(IntegrityError):
            db.session.execute(nc_similares.insert().values(nc_id=created.id,
                                                            similar_id=created.id))
        db.session.rollback()

    def test_links_are_refused_on_a_closed_and_on_a_cancelled_nonconformity(self) -> None:
        risk = self.risk()
        for estado in (EstadoNoConformidad.cerrada, EstadoNoConformidad.cancelada):
            found = self.seed(estado=estado)
            with self.subTest(estado=estado.name), self.assertRaises(
                    errors().ValidationError) as caught:
                service().update(db.session, actor(ADMIN), found.id, {"riesgos": [risk]})
            self.assertEqual(service().READ_ONLY_MESSAGE, caught.exception.message)
            db.session.rollback()
            self.assertEqual(([], [], []), self.ids(found.id))

    def test_an_update_that_changes_nothing_writes_nothing(self) -> None:
        risk = self.risk()
        created = self.create(riesgos=[risk])
        rows = len(self.audit_rows())
        before = created.fecha_actualizacion if hasattr(created, "fecha_actualizacion") else None
        for data in ({}, {"riesgos": [risk]}, {"riesgos": [risk, risk], "similares": []},
                     {"descripcion": VALID["descripcion"], "oportunidades": None}):
            with self.subTest(data=data):
                self.update(created.id, **data)
        self.assertEqual(rows, len(self.audit_rows()))
        self.assertEqual(before, getattr(db.session.get(NoConformidad, created.id),
                                         "fecha_actualizacion", None))

    def test_only_links_changing_is_a_write_with_an_audit_row(self) -> None:
        risk = self.risk()
        created = self.create()
        rows = len(self.audit_rows())
        self.update(created.id, riesgos=[risk])
        self.assertEqual(rows + 1, len(self.audit_rows()))

    def test_the_audit_rows_record_the_cited_ids_before_and_after(self) -> None:
        first, second, similar = self.risk("Uno"), self.risk("Dos"), self.seed().id
        created = self.create(riesgos=[first], similares=[similar])
        create_row = self.audit_rows()[-1]
        self.assertEqual(("create", [first], [], [similar]), (
            create_row.action, create_row.after["riesgos"], create_row.after["oportunidades"],
            create_row.after["similares"]))
        self.update(created.id, riesgos=[first, second], similares=[])
        row = self.audit_rows()[-1]
        links = ("riesgos", "oportunidades", "similares")
        self.assertEqual(("update", {"riesgos": [first], "similares": [similar]},
                          {"riesgos": [first, second], "similares": []}),
                         (row.action, {k: v for k, v in row.before.items() if k in links},
                          {k: v for k, v in row.after.items() if k in links}))
        service().delete(db.session, actor(ADMIN), created.id)
        db.session.commit()
        gone = self.audit_rows()[-1]
        self.assertEqual(("delete", [first, second], [], []), (
            gone.action, gone.before["riesgos"], gone.before["oportunidades"],
            gone.before["similares"]))

    def test_a_cited_risk_and_a_cited_opportunity_cannot_be_deleted(self) -> None:
        from app.services import risks

        risk, opportunity = self.risk(), self.opportunity()
        self.create(riesgos=[risk], oportunidades=[opportunity])
        for register, record_id, message in (
                (risks.risks, risk, risks.RISK_CITED_BY_NONCONFORMITIES),
                (risks.opportunities, opportunity, risks.OPPORTUNITY_CITED_BY_NONCONFORMITIES)):
            with self.subTest(message=message), self.assertRaises(errors().Conflict) as caught:
                register.delete(db.session, actor(ADMIN), record_id)
            self.assertEqual(message, caught.exception.message)
            db.session.rollback()
        self.assertEqual((1, 1), (db.session.query(Riesgo).count(),
                                  db.session.query(Oportunidad).count()))

    def test_a_risk_is_deletable_again_once_the_citation_is_gone(self) -> None:
        from app.services import risks

        risk = self.risk()
        created = self.create(riesgos=[risk])
        self.update(created.id, riesgos=[])
        risks.risks.delete(db.session, actor(ADMIN), risk)
        db.session.commit()
        self.assertEqual(0, db.session.query(Riesgo).count())

    def test_a_nonconformity_cited_as_similar_cannot_be_deleted(self) -> None:
        target = self.seed()
        self.create(similares=[target.id])
        with self.assertRaises(errors().Conflict) as caught:
            service().delete(db.session, actor(ADMIN), target.id)
        self.assertEqual(service().CITED_AS_SIMILAR, caught.exception.message)
        db.session.rollback()
        self.assertIsNotNone(db.session.get(NoConformidad, target.id))

    def test_delete_refusals_change_nothing_with_sqlite_foreign_keys_off(self) -> None:
        # The service refuses before writing, so no foreign key needs to catch it.
        from test_communication_independent import hashes

        from app.services import risks

        risk, opportunity, target = self.risk(), self.opportunity(), self.seed()
        self.create(riesgos=[risk], oportunidades=[opportunity], similares=[target.id])
        db.session.commit()
        db.session.execute(db.text("PRAGMA foreign_keys=0"))
        before = hashes()
        for delete in (lambda: risks.risks.delete(db.session, actor(ADMIN), risk),
                       lambda: risks.opportunities.delete(db.session, actor(ADMIN), opportunity),
                       lambda: service().delete(db.session, actor(ADMIN), target.id)):
            with self.subTest(delete=delete), self.assertRaises(errors().Conflict):
                delete()
            db.session.rollback()
        self.assertEqual(before, hashes())

    def test_nonconformities_citing_each_other_are_both_kept(self) -> None:
        first = self.create()
        second = self.create(similares=[first.id])
        self.update(first.id, similares=[second.id])
        for nc_id in (first.id, second.id):
            with self.subTest(nc_id=nc_id), self.assertRaises(errors().Conflict) as caught:
                service().delete(db.session, actor(ADMIN), nc_id)
            self.assertEqual(service().CITED_AS_SIMILAR, caught.exception.message)
            db.session.rollback()

    def test_deleting_a_citing_nonconformity_removes_its_citations(self) -> None:
        from app.models import nc_oportunidades, nc_riesgos, nc_similares

        risk, opportunity, similar = self.risk(), self.opportunity(), self.seed()
        created = self.create(riesgos=[risk], oportunidades=[opportunity],
                              similares=[similar.id])
        service().delete(db.session, actor(ADMIN), created.id)
        db.session.commit()
        for table in (nc_riesgos, nc_oportunidades, nc_similares):
            self.assertEqual(0, db.session.execute(table.select()).all().__len__())
        self.assertEqual((1, 1, 1), (db.session.query(Riesgo).count(),
                                     db.session.query(Oportunidad).count(),
                                     db.session.query(NoConformidad).filter_by(
                                         id=similar.id).count()))

    def test_the_reverse_lists_name_the_citing_nonconformities(self) -> None:
        risk, opportunity, target = self.risk(), self.opportunity(), self.seed()
        citing = self.create(riesgos=[risk], oportunidades=[opportunity], similares=[target.id])
        who = actor(OPERATIVO)
        self.assertEqual([citing.id], [n.id for n in service().citing_risk(db.session, who, risk)])
        self.assertEqual([citing.id], [n.id for n in service().citing_opportunity(
            db.session, who, opportunity)])
        self.assertEqual([citing.id], [n.id for n in service().citing_similar(
            db.session, who, target.id)])
        self.assertEqual([], service().citing_risk(db.session, who, 999))
        self.assertEqual([], service().citing_risk(db.session, who, "x"))

    def test_the_lists_are_not_writable_through_unknown_keys_alone(self) -> None:
        with self.assertRaises(errors().ValidationError):
            service().create(db.session, actor(ADMIN), VALID | {"riesgo": [1]})


class UnchangedBehaviourTestCase(LinksBase):
    """Without any link field a nonconformity is created and updated as before."""

    def test_create_and_update_without_links_keep_their_previous_behaviour(self) -> None:
        created = self.create()
        self.assertEqual(([], [], []), self.ids(created.id))
        self.assertEqual("Pieza fuera de tolerancia", created.descripcion)
        self.assertEqual(EstadoNoConformidad.abierta, created.estado)
        updated = self.update(created.id, descripcion="Otra", gravedad="mayor")
        self.assertEqual(("Otra", "mayor"), (updated.descripcion, updated.gravedad.name))
        row = self.audit_rows()[-1]
        self.assertEqual({"descripcion": "Pieza fuera de tolerancia", "gravedad": None},
                         {k: v for k, v in row.before.items() if k in ("descripcion", "gravedad")})
        self.assertEqual({"descripcion": "Otra", "gravedad": "Mayor"},
                         {k: v for k, v in row.after.items() if k in ("descripcion", "gravedad")})
        for key in LISTS:  # untouched lists never reach an update row
            self.assertNotIn(key, row.after)
        with self.assertRaises(errors().ValidationError):
            service().update(db.session, actor(ADMIN), created.id, {"id": 5})


class McpLinksTestCase(McpDbCase):
    DATA = {"descripcion": "Pieza fuera de tolerancia", "fecha_detectada": "2026-10-01"}

    def links(self) -> tuple[int, int, int]:
        risk = db.session.execute(Riesgo.__table__.insert().values(
            titulo="R", descripcion="d", origen="interno", fecha_identificacion=TODAY)
        ).inserted_primary_key[0]
        opportunity = db.session.execute(Oportunidad.__table__.insert().values(
            titulo="O", descripcion="d", origen="externo", fecha_identificacion=TODAY)
        ).inserted_primary_key[0]
        similar = self.seed("no_conformidades")
        db.session.commit()
        return risk, opportunity, similar

    def test_the_module_declares_three_optional_integer_lists_for_writing(self) -> None:
        from app.mcp_server import registry

        fields = {f.name: f for f in registry.MODULES["no_conformidades"].fields}
        for key in LISTS:
            self.assertEqual(("integer_list", False), (fields[key].type, fields[key].required))

    async def test_create_update_and_read_carry_the_lists(self) -> None:
        risk, opportunity, similar = self.links()
        who = mcp_actor(ADMIN)
        created = await self.call(who, "qms_create", {"module": "no_conformidades", "data": (
            self.DATA | {"riesgos": [risk], "oportunidades": [opportunity],
                         "similares": [similar]})})
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        self.assertEqual(([risk], [opportunity], [similar]),
                         tuple(record[k] for k in LISTS))
        updated = await self.call(who, "qms_update", {
            "module": "no_conformidades", "id": record["id"],
            "data": {"riesgos": [], "similares": [similar, similar]}})
        self.assertFalse(updated.is_error, updated.content)
        got = await self.call(mcp_actor(OPERATIVO), "qms_get", {
            "module": "no_conformidades", "id": record["id"]})
        self.assertEqual(([], [opportunity], [similar]),
                         tuple(got.structured_content[k] for k in LISTS))
        refused = await self.call(who, "qms_update", {
            "module": "no_conformidades", "id": record["id"], "data": {"riesgos": [999]}})
        self.assertTrue(refused.is_error)
        self.assertIn("Riesgos desconocidos", str(refused.content))

    async def test_clients_that_send_no_list_keep_working(self) -> None:
        who = mcp_actor(ADMIN)
        created = await self.call(who, "qms_create", {"module": "no_conformidades",
                                                      "data": self.DATA})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual(([], [], []), tuple(created.structured_content[k] for k in LISTS))
        updated = await self.call(who, "qms_update", {
            "module": "no_conformidades", "id": created.structured_content["id"],
            "data": {"gravedad": "mayor"}})
        self.assertFalse(updated.is_error, updated.content)
        self.assertEqual("Mayor", updated.structured_content["gravedad"])
        listed = await self.call(who, "qms_list", {"module": "no_conformidades"})
        self.assertEqual(1, listed.structured_content["total"])


if __name__ == "__main__":
    unittest.main()
