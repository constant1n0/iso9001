"""Legacy free-text ``accion_correctiva`` and the product identification (T3 of quality-hardening).

D3: the legacy corrective-action text of nonconformities and audits is no longer editable
(web forms, services, MCP); stored values stay and show read-only as legacy text.
D4: a nonconformity optionally records the product or service, the lot and the quantity
affected, on the form, the page, the PDF, the MCP module and a list filter.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from mcp_support import McpDbCase, mcp_actor
from test_audit_screens import AUD, SYSTEM, ScreensBase
from test_audit_service import VALID as AUDIT_VALID
from test_audit_service import WriteBase as AuditWriteBase
from test_audit_service import actor as audit_actor
from test_nonconformity_links_screens import ADMIN, BASE, FORM, LinksScreensBase
from test_nonconformity_service import ServiceBase, actor

from app.extensions import db
from app.models import Auditoria, NoConformidad, RoleEnum
from app.services import audits, errors, nonconformities

LEGACY_NC = ("La acción correctiva en texto libre es un campo heredado y ya no se modifica: "
             "registre las acciones correctivas.")
LEGACY_AUDIT = ("La acción correctiva en texto libre es un campo heredado y ya no se modifica "
                "en las auditorías: registre las acciones correctivas de sus hallazgos.")
NC_LEGACY_LABEL = "Acción correctiva (texto heredado)"
BASE_DATA = {"descripcion": "Pieza fuera de tolerancia", "fecha_detectada": date(2026, 10, 1)}


class NonconformityLegacyTextServiceTestCase(ServiceBase):
    def test_create_refuses_a_non_empty_legacy_text(self) -> None:
        with self.assertRaises(errors.ValidationError) as caught:
            service().create(db.session, actor(), BASE_DATA | {"accion_correctiva": "Reajustar"})
        self.assertEqual(LEGACY_NC, caught.exception.message)
        self.assertIn("campo heredado", LEGACY_NC)
        self.assertEqual(0, db.session.query(NoConformidad).count())

    def test_create_accepts_an_empty_or_missing_legacy_text(self) -> None:
        for extra in ({}, {"accion_correctiva": ""}, {"accion_correctiva": None},
                      {"accion_correctiva": "  "}):
            with self.subTest(extra=extra):
                created = service().create(db.session, actor(), BASE_DATA | extra)
                self.assertIsNone(created.accion_correctiva)

    def test_update_refuses_a_changed_legacy_text_and_accepts_the_unchanged_one(self) -> None:
        nc = self.seed(accion_correctiva="Texto heredado")
        for changed in ("Otro texto", "", None):
            with self.subTest(changed=changed), self.assertRaises(errors.ValidationError):
                service().update(db.session, actor(), nc.id, {"accion_correctiva": changed})
        rows = len(self.audit_rows())
        service().update(db.session, actor(), nc.id,
                         {"accion_correctiva": "Texto heredado", "contencion": "Lote retenido"})
        self.assertEqual(("Texto heredado", "Lote retenido"),
                         (nc.accion_correctiva, nc.contencion))
        self.assertEqual(rows + 1, len(self.audit_rows()))
        service().update(db.session, actor(), nc.id, {"accion_correctiva": "Texto heredado"})
        self.assertEqual(rows + 1, len(self.audit_rows()))  # nothing changed, nothing written

    def test_an_empty_legacy_text_is_the_unchanged_value_of_a_record_without_one(self) -> None:
        nc = self.seed(accion_correctiva=None)
        service().update(db.session, actor(), nc.id, {"accion_correctiva": "", "lote": "L-1"})
        self.assertEqual((None, "L-1"), (nc.accion_correctiva, nc.lote))


class NonconformityProductServiceTestCase(ServiceBase):
    def create(self, **extra) -> NoConformidad:
        return service().create(db.session, actor(), BASE_DATA | extra)

    def test_product_lot_and_quantity_are_saved_and_audited(self) -> None:
        created = self.create(producto_servicio="  Tornillo M8  ", lote="L-2026-14",
                              cantidad="12.5")
        db.session.commit()
        db.session.expire_all()
        self.assertEqual(("Tornillo M8", "L-2026-14", Decimal("12.500")),
                         (created.producto_servicio, created.lote, created.cantidad))
        self.assertEqual("12.500", self.audit_rows()[-1].after["cantidad"])

    def test_the_three_fields_are_optional_and_can_be_cleared(self) -> None:
        created = self.create()
        self.assertEqual((None, None, None),
                         (created.producto_servicio, created.lote, created.cantidad))
        service().update(db.session, actor(), created.id, {
            "producto_servicio": "Brida", "lote": "A", "cantidad": 3})
        self.assertEqual(Decimal("3"), created.cantidad)
        service().update(db.session, actor(), created.id, {
            "producto_servicio": "", "lote": None, "cantidad": None})
        self.assertEqual((None, None, None),
                         (created.producto_servicio, created.lote, created.cantidad))

    def test_a_quantity_that_is_not_positive_is_refused(self) -> None:
        for bad in (0, "0", -1, "-0.5", "abc", True, "nan", "0.0004", 10 ** 9, "-1e30",
                    -(10 ** 30), "1e-40"):
            with self.subTest(bad=bad), self.assertRaises(errors.ValidationError) as caught:
                self.create(cantidad=bad)
            self.assertIn("cantidad", caught.exception.message)
        self.assertEqual(0, db.session.query(NoConformidad).count())
        with self.assertRaises(errors.ValidationError) as caught:
            self.create(cantidad=0)
        self.assertEqual(nonconformities.QUANTITY_NOT_POSITIVE, caught.exception.message)

    def test_a_quantity_that_rounds_past_the_column_is_refused(self) -> None:
        # 999999999.9995 is below the limit but rounds to 1000000000.000, beyond Numeric(12,3).
        with self.assertRaises(errors.ValidationError) as caught:
            self.create(cantidad="999999999.9995")
        self.assertIn("nueve cifras", caught.exception.message)
        self.assertEqual(0, db.session.query(NoConformidad).count())
        self.assertEqual(Decimal("999999999.999"), self.create(cantidad="999999999.999").cantidad)

    def test_the_texts_are_limited_to_their_columns(self) -> None:
        with self.assertRaises(errors.ValidationError):
            self.create(producto_servicio="x" * 201)
        with self.assertRaises(errors.ValidationError):
            self.create(lote="x" * 101)
        self.create(producto_servicio="x" * 200, lote="x" * 100)

    def test_the_list_filter_matches_product_or_lot_ignoring_case(self) -> None:
        tornillo = self.seed(producto_servicio="Tornillo M8", lote="L-1")
        brida = self.seed(producto_servicio="Brida", lote="TORN-77")
        self.seed()
        who = actor()

        def ids(text):
            return {nc.id for nc in service().list_(db.session, who, producto_lote=text)}

        self.assertEqual({tornillo.id, brida.id}, ids("torn"))
        self.assertEqual({tornillo.id}, ids("m8"))
        self.assertEqual({brida.id}, ids("TORN-7"))
        self.assertEqual(3, len(service().list_(db.session, who, producto_lote="")))
        page, total = service().list_page(db.session, who, producto_lote="torn")
        self.assertEqual((2, {tornillo.id, brida.id}), (total, {nc.id for nc in page}))

    def test_the_filter_takes_wildcards_literally(self) -> None:
        plain = self.seed(lote="L-1")
        self.assertEqual([], service().list_(db.session, actor(), producto_lote="%"))
        self.assertEqual([plain], service().list_(db.session, actor(), producto_lote="L-1"))


class AuditLegacyTextServiceTestCase(AuditWriteBase):
    def test_create_refuses_a_non_empty_legacy_text(self) -> None:
        with self.assertRaises(errors.ValidationError) as caught:
            audits.create(db.session, audit_actor(RoleEnum.AUDITOR),
                         AUDIT_VALID | {"accion_correctiva": "Ninguna"})
        self.assertEqual(LEGACY_AUDIT, caught.exception.message)
        self.assertEqual(0, db.session.query(Auditoria).count())

    def test_create_accepts_an_empty_or_missing_legacy_text(self) -> None:
        for extra in ({"accion_correctiva": ""}, {"accion_correctiva": None}):
            with self.subTest(extra=extra):
                self.assertIsNone(self.create(**extra).accion_correctiva)
        created = audits.create(db.session, audit_actor(RoleEnum.AUDITOR), AUDIT_VALID)
        self.assertIsNone(created.accion_correctiva)

    def test_update_refuses_a_changed_legacy_text_and_accepts_the_unchanged_one(self) -> None:
        found = self.seed(accion_correctiva="Texto heredado")
        for changed in ("Otro", "", None):
            with self.subTest(changed=changed), self.assertRaises(errors.ValidationError):
                audits.update(db.session, audit_actor(RoleEnum.AUDITOR), found.id, {"accion_correctiva": changed})
        audits.update(db.session, audit_actor(RoleEnum.AUDITOR), found.id,
                      {"accion_correctiva": "Texto heredado", "resultado": "Revisado"})
        self.assertEqual(("Texto heredado", "Revisado"),
                         (found.accion_correctiva, found.resultado))


class NonconformityScreensTestCase(LinksScreensBase):
    def legacy(self, text: str = "Texto heredado", **extra) -> int:
        with self.app.app_context():
            result = db.session.execute(NoConformidad.__table__.insert().values(
                **BASE_DATA | {"accion_correctiva": text} | extra))
            db.session.commit()
            return result.inserted_primary_key[0]

    def test_the_form_no_longer_offers_the_legacy_text_and_offers_the_product_fields(self) -> None:
        nc_id = self.legacy()
        self.login(ADMIN)
        for url in (f"{BASE}/nueva", f"{BASE}/editar/{nc_id}"):
            with self.subTest(url=url):
                page = self.html(url)
                self.assertNotIn('name="accion_correctiva"', page)
                for name, label in (("producto_servicio", "Producto o servicio afectado"),
                                    ("lote", "Lote o partida"),
                                    ("cantidad", "Cantidad afectada")):
                    self.assertIn(f'name="{name}"', page)
                    self.assertIn(label, page)

    def test_saving_the_form_with_product_data_keeps_the_stored_legacy_text(self) -> None:
        nc_id = self.legacy()
        self.login(ADMIN)
        self.post(f"{BASE}/editar/{nc_id}", FORM | {
            "producto_servicio": "Tornillo M8", "lote": "L-9", "cantidad": "12,5",
            "accion_correctiva": "Texto que ya no se envía"},
            expect=f"{BASE}/{nc_id}")
        with self.app.app_context():
            found = db.session.get(NoConformidad, nc_id)
            self.assertEqual(("Texto heredado", "Tornillo M8", "L-9", Decimal("12.500")),
                             (found.accion_correctiva, found.producto_servicio, found.lote,
                              found.cantidad))

    def test_a_new_nonconformity_saves_without_the_legacy_text(self) -> None:
        self.login(ADMIN)
        response = self.post(f"{BASE}/nueva", FORM | {"lote": "L-1"})
        nc_id = int(response.headers["Location"].rsplit("/", 1)[1])
        with self.app.app_context():
            found = db.session.get(NoConformidad, nc_id)
            self.assertEqual((None, "L-1", None), (found.accion_correctiva, found.lote,
                                                   found.cantidad))

    def test_a_quantity_that_is_not_positive_shows_the_form_again(self) -> None:
        self.login(ADMIN)
        for bad in ("0", "-3", "abc"):
            with self.subTest(bad=bad):
                page = self.rerendered(f"{BASE}/nueva", FORM | {"cantidad": bad})
                self.assertIn('name="cantidad"', page)
                self.assertIn(f'value="{bad}"', page)
        with self.app.app_context():
            self.assertEqual(0, db.session.query(NoConformidad).count())

    def test_the_page_and_the_pdf_show_the_product_and_the_legacy_text_only_when_present(self) -> None:
        full = self.legacy(producto_servicio="Tornillo M8", lote="L-9", cantidad=Decimal("12.5"))
        empty = self.nc()
        self.login(ADMIN)
        for label in ("Producto o servicio afectado", "Lote o partida", "Cantidad afectada"):
            for show in (self.html(f"{BASE}/{full}"), self.pdf(full)):
                self.assertIn(label, show)
        page, pdf = self.html(f"{BASE}/{full}"), self.pdf(full)
        for text in ("Tornillo M8", "L-9", "12,5", NC_LEGACY_LABEL, "Texto heredado"):
            self.assertIn(text, page)
            self.assertIn(text, pdf)
        for show in (self.html(f"{BASE}/{empty}"), self.pdf(empty)):
            self.assertNotIn(NC_LEGACY_LABEL, show)

    def test_the_list_filters_by_product_or_lot_and_shows_no_legacy_column(self) -> None:
        tornillo = self.legacy(producto_servicio="Tornillo M8", lote="L-1",
                               descripcion="Rosca dañada")
        self.legacy(producto_servicio="Brida", lote="L-2", descripcion="Junta rota")
        self.login(ADMIN)
        page = self.html(f"{BASE}/?producto_lote=tornillo")
        self.assertIn("Rosca dañada", page)
        self.assertNotIn("Junta rota", page)
        self.assertIn('name="producto_lote"', page)
        self.assertIn("Producto o lote", page)
        self.assertNotIn("Texto heredado", page)  # the list no longer carries the legacy text
        self.assertIn("Junta rota", self.html(f"{BASE}/?producto_lote=l-2"))
        self.assertIn(f'href="{BASE}/{tornillo}"', page)

    def test_a_closed_nonconformity_shows_the_product_and_the_legacy_text_read_only(self) -> None:
        nc_id = self.legacy(producto_servicio="Tornillo M8", lote="L-9", cantidad=Decimal("2"))
        with self.app.app_context():
            nonconformities.cancel(db.session, SYSTEM, nc_id,
                                   "Duplicada", today=date(2026, 10, 2))
            db.session.commit()
        self.login(ADMIN)
        page = self.html(f"{BASE}/editar/{nc_id}")
        for text in ("Tornillo M8", "L-9", NC_LEGACY_LABEL, "Texto heredado"):
            self.assertIn(text, page)


class AuditScreensTestCase(ScreensBase):
    def audit(self, text: str | None = "Texto heredado") -> int:
        with self.app.app_context():
            result = db.session.execute(Auditoria.__table__.insert().values(
                area_auditada="Compras", fecha=date(2026, 10, 5), auditor="Luis",
                resultado="Dos hallazgos", estado="PENDIENTE", accion_correctiva=text))
            db.session.commit()
            return result.inserted_primary_key[0]

    def test_the_form_no_longer_offers_the_legacy_text(self) -> None:
        found = self.audit()
        self.login()
        for url in (f"{AUD}/nueva", f"{AUD}/editar/{found}"):
            self.assertNotIn('name="accion_correctiva"', self.html(url))

    def test_saving_the_form_keeps_the_stored_legacy_text(self) -> None:
        from test_audit_screens import AUDIT_FORM

        found = self.audit()
        self.login()
        self.post(f"{AUD}/editar/{found}", AUDIT_FORM | {
            "resultado": "Revisado", "accion_correctiva": "Texto que ya no se envía"},
            expect=f"{AUD}/")
        with self.app.app_context():
            row = db.session.get(Auditoria, found)
            self.assertEqual(("Texto heredado", "Revisado"),
                             (row.accion_correctiva, row.resultado))

    def test_a_new_audit_saves_without_the_legacy_text(self) -> None:
        from test_audit_screens import AUDIT_FORM

        self.login()
        self.post(f"{AUD}/nueva", AUDIT_FORM, expect=f"{AUD}/")
        with self.app.app_context():
            (created,) = db.session.query(Auditoria).all()
            self.assertEqual(("Compras", None), (created.area_auditada, created.accion_correctiva))

    def test_the_page_and_the_pdf_show_the_legacy_text_only_when_present(self) -> None:
        full, empty = self.audit(), self.audit(None)
        self.login()
        label = "Acción correctiva (texto heredado)"
        for show in (self.html(f"{AUD}/{full}"),
                     self.pdf_html(f"{AUD}/exportar_pdf/{full}", "app.routes.auditoria_routes")):
            self.assertIn(label, show)
            self.assertIn("Texto heredado", show)
        for show in (self.html(f"{AUD}/{empty}"),
                     self.pdf_html(f"{AUD}/exportar_pdf/{empty}", "app.routes.auditoria_routes")):
            self.assertNotIn("Acción correctiva", show)


class McpTestCase(McpDbCase):
    async def test_the_modules_stop_offering_the_legacy_text_as_writable(self) -> None:
        from app.mcp_server.registry import MODULES

        for slug in ("no_conformidades", "auditorias"):
            self.assertNotIn("accion_correctiva", {f.name for f in MODULES[slug].fields}, slug)
        names = {f.name: f for f in MODULES["no_conformidades"].fields}
        self.assertEqual(("string", "string", "number"), tuple(
            names[key].type for key in ("producto_servicio", "lote", "cantidad")))
        self.assertEqual(("producto_lote",), tuple(
            f.name for f in MODULES["no_conformidades"].filters if f.name == "producto_lote"))

    async def test_the_legacy_text_is_refused_but_read_back(self) -> None:
        actor_ = mcp_actor(RoleEnum.ADMINISTRADOR)
        data = BASE_MCP | {"accion_correctiva": "Reajustar"}
        for slug, payload in (("no_conformidades", data), ("auditorias", AUDIT_MCP | {
                "accion_correctiva": "Reajustar"})):
            with self.subTest(slug=slug):
                result = await self.call(actor_, "qms_create", {"module": slug, "data": payload})
                self.assertTrue(result.is_error)
                self.assertIn("campo heredado", result.content[0].text)
        record_id = self.seed("no_conformidades")
        db.session.execute(NoConformidad.__table__.update().where(
            NoConformidad.id == record_id).values(accion_correctiva="Texto heredado"))
        db.session.commit()
        read = await self.call(actor_, "qms_get", {"module": "no_conformidades", "id": record_id})
        self.assertEqual("Texto heredado", read.structured_content["accion_correctiva"])
        changed = await self.call(actor_, "qms_update", {
            "module": "no_conformidades", "id": record_id, "data": {"accion_correctiva": "Otro"}})
        self.assertTrue(changed.is_error)
        same = await self.call(actor_, "qms_update", {
            "module": "no_conformidades", "id": record_id,
            "data": {"accion_correctiva": "Texto heredado", "lote": "L-1"}})
        self.assertFalse(same.is_error, same.content)
        self.assertEqual("L-1", same.structured_content["lote"])

    async def test_the_legacy_text_echoed_with_other_line_breaks_counts_as_unchanged(self) -> None:
        actor_ = mcp_actor(RoleEnum.ADMINISTRADOR)
        record_id = self.seed("no_conformidades")
        db.session.execute(NoConformidad.__table__.update().where(
            NoConformidad.id == record_id).values(accion_correctiva="a\r\nb"))
        db.session.commit()
        same = await self.call(actor_, "qms_update", {
            "module": "no_conformidades", "id": record_id, "data": {"accion_correctiva": "a\nb"}})
        self.assertFalse(same.is_error, same.content)
        cleared = await self.call(actor_, "qms_update", {
            "module": "no_conformidades", "id": record_id, "data": {"accion_correctiva": ""}})
        self.assertTrue(cleared.is_error)
        db.session.expire_all()
        self.assertEqual("a\r\nb", db.session.get(NoConformidad, record_id).accion_correctiva)

    async def test_product_lot_and_quantity_round_trip_and_filter(self) -> None:
        actor_ = mcp_actor(RoleEnum.ADMINISTRADOR)
        created = await self.call(actor_, "qms_create", {"module": "no_conformidades", "data":
            BASE_MCP | {"producto_servicio": "Tornillo M8", "lote": "L-1", "cantidad": "12.5"}})
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        self.assertEqual(("Tornillo M8", "L-1", "12.500"), (
            record["producto_servicio"], record["lote"], record["cantidad"]))
        other = await self.call(actor_, "qms_create", {"module": "no_conformidades",
                                                       "data": BASE_MCP})  # existing clients
        self.assertFalse(other.is_error, other.content)
        listed = await self.call(actor_, "qms_list", {
            "module": "no_conformidades", "filters": {"producto_lote": "tornillo"}})
        self.assertEqual([record["id"]], [i["id"] for i in listed.structured_content["items"]])
        bad = await self.call(actor_, "qms_update", {
            "module": "no_conformidades", "id": record["id"], "data": {"cantidad": 0}})
        self.assertTrue(bad.is_error)
        self.assertIn("cantidad", bad.content[0].text)


BASE_MCP = {"descripcion": "Pieza fuera de tolerancia", "fecha_detectada": "2026-10-01"}
AUDIT_MCP = {"area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana",
             "resultado": "Sin hallazgos"}


def service():
    return nonconformities
