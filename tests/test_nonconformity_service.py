"""Nonconformity service: the pilot every other module's service copies.

Runs against an in-memory database with the audit flush guard installed, so a
write that forgets its audit row fails the test instead of passing silently.
"""

from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

from test_audit import AuditDbBase
from mcp_support import McpDbCase, mcp_actor

from app.extensions import db
from app.models import (
    AuditLog, EstadoNoConformidad, GravedadNoConformidad, NoConformidad, OrigenNoConformidad,
    RoleEnum,
)
from app.services.actor import Actor

ADMIN, AUDITOR, OPERATIVO = (
    RoleEnum.ADMINISTRADOR,
    RoleEnum.AUDITOR,
    RoleEnum.OPERATIVO,
)


def actor(role=OPERATIVO, channel="web", user_id=7, scopes=None) -> Actor:
    return Actor(
        user_id=user_id,
        label=f"user{user_id}",
        role=role,
        channel=channel,
        scopes=None if scopes is None else frozenset(scopes),
        reason="Motivo de prueba",  # every audited delete needs one
    )


def service():
    from app.services import nonconformities

    return nonconformities


def errors():
    from app.services import errors as domain_errors

    return domain_errors


VALID = {
    "descripcion": "Pieza fuera de tolerancia",
    "fecha_detectada": date(2026, 10, 1),
    "responsable": "Ana",
}


class ServiceBase(AuditDbBase):
    def setUp(self) -> None:
        super().setUp()
        from app.services import audit

        self.audit = audit
        self.addCleanup(audit.install_audit_guard(db.session, audit.AUDITED_MODELS))

    def seed(self, **overrides) -> NoConformidad:
        # Core insert: read tests must not depend on the write API, and core
        # statements bypass the ORM flush guard installed above.
        result = db.session.execute(
            NoConformidad.__table__.insert().values(**(VALID | overrides))
        )
        db.session.commit()
        return db.session.get(NoConformidad, result.inserted_primary_key[0])

    def audit_rows(self):
        return db.session.query(AuditLog).order_by(AuditLog.id).all()


class ReadTestCase(ServiceBase):
    def test_get_returns_the_record_for_every_role(self) -> None:
        nc = self.seed()
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.assertIs(nc, service().get(db.session, actor(role), nc.id))

    def test_get_missing_raises_not_found(self) -> None:
        with self.assertRaises(errors().NotFound):
            service().get(db.session, actor(), 999)

    def test_read_requires_the_read_scope(self) -> None:
        nc = self.seed()
        with self.assertRaises(errors().PermissionDenied):
            service().get(db.session, actor(scopes={"write"}), nc.id)
        with self.assertRaises(errors().PermissionDenied):
            service().list_(db.session, actor(scopes={"write"}))

    def test_list_orders_newest_first_and_filters_like_the_web_list(self) -> None:
        old = self.seed(descripcion="Ruido en Linea", fecha_detectada=date(2026, 9, 1))
        new = self.seed(
            descripcion="Fuga de aceite", fecha_detectada=date(2026, 10, 1),
            estado=EstadoNoConformidad.cerrada,
        )
        who = actor()
        closed, open_ = EstadoNoConformidad.cerrada, EstadoNoConformidad.abierta
        self.assertEqual([new, old], service().list_(db.session, who))
        self.assertEqual([old], service().list_(db.session, who, descripcion="linea"))
        self.assertEqual([new], service().list_(db.session, who, estado=closed))
        self.assertEqual([old], service().list_(db.session, who, fecha_detectada=date(2026, 9, 1)))
        self.assertEqual([], service().list_(db.session, who, descripcion="x", estado=open_))

    def test_list_filters_by_origin_and_severity_given_as_members_or_names(self) -> None:
        customer_major = self.seed(descripcion="Queja", origen=OrigenNoConformidad.cliente,
                                   gravedad=GravedadNoConformidad.mayor)
        audit_minor = self.seed(descripcion="Hallazgo", origen=OrigenNoConformidad.auditoria,
                                gravedad=GravedadNoConformidad.menor)
        self.seed(descripcion="Sin clasificar")
        who = actor()
        self.assertEqual([customer_major], service().list_(db.session, who, origen="cliente"))
        self.assertEqual([audit_minor], service().list_(
            db.session, who, gravedad=GravedadNoConformidad.menor))
        self.assertEqual([customer_major], service().list_(
            db.session, who, origen=OrigenNoConformidad.cliente, gravedad="mayor"))
        self.assertEqual([], service().list_(db.session, who, origen="cliente", gravedad="menor"))

    def test_unknown_enum_filters_are_refused_with_spanish_messages(self) -> None:
        self.seed()
        cases = (
            ({"estado": "Cerrada"}, "El estado no es válido."),
            ({"origen": "Cliente"}, "El origen no es válido."),
            ({"gravedad": "grave"}, "La gravedad no es válida."),
        )
        for listing in (service().list_, service().list_page):
            for filters, message in cases:
                with self.subTest(listing=listing.__name__, filters=filters):
                    with self.assertRaises(errors().ValidationError) as caught:
                        listing(db.session, actor(), **filters)
                    self.assertEqual(message, caught.exception.message)


class WriteBase(ServiceBase):
    def create(self, who=None, **overrides) -> NoConformidad:
        nc = service().create(db.session, who or actor(), VALID | overrides)
        db.session.commit()
        return nc


class CreateTestCase(WriteBase):
    def test_every_role_can_create_and_the_audit_row_holds_the_after_snapshot(self) -> None:
        for role in RoleEnum:
            with self.subTest(role=role.name):
                nc = self.create(actor(role))
                row = self.audit_rows()[-1]
                self.assertEqual(
                    ("no_conformidades", nc.id, "create", "web"),
                    (row.entity_type, row.entity_id, row.action, row.channel),
                )
                self.assertIsNone(row.before)
                self.assertEqual("Pieza fuera de tolerancia", row.after["descripcion"])
                self.assertEqual("Abierta", row.after["estado"])
                self.assertEqual("2026-10-01", row.after["fecha_detectada"])

    def test_create_stamps_creation_and_update_metadata(self) -> None:
        nc = self.create(actor(user_id=7))
        self.assertEqual((7, 7), (nc.created_by_id, nc.updated_by_id))
        self.assertIsNotNone(nc.created_at)
        self.assertEqual(nc.created_at, nc.updated_at)

    def test_state_defaults_to_abierta_and_text_is_trimmed(self) -> None:
        nc = self.create(descripcion="  espacios  ", responsable="  Ana ")
        self.assertEqual(
            ("espacios", "Ana", EstadoNoConformidad.abierta),
            (nc.descripcion, nc.responsable, nc.estado),
        )

    def test_invalid_data_raises_validation_error_and_writes_nothing(self) -> None:
        cases = {
            "blank description": VALID | {"descripcion": "   "},
            "missing description": {k: v for k, v in VALID.items() if k != "descripcion"},
            "missing date": {k: v for k, v in VALID.items() if k != "fecha_detectada"},
            "date as text": VALID | {"fecha_detectada": "2026-10-01"},
            "state is not writable": VALID | {"estado": "abierta"},
            "null state": VALID | {"estado": None},
            "responsable too long": VALID | {"responsable": "x" * 51},
            "unknown field": VALID | {"created_by_id": 1},
            "id is not writable": VALID | {"id": 99},
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(errors().ValidationError):
                    service().create(db.session, actor(), data)
                db.session.rollback()
        self.assertEqual(0, db.session.query(NoConformidad).count())
        self.assertEqual([], self.audit_rows())

    def test_scoped_actor_without_write_is_denied(self) -> None:
        with self.assertRaises(errors().PermissionDenied):
            service().create(db.session, actor(scopes={"read"}), VALID)
        self.assertEqual(0, db.session.query(NoConformidad).count())

    def test_integrity_error_becomes_conflict(self) -> None:
        with patch.object(
            db.session, "flush", side_effect=IntegrityError("stmt", {}, Exception("dup"))
        ):
            with self.assertRaises(errors().Conflict):
                service().create(db.session, actor(), VALID)


class UpdateTestCase(WriteBase):
    def test_update_changes_fields_stamps_and_audits_changed_fields_only(self) -> None:
        nc = self.create(actor(user_id=7))
        created_at = nc.created_at
        service().update(
            db.session, actor(AUDITOR, user_id=8), nc.id,
            {"gravedad": "menor", "responsable": "Luis"},
        )
        db.session.commit()
        self.assertEqual(("menor", "Luis"), (nc.gravedad.name, nc.responsable))
        self.assertEqual((7, 8, created_at), (nc.created_by_id, nc.updated_by_id, nc.created_at))
        row = self.audit_rows()[-1]
        self.assertEqual("update", row.action)
        self.assertIsNone(row.before["gravedad"])
        self.assertEqual("Menor", row.after["gravedad"])
        self.assertEqual("Luis", row.after["responsable"])
        self.assertNotIn("estado", row.after)
        self.assertNotIn("descripcion", row.after)
        self.assertEqual(8, row.after["updated_by_id"])

    def test_update_without_changes_writes_no_audit_row_and_keeps_stamps(self) -> None:
        nc = self.create(actor(user_id=7))
        before = (nc.updated_at, nc.updated_by_id)
        service().update(db.session, actor(user_id=8), nc.id, {"responsable": "Ana"})
        db.session.commit()
        self.assertEqual(1, len(self.audit_rows()))
        self.assertEqual(before, (nc.updated_at, nc.updated_by_id))

    def test_update_missing_raises_not_found(self) -> None:
        with self.assertRaises(errors().NotFound):
            service().update(db.session, actor(), 999, {"responsable": "Eva"})

    def test_update_validates_like_create_and_leaves_the_record_untouched(self) -> None:
        nc = self.create()
        for data in ({"estado": "cerrada"}, {"estado": None}, {"descripcion": " "},
                     {"fecha_detectada": None},
                     {"responsable": "x" * 51}, {"updated_by_id": 3}):
            with self.subTest(data=data):
                with self.assertRaises(errors().ValidationError):
                    service().update(db.session, actor(), nc.id, data)
                db.session.rollback()
        db.session.refresh(nc)
        self.assertEqual("Pieza fuera de tolerancia", nc.descripcion)
        self.assertEqual(1, len(self.audit_rows()))

    def test_scoped_actor_without_write_cannot_update(self) -> None:
        nc = self.create()
        with self.assertRaises(errors().PermissionDenied):
            service().update(db.session, actor(scopes={"read"}), nc.id, {"responsable": "Eva"})

    def test_integrity_error_becomes_conflict(self) -> None:
        nc = self.create()
        with patch.object(
            db.session, "flush", side_effect=IntegrityError("stmt", {}, Exception("dup"))
        ):
            with self.assertRaises(errors().Conflict):
                service().update(db.session, actor(), nc.id, {"responsable": "Eva"})


class DeleteTestCase(WriteBase):
    def test_admin_deletes_and_the_audit_row_holds_the_before_snapshot(self) -> None:
        nc = self.create()
        nc_id = nc.id
        service().delete(db.session, actor(ADMIN), nc_id)
        db.session.commit()
        self.assertIsNone(db.session.get(NoConformidad, nc_id))
        row = self.audit_rows()[-1]
        self.assertEqual(("delete", nc_id), (row.action, row.entity_id))
        self.assertIsNone(row.after)
        self.assertEqual("Pieza fuera de tolerancia", row.before["descripcion"])
        self.assertEqual("Ana", row.before["responsable"])

    def test_non_admin_roles_are_denied_and_the_record_survives(self) -> None:
        nc = self.create()
        for role in (OPERATIVO, AUDITOR):
            with self.subTest(role=role.name):
                with self.assertRaises(errors().PermissionDenied):
                    service().delete(db.session, actor(role), nc.id)
        self.assertIsNotNone(db.session.get(NoConformidad, nc.id))
        self.assertEqual(1, len(self.audit_rows()))

    def test_mcp_channel_never_deletes_even_for_admin(self) -> None:
        nc = self.create()
        with self.assertRaises(errors().PermissionDenied):
            service().delete(db.session, actor(ADMIN, channel="mcp"), nc.id)
        self.assertIsNotNone(db.session.get(NoConformidad, nc.id))

    def test_scoped_admin_without_write_is_denied(self) -> None:
        nc = self.create()
        with self.assertRaises(errors().PermissionDenied):
            service().delete(db.session, actor(ADMIN, scopes={"read"}), nc.id)

    def test_delete_missing_raises_not_found(self) -> None:
        with self.assertRaises(errors().NotFound):
            service().delete(db.session, actor(ADMIN), 999)

    def test_integrity_error_becomes_conflict(self) -> None:
        nc = self.create()
        with patch.object(
            db.session, "flush", side_effect=IntegrityError("stmt", {}, Exception("fk"))
        ):
            with self.assertRaises(errors().Conflict):
                service().delete(db.session, actor(ADMIN), nc.id)



class ProviderLinkTestCase(WriteBase):
    """A nonconformity whose origin is ``proveedor`` may name the provider (EP4)."""

    def provider(self, nombre: str = "Aceros del Norte") -> int:
        from app.models import EstadoProveedor, Proveedor, TipoSuministro

        result = db.session.execute(Proveedor.__table__.insert().values(
            nombre=nombre, tipo_suministro=TipoSuministro.producto,
            estado=EstadoProveedor.pendiente))
        db.session.commit()
        return result.inserted_primary_key[0]

    def refused(self, call, *args) -> str:
        with self.assertRaises(errors().ValidationError) as caught:
            call(db.session, actor(), *args)
        db.session.rollback()
        return caught.exception.message

    def test_a_supplier_nonconformity_names_its_provider_and_lists_by_it(self) -> None:
        aceros, otro = self.provider(), self.provider("Otro")
        nc = self.create(origen="proveedor", proveedor_id=aceros)
        db.session.commit()
        self.assertEqual((OrigenNoConformidad.proveedor, aceros), (nc.origen, nc.proveedor_id))
        self.assertEqual(aceros, self.audit_rows()[-1].after["proveedor_id"])
        self.create(origen="proveedor", proveedor_id=otro, descripcion="Otra")
        self.create(origen="proveedor", descripcion="Sin proveedor")
        db.session.commit()
        who = actor()
        self.assertEqual([nc.id], [row.id for row in service().list_(db.session, who,
                                                                     proveedor_id=aceros)])
        rows, total = service().list_page(db.session, who, proveedor_id=otro)
        self.assertEqual((1, "Otra"), (total, rows[0].descripcion))
        for value in (999, "1", None):
            with self.subTest(filter=value):
                expected = 3 if value is None else 0
                self.assertEqual(expected, len(service().list_(db.session, who,
                                                               proveedor_id=value)))
        moved = service().update(db.session, actor(), nc.id, {"proveedor_id": otro})
        self.assertEqual(otro, moved.proveedor_id)

    def test_only_a_supplier_origin_may_name_a_provider(self) -> None:
        aceros = self.provider()
        for origen in ("cliente", None, ""):
            with self.subTest(origen=origen):
                message = self.refused(service().create, VALID | {"origen": origen,
                                                                  "proveedor_id": aceros})
                self.assertEqual(service().PROVIDER_NEEDS_ORIGIN, message)
        message = self.refused(service().create, VALID | {"proveedor_id": aceros})
        self.assertEqual(service().PROVIDER_NEEDS_ORIGIN, message)
        nc = self.seed(origen=OrigenNoConformidad.proceso)
        self.assertEqual(service().PROVIDER_NEEDS_ORIGIN,
                         self.refused(service().update, nc.id, {"proveedor_id": aceros}))
        self.assertEqual(0, db.session.query(NoConformidad).filter(
            NoConformidad.proveedor_id.is_not(None)).count())

    def test_changing_the_origin_away_needs_the_provider_cleared_first(self) -> None:
        aceros = self.provider()
        nc = self.create(origen="proveedor", proveedor_id=aceros)
        db.session.commit()
        for origen in ("cliente", None):
            with self.subTest(origen=origen):
                message = self.refused(service().update, nc.id, {"origen": origen})
                self.assertEqual(service().CLEAR_PROVIDER_FIRST, message)
                self.assertIn("proveedor", message)
        cleared = service().update(db.session, actor(), nc.id,
                                   {"origen": "cliente", "proveedor_id": None})
        self.assertEqual((OrigenNoConformidad.cliente, None),
                         (cleared.origen, cleared.proveedor_id))

    def test_an_unknown_provider_is_refused(self) -> None:
        self.provider()
        for value, words in ((999, "ningún proveedor"), (2 ** 40, "ningún proveedor"),
                             ("1", "número entero"), (True, "número entero")):
            with self.subTest(proveedor_id=value):
                message = self.refused(service().create, VALID | {"origen": "proveedor",
                                                                  "proveedor_id": value})
                self.assertIn(words, message)
        self.assertEqual(0, db.session.query(NoConformidad).count())

    def test_records_without_a_provider_stay_valid(self) -> None:
        nc = self.seed(origen=OrigenNoConformidad.proveedor)
        self.assertIsNone(nc.proveedor_id)
        changed = service().update(db.session, actor(), nc.id, {"descripcion": "Revisada"})
        self.assertEqual(("Revisada", None), (changed.descripcion, changed.proveedor_id))
        cleared = service().update(db.session, actor(), nc.id, {"proveedor_id": None,
                                                                "origen": "otro"})
        self.assertEqual(OrigenNoConformidad.otro, cleared.origen)


class OutputDispositionTestCase(WriteBase):
    def setUp(self):
        super().setUp()
        from app.models import Person, ProcesoOperacion
        self.authority = db.session.execute(Person.__table__.insert().values(
            nombre="Authority")).inserted_primary_key[0]
        self.process = db.session.execute(ProcesoOperacion.__table__.insert().values(
            proceso="Production")).inserted_primary_key[0]
        db.session.commit()

    def test_concession_round_trips_audits_and_partial_updates_keep_its_gate(self):
        from app.models import TratamientoSalidaNoConforme
        nc = self.create(proceso_id=self.process, tratamiento="concesion",
                         concesion_autorizada_por_id=self.authority,
                         fecha_concesion=date(2026, 10, 2), justificacion_concesion="  Accepted  ")
        self.assertEqual((TratamientoSalidaNoConforme.concesion, self.process, self.authority,
                          date(2026, 10, 2), "Accepted"),
                         (nc.tratamiento, nc.proceso_id, nc.concesion_autorizada_por_id,
                          nc.fecha_concesion, nc.justificacion_concesion))
        self.assertEqual("Concesión", self.audit_rows()[-1].after["tratamiento"])
        service().update(db.session, actor(), nc.id, {"descripcion": "Revised"})
        db.session.commit()
        for data in ({"tratamiento": "correccion"}, {"tratamiento": None},
                     {"concesion_autorizada_por_id": None}, {"fecha_concesion": None}):
            with self.subTest(data=data):
                before = self.audit.snapshot(nc)
                rows = len(self.audit_rows())
                with self.assertRaises(errors().ValidationError) as caught:
                    service().update(db.session, actor(), nc.id, data)
                self.assertIn("concesión", caught.exception.message)
                self.assertEqual(before, self.audit.snapshot(nc))
                self.assertEqual(rows, len(self.audit_rows()))
        service().update(db.session, actor(), nc.id, {
            "tratamiento": "reproceso", "concesion_autorizada_por_id": None,
            "fecha_concesion": None, "justificacion_concesion": "", "proceso_id": None})
        db.session.commit()
        self.assertEqual(("reproceso", None, None, None, None),
                         (nc.tratamiento.name, nc.concesion_autorizada_por_id,
                          nc.fecha_concesion, nc.justificacion_concesion, nc.proceso_id))

    def test_invalid_dispositions_references_and_dates_write_nothing(self):
        from datetime import datetime
        from app.models import TratamientoSalidaNoConforme
        for treatment in (None, "", *TratamientoSalidaNoConforme):
            for authority, on in ((None, None), (self.authority, None),
                                  (None, date(2026, 10, 2)),
                                  (self.authority, date(2026, 10, 2))):
                valid = ((treatment is TratamientoSalidaNoConforme.concesion)
                         == (authority is not None and on is not None)
                         and ((authority is None) == (on is None)))
                if valid:
                    continue
                with self.subTest(treatment=treatment, authority=authority, on=on):
                    with self.assertRaises(errors().ValidationError):
                        service().create(db.session, actor(), VALID | {
                            "tratamiento": treatment, "concesion_autorizada_por_id": authority,
                            "fecha_concesion": on})
                    self.assertEqual(0, db.session.query(NoConformidad).count())
                    self.assertEqual([], self.audit_rows())
        for data in ({"proceso_id": 999}, {"proceso_id": 2**40}, {"proceso_id": True},
                     {"proceso_id": "1"}, {"concesion_autorizada_por_id": 999},
                     {"tratamiento": "Concesión"}, {"fecha_concesion": "2026-10-02"},
                     {"fecha_concesion": datetime(2026, 10, 2)},
                     {"justificacion_concesion": 7}):
            with self.subTest(data=data):
                with self.assertRaises(errors().ValidationError):
                    service().create(db.session, actor(), VALID | data)
                self.assertEqual(0, db.session.query(NoConformidad).count())
                self.assertEqual([], self.audit_rows())

    def test_process_filter_combines_with_existing_filters_and_pagination(self):
        linked = self.create(proceso_id=self.process, origen="proceso")
        self.create(descripcion="Unlinked")
        for listing in (service().list_, service().list_page):
            for value in (999, 2**40, "1", True):
                with self.subTest(listing=listing.__name__, value=value):
                    result = listing(db.session, actor(), proceso_id=value)
                    self.assertEqual(([], 0) if listing is service().list_page else [], result)
        self.assertEqual([linked], service().list_(db.session, actor(),
                                                  proceso_id=self.process, origen="proceso"))
        self.assertEqual(([linked], 1), service().list_page(db.session, actor(),
                                                          proceso_id=self.process))
        self.assertEqual([], service().list_(db.session, actor(), proceso_id=self.process,
                                             origen="cliente"))
        self.assertEqual(2, len(service().list_(db.session, actor())))

    def test_cited_concession_authority_cannot_be_deleted_without_foreign_keys(self):
        from app.services import people
        self.create(tratamiento="concesion", concesion_autorizada_por_id=self.authority,
                    fecha_concesion=date(2026, 10, 2))
        with self.assertRaises(errors().Conflict) as caught:
            people.delete(db.session, actor(ADMIN), self.authority)
        self.assertEqual(people.STILL_REFERENCED, caught.exception.message)


class McpDispositionTestCase(McpDbCase):
    async def test_mcp_writable_fields_and_disposition_round_trip(self):
        from app.mcp_server.registry import MODULES
        from app.services import nonconformities
        self.assertEqual(nonconformities.WRITABLE_FIELDS,
                         {field.name for field in MODULES["no_conformidades"].fields})
        authority, process = self.seed("personas"), self.seed("procesos")
        result = await self.call(mcp_actor(), "qms_create", {
            "module": "no_conformidades", "data": {
                "descripcion": "Output", "fecha_detectada": "2026-10-01",
                "proceso_id": process, "tratamiento": "concesion",
                "concesion_autorizada_por_id": authority, "fecha_concesion": "2026-10-02",
                "justificacion_concesion": "Accepted"}})
        self.assertFalse(result.is_error, result.content)
        record = result.structured_content
        self.assertEqual((process, "Concesión", authority, "2026-10-02", "Accepted"),
                         tuple(record[key] for key in (
                             "proceso_id", "tratamiento", "concesion_autorizada_por_id",
                             "fecha_concesion", "justificacion_concesion")))
        before = await self.call(mcp_actor(), "qms_get", {
            "module": "no_conformidades", "id": record["id"]})
        refused = await self.call(mcp_actor(), "qms_update", {
            "module": "no_conformidades", "id": record["id"], "data": {"tratamiento": None}})
        self.assertTrue(refused.is_error)
        kept = await self.call(mcp_actor(), "qms_get", {
            "module": "no_conformidades", "id": record["id"]})
        self.assertEqual(before.structured_content, kept.structured_content)
        cleared = await self.call(mcp_actor(), "qms_update", {
            "module": "no_conformidades", "id": record["id"], "data": {
                "tratamiento": "desecho", "concesion_autorizada_por_id": None,
                "fecha_concesion": None}})
        self.assertFalse(cleared.is_error, cleared.content)
        self.assertEqual(("Desecho", None, None), tuple(cleared.structured_content[key]
                         for key in ("tratamiento", "concesion_autorizada_por_id", "fecha_concesion")))


if __name__ == "__main__":
    unittest.main()
