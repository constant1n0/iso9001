"""Nonconformity web routes as thin adapters over the service.

Every test runs with the audit flush guard installed on the session factory,
so a web write that skips its audit row fails with ``AuditGuardViolation``.

A nonconformity with the ``proveedor`` origin names the external provider from a
picker; another origin is refused, the list filters by provider and both pages
link each other (EP-2 of ``external-providers``).
"""

from __future__ import annotations

import re
import unittest
from datetime import date
from unittest.mock import patch

import test_auth_bootstrap as bootstrap
from test_provider_screens import BASE as PROVIDERS
from test_provider_screens import ProviderScreensBase
from werkzeug.security import generate_password_hash

from app import session_lifetime
from app.extensions import db
from app.models import (
    AuditLog, EstadoNoConformidad, GravedadNoConformidad, NoConformidad, OrigenNoConformidad,
    RoleEnum, User,
)
from app.services import audit, errors, nonconformities

PASSWORD_HASH = generate_password_hash("StrongPassword123!")
BASE = "/no_conformidades"
FORM = {
    "descripcion": "Pieza fuera de tolerancia",
    "fecha_detectada": "2026-10-05",
    "responsable": "Ana",
    "origen": "auditoria",
    "gravedad": "menor",
    "contencion": "Lote retenido",
    "causa_raiz": "",
    "accion_correctiva": "",
}
# A supplier nonconformity posted through the form (EP-2 of external-providers).
SUPPLIER_FORM = {"descripcion": "Lote con rebabas", "fecha_detectada": "2026-10-12",
                 "origen": "proveedor", "gravedad": "", "responsable": "", "responsable_id": "",
                 "contencion": "", "causa_raiz": "", "accion_correctiva": ""}


class NonconformityRoutesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = bootstrap.build_app()
        with self.app.app_context():
            db.create_all()
            for role in RoleEnum:
                db.session.add(
                    User(
                        username=role.name.lower(),
                        email=f"{role.name.lower()}@example.com",
                        password=PASSWORD_HASH,
                        role=role,
                    )
                )
            db.session.commit()
            self.ids = {u.role: u.id for u in User.query.all()}
            self.remove_guard = audit.install_audit_guard(db.session, audit.AUDITED_MODELS)
        self.addCleanup(self._teardown)
        self.client = self.app.test_client()

    def _teardown(self) -> None:
        self.remove_guard()
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def login(self, role: RoleEnum = RoleEnum.OPERATIVO) -> None:
        with self.client.session_transaction() as session:
            session["_user_id"] = str(self.ids[role])
            session_lifetime.start(session)

    def flashes(self):
        with self.client.session_transaction() as session:
            return list(session.get("_flashes", []))

    def seed(self, **values) -> int:
        """Create a record through the service, as production code would."""
        from app.services import nonconformities
        from app.services.actor import Actor

        with self.app.app_context():
            who = Actor(1, "seed", RoleEnum.ADMINISTRADOR, "system", reason="Motivo de prueba")
            nc = nonconformities.create(
                db.session,
                who,
                {"descripcion": "Semilla", "fecha_detectada": date(2026, 10, 1)} | values,
            )
            db.session.commit()
            return nc.id

    def rows(self):
        with self.app.app_context():
            return [
                (r.action, r.entity_id, r.channel, r.actor_label, r.actor_user_id)
                for r in AuditLog.query.order_by(AuditLog.id)
            ]

    def test_output_disposition_fields_render_round_trip_and_clear(self):
        from app.models import ProcesoOperacion
        from app.services import process_operations
        from app.services.actor import Actor
        authority = self.seed_person("Eva Authority")
        with self.app.app_context():
            process = process_operations.create(
                db.session, Actor(1, "seed", RoleEnum.ADMINISTRADOR, "system", reason="Motivo de prueba"),
                {"proceso": "Production"})
            db.session.commit()
            process_id = process.id_proceso
        self.login()
        payload = FORM | {"proceso_id": str(process_id), "tratamiento": "concesion",
                          "concesion_autorizada_por_id": str(authority),
                          "fecha_concesion": "2026-10-06",
                          "justificacion_concesion": "Accepted by customer"}
        for name in ("proceso_id", "tratamiento", "concesion_autorizada_por_id",
                     "fecha_concesion", "justificacion_concesion"):
            self.assertIn(f'name="{name}"', self.client.get(f"{BASE}/nueva").get_data(as_text=True))
        response = self.client.post(f"{BASE}/nueva", data=payload)
        self.assertEqual(302, response.status_code)
        page_url = response.headers["Location"]
        nc_id = int(page_url.rsplit("/", 1)[1])
        html = self.client.get(page_url).get_data(as_text=True)
        for text in ("Concesión", "Eva Authority", "06/10/2026", "Accepted by customer",
                     f'href="/procesos/{process_id}">Production</a>'):
            self.assertIn(text, html)
        pdf = self.pdf_html(nc_id)
        for text in ("Concesión", "Eva Authority", "06/10/2026", "Accepted by customer", "Production"):
            self.assertIn(text, pdf)
        edit_url = f"{BASE}/editar/{nc_id}"
        edit = self.client.get(edit_url).get_data(as_text=True)
        self.assertIn('<option selected value="concesion">', edit)
        self.assertIn(f'<option selected value="{authority}">Eva Authority</option>', edit)
        self.assertEqual(302, self.client.post(edit_url, data=payload).status_code)
        before = self.rows()
        invalid = self.client.post(edit_url, data=payload | {"tratamiento": ""})
        self.assertEqual(200, invalid.status_code)
        self.assertIn("concesión", invalid.get_data(as_text=True))
        self.assertEqual(before, self.rows())
        cleared = payload | {"tratamiento": "correccion", "proceso_id": "",
                             "concesion_autorizada_por_id": "", "fecha_concesion": "",
                             "justificacion_concesion": ""}
        self.assertEqual(302, self.client.post(edit_url, data=cleared).status_code)
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            self.assertEqual(("correccion", None, None, None, None),
                             (nc.tratamiento.name, nc.proceso_id, nc.concesion_autorizada_por_id,
                              nc.fecha_concesion, nc.justificacion_concesion))

    # -- writes are audited and stamped ------------------------------------

    def test_create_is_audited_stamped_and_redirects_with_the_same_flash(self) -> None:
        self.login(RoleEnum.OPERATIVO)
        response = self.client.post(f"{BASE}/nueva", data=FORM)
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "No conformidad registrada exitosamente"), self.flashes())
        with self.app.app_context():
            nc = NoConformidad.query.one()
            # Its page is where the corrective actions are added next.
            self.assertTrue(response.headers["Location"].endswith(f"{BASE}/{nc.id}"))
            self.assertEqual(self.ids[RoleEnum.OPERATIVO], nc.created_by_id)
            self.assertEqual(
                [("create", nc.id, "web", "operativo", self.ids[RoleEnum.OPERATIVO])],
                self.rows(),
            )

    def test_edit_is_audited_and_stamps_the_editor(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.AUDITOR)
        response = self.client.post(
            f"{BASE}/editar/{nc_id}",
            data=FORM | {"gravedad": "mayor", "causa_raiz": "Molde gastado",
                         "estado": "cerrada"},
        )
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith(f"{BASE}/{nc_id}"))
        self.assertIn(("success", "No conformidad actualizada exitosamente"), self.flashes())
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            self.assertEqual(
                (EstadoNoConformidad.abierta, OrigenNoConformidad.auditoria,
                 GravedadNoConformidad.mayor, "Lote retenido", "Molde gastado"),
                (nc.estado, nc.origen, nc.gravedad, nc.contencion, nc.causa_raiz),
            )
            self.assertEqual(self.ids[RoleEnum.AUDITOR], nc.updated_by_id)
            self.assertEqual("update", self.rows()[-1][0])

    def test_admin_delete_is_audited_with_a_snapshot(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.client.post(f"{BASE}/eliminar/{nc_id}")
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "No conformidad eliminada exitosamente"), self.flashes())
        with self.app.app_context():
            self.assertIsNone(db.session.get(NoConformidad, nc_id))
            row = AuditLog.query.filter_by(action="delete").one()
            self.assertEqual("Semilla", row.before["descripcion"])

    def test_operativo_delete_is_still_refused_without_audit_rows(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.OPERATIVO)
        self.assertEqual(302, self.client.post(f"{BASE}/eliminar/{nc_id}").status_code)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(NoConformidad, nc_id))
        self.assertEqual(["create"], [r[0] for r in self.rows()])

    def test_the_guard_covers_request_sessions(self) -> None:
        """Sanity check: an unaudited write inside a request is rejected."""

        @self.app.route("/_test/unaudited", methods=["POST"])
        def _unaudited():
            db.session.add(NoConformidad(descripcion="x", fecha_detectada=date(2026, 1, 1)))
            db.session.commit()
            return "ok"

        self.login()
        self.assertEqual(500, self.client.post("/_test/unaudited").status_code)
        with self.app.app_context():
            self.assertEqual(0, NoConformidad.query.count())

    # -- reads keep their behaviour ----------------------------------------

    def force_state(self, nc_id: int, estado: EstadoNoConformidad, **values) -> None:
        """A state the NC-1 screens cannot reach yet (closing comes in NC-2)."""
        with self.app.app_context():
            db.session.execute(
                NoConformidad.__table__.update().where(NoConformidad.id == nc_id)
                .values(estado=estado, **values)
            )
            db.session.commit()

    def test_list_filters_by_state_name_and_shows_spanish_labels(self) -> None:
        self.seed(descripcion="Ruido en linea", fecha_detectada=date(2026, 9, 1))
        self.force_state(self.seed(descripcion="Fuga de aceite"), EstadoNoConformidad.cerrada)
        self.force_state(self.seed(descripcion="Plan en marcha"),
                         EstadoNoConformidad.accion_planificada)
        self.login()
        html = self.client.get(f"{BASE}/").get_data(as_text=True)
        for text in ("Ruido en linea", "Fuga de aceite", "Acción planificada",
                     '<option value="en_verificacion">En verificación</option>'):
            self.assertIn(text, html)
        self.assertNotIn("EstadoNoConformidad", html)
        only_noise = self.client.get(f"{BASE}/?descripcion=RUIDO").get_data(as_text=True)
        self.assertIn("Ruido en linea", only_noise)
        self.assertNotIn("Fuga de aceite", only_noise)
        closed = self.client.get(f"{BASE}/?estado=cerrada").get_data(as_text=True)
        self.assertIn("Fuga de aceite", closed)
        self.assertNotIn("Ruido en linea", closed)
        self.assertIn('<option value="cerrada" selected>', closed)
        by_date = self.client.get(f"{BASE}/?fecha_detectada=2026-09-01").get_data(as_text=True)
        self.assertIn("Ruido en linea", by_date)
        self.assertNotIn("Fuga de aceite", by_date)

    def test_list_filters_by_origin_and_severity_names(self) -> None:
        self.seed(descripcion="Queja de cliente", origen="cliente", gravedad="mayor")
        self.seed(descripcion="Hallazgo interno", origen="auditoria", gravedad="menor")
        self.login()
        html = self.client.get(f"{BASE}/").get_data(as_text=True)
        for text in ('<select name="origen" id="origen">',
                     '<option value="proveedor">Proveedor</option>',
                     '<select name="gravedad" id="gravedad">',
                     '<option value="observacion">Observación</option>'):
            self.assertIn(text, html)
        by_origin = self.client.get(f"{BASE}/?origen=cliente").get_data(as_text=True)
        self.assertIn("Queja de cliente", by_origin)
        self.assertNotIn("Hallazgo interno", by_origin)
        self.assertIn('<option value="cliente" selected>', by_origin)
        by_severity = self.client.get(f"{BASE}/?gravedad=menor").get_data(as_text=True)
        self.assertIn("Hallazgo interno", by_severity)
        self.assertNotIn("Queja de cliente", by_severity)
        self.assertIn('<option value="menor" selected>', by_severity)
        both = self.client.get(f"{BASE}/?origen=cliente&gravedad=menor").get_data(as_text=True)
        self.assertIn("Ninguna no conformidad coincide con los filtros.", both)

    def test_unknown_origin_and_severity_filters_are_ignored_like_the_state(self) -> None:
        self.seed(origen="cliente", gravedad="mayor")
        self.login()
        response = self.client.get(f"{BASE}/?origen=Cliente&gravedad=grave")
        self.assertEqual(200, response.status_code)
        self.assertIn("Semilla", response.get_data(as_text=True))

    def test_an_unknown_state_filter_is_ignored_instead_of_failing(self) -> None:
        self.seed()
        self.login()
        response = self.client.get(f"{BASE}/?estado=Cerrada")
        self.assertEqual(200, response.status_code)
        self.assertIn("Semilla", response.get_data(as_text=True))

    def test_invalid_date_filter_is_ignored_instead_of_failing(self) -> None:
        self.seed()
        self.login()
        response = self.client.get(f"{BASE}/?fecha_detectada=no-es-fecha")
        self.assertEqual(200, response.status_code)
        self.assertIn("Semilla", response.get_data(as_text=True))

    # -- states: shown, never edited; cancel and reopen are explicit ------

    def test_forms_show_the_state_without_a_state_field(self) -> None:
        nc_id = self.seed()
        self.login()
        for url in (f"{BASE}/nueva", f"{BASE}/editar/{nc_id}"):
            with self.subTest(url=url):
                html = self.client.get(url).get_data(as_text=True)
                self.assertNotIn('name="estado"', html)
                for name in ("origen", "gravedad", "contencion", "causa_raiz"):
                    self.assertIn(f'name="{name}"', html)
        edit = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertIn("Abierta", edit)
        self.assertIn('<option selected value="auditoria">', self.client.get(
            f"{BASE}/editar/{self.seed(origen='auditoria')}").get_data(as_text=True))

    def test_auditor_cancels_with_a_reason_and_admin_reopens(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.AUDITOR)
        edit = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertIn(f'action="{BASE}/cancelar/{nc_id}"', edit)
        self.assertNotIn(f"{BASE}/reabrir/", edit)
        response = self.client.post(f"{BASE}/cancelar/{nc_id}",
                                    data={"motivo_cancelacion": "Registrada dos veces"})
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "No conformidad cancelada."), self.flashes())
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            self.assertEqual((EstadoNoConformidad.cancelada, "Registrada dos veces"),
                             (nc.estado, nc.motivo_cancelacion))
            self.assertIsNotNone(nc.fecha_cierre)
        page = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertIn("Registrada dos veces", page)
        self.assertNotIn('name="descripcion"', page)  # read-only: no edit form
        self.assertNotIn(f"{BASE}/reabrir/", page)  # only administrators reopen

        self.login(RoleEnum.ADMINISTRADOR)
        page = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertIn(f'action="{BASE}/reabrir/{nc_id}"', page)
        self.assertEqual(302, self.client.post(f"{BASE}/reabrir/{nc_id}").status_code)
        self.assertIn(("success", "No conformidad reabierta."), self.flashes())
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            self.assertEqual((EstadoNoConformidad.abierta, None, None),
                             (nc.estado, nc.motivo_cancelacion, nc.fecha_cierre))
        self.assertEqual(["create", "update", "update"], [r[0] for r in self.rows()])

    def test_cancel_without_a_reason_is_refused_with_a_message(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.client.post(
            f"{BASE}/cancelar/{nc_id}", data={"motivo_cancelacion": "  "},
            headers={"Referer": f"http://localhost{BASE}/editar/{nc_id}"},
        )
        self.assertEqual(302, response.status_code)
        self.assertEqual(f"{BASE}/editar/{nc_id}", response.headers["Location"])
        self.assertIn(("danger", "El motivo de la cancelación es obligatorio."), self.flashes())
        with self.app.app_context():
            self.assertEqual(EstadoNoConformidad.abierta,
                             db.session.get(NoConformidad, nc_id).estado)

    def test_operativo_cannot_cancel_and_auditor_cannot_reopen(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.OPERATIVO)
        edit = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertNotIn(f"{BASE}/cancelar/", edit)
        self.client.post(f"{BASE}/cancelar/{nc_id}", data={"motivo_cancelacion": "x"})
        self.force_state(nc_id, EstadoNoConformidad.cerrada)
        self.login(RoleEnum.AUDITOR)
        self.client.post(f"{BASE}/reabrir/{nc_id}")
        with self.app.app_context():
            self.assertEqual(EstadoNoConformidad.cerrada,
                             db.session.get(NoConformidad, nc_id).estado)
        self.assertEqual(["create"], [r[0] for r in self.rows()])

    def test_a_closed_record_refuses_edits_with_a_message(self) -> None:
        nc_id = self.seed()
        self.force_state(nc_id, EstadoNoConformidad.cerrada, fecha_cierre=date(2026, 10, 9))
        self.login(RoleEnum.ADMINISTRADOR)
        page = self.client.get(f"{BASE}/editar/{nc_id}").get_data(as_text=True)
        self.assertIn("09/10/2026", page)
        response = self.client.post(f"{BASE}/editar/{nc_id}", data=FORM)
        self.assertEqual(200, response.status_code)
        # The service's refusal is flashed (the page's own notice words it differently).
        self.assertIn("Esta no conformidad está cerrada o cancelada",
                      response.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual("Semilla", db.session.get(NoConformidad, nc_id).descripcion)

    def pdf_html(self, nc_id: int) -> str:
        """The HTML the export route hands to WeasyPrint for ``nc_id``."""
        from flask import render_template

        def as_html(template: str, **context) -> bytes:
            return render_template(template, generado=date(2026, 10, 31), **context).encode()

        self.login()
        with patch("app.routes.no_conformidad_routes.render_pdf", side_effect=as_html):
            response = self.client.get(f"{BASE}/exportar_pdf/{nc_id}")
        self.assertEqual(200, response.status_code)
        return response.get_data(as_text=True)

    def test_pdf_shows_the_state_label_and_the_new_fields(self) -> None:
        nc_id = self.seed(origen="cliente", gravedad="mayor", contencion="Lote retenido",
                          causa_raiz="Molde gastado")
        html = self.pdf_html(nc_id)
        for text in ("Abierta", "Cliente", "Mayor", "Lote retenido", "Molde gastado",
                     "Sin acciones correctivas"):
            self.assertIn(text, html)
        self.assertNotIn("EstadoNoConformidad", html)

    def test_pdf_lists_the_actions_with_their_status_and_verification(self) -> None:
        from app.services import nonconformities
        from app.services.actor import Actor

        ana, eva, luis = (self.seed_person(name)
                          for name in ("Ana Pérez", "Eva Ruiz", "Luis Gil"))
        nc_id = self.seed(origen="proveedor", gravedad="menor", contencion="Lote retenido",
                          causa_raiz="Molde gastado", responsable="Texto libre",
                          responsable_id=luis)
        self.seed_action(nc_id, ana, done=date(2026, 10, 12), verified=("no_eficaz", eva))
        self.seed_action(nc_id, eva, done=date(2026, 10, 14), verified=("eficaz", ana),
                         descripcion="Cambiar el proveedor de resina")
        with self.app.app_context():
            nonconformities.close(db.session, Actor(1, "seed", RoleEnum.AUDITOR, "system"),
                                  nc_id, today=date(2026, 10, 30))
            db.session.commit()
        html = self.pdf_html(nc_id)
        for text in ("Proveedor", "Menor", "Lote retenido", "Molde gastado", "Texto libre",
                     "Luis Gil", "Cerrada", "Fecha de cierre", "30/10/2026",
                     "Afilar el molde", "Cambiar el proveedor de resina", "20/10/2026",
                     "12/10/2026", "14/10/2026", "Verificada no eficaz", "Verificada eficaz",
                     "No eficaz", "15/10/2026", "Ana Pérez", "Eva Ruiz",
                     "Muestreo de 50 piezas"):
            self.assertIn(text, html)
        self.assertNotIn("Sin acciones correctivas", html)
        self.assertNotIn("EstadoAccionCorrectiva", html)

    def test_pdf_shows_the_cancellation(self) -> None:
        nc_id = self.seed()
        self.force_state(nc_id, EstadoNoConformidad.cancelada, fecha_cierre=date(2026, 10, 9),
                         motivo_cancelacion="Registrada dos veces")
        html = self.pdf_html(nc_id)
        for text in ("Cancelada", "Fecha de cancelación", "09/10/2026",
                     "Motivo de la cancelación", "Registrada dos veces"):
            self.assertIn(text, html)
        self.assertNotIn("Fecha de cierre", html)

    # -- detail page and closing (NC-3) ------------------------------------

    def seed_person(self, nombre: str) -> int:
        from app.services import people
        from app.services.actor import Actor

        with self.app.app_context():
            person = people.create(db.session, Actor(1, "seed", RoleEnum.ADMINISTRADOR, "system", reason="Motivo de prueba"),
                                   {"nombre": nombre})
            db.session.commit()
            return person.id

    def seed_action(self, nc_id: int, owner: int, *, done: date | None = None,
                    verified: tuple[str, int] | None = None,
                    descripcion: str = "Afilar el molde") -> int:
        """An action through the service; ``verified`` is (result name, verifier id)."""
        from app.services import corrective_actions
        from app.services.actor import Actor

        who = Actor(1, "seed", RoleEnum.ADMINISTRADOR, "system", reason="Motivo de prueba")
        with self.app.app_context():
            action = corrective_actions.create(db.session, who, {
                "no_conformidad_id": nc_id, "descripcion": descripcion,
                "responsable_id": owner, "fecha_prevista": date(2026, 10, 20),
                "fecha_realizada": done})
            if verified:
                corrective_actions.verify(
                    db.session, who, action.id, resultado=verified[0],
                    fecha=date(2026, 10, 15), verificador_id=verified[1],
                    evidencia="Muestreo de 50 piezas")
            db.session.commit()
            return action.id

    def test_the_list_links_every_record_to_its_page(self) -> None:
        nc_id = self.seed()
        self.force_state(self.seed(descripcion="Cerrada"), EstadoNoConformidad.cerrada)
        self.login()
        html = self.client.get(f"{BASE}/").get_data(as_text=True)
        self.assertIn(f'href="{BASE}/{nc_id}"', html)
        self.assertIn(f'href="{BASE}/{nc_id + 1}"', html)
        self.assertNotIn(f'href="{BASE}/editar/{nc_id + 1}"', html)  # closed: read-only

    def test_the_detail_page_shows_every_field_and_the_actions(self) -> None:
        ana, eva = self.seed_person("Ana Pérez"), self.seed_person("Eva Ruiz")
        nc_id = self.seed(origen="cliente", gravedad="mayor", contencion="Lote retenido",
                          causa_raiz="Molde gastado", responsable_id=ana)
        with self.app.app_context():  # the legacy text is no longer written: store it directly
            db.session.execute(NoConformidad.__table__.update().values(
                accion_correctiva="Texto heredado"))
            db.session.commit()
        self.seed_action(nc_id, ana, done=date(2026, 10, 12), verified=("eficaz", eva))
        self.login()
        response = self.client.get(f"{BASE}/{nc_id}")
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        for text in ("Semilla", "01/10/2026", "Cliente", "Mayor", "Lote retenido",
                     "Molde gastado", "Ana Pérez", "Texto heredado", "En verificación",
                     "Afilar el molde", "20/10/2026", "12/10/2026", "Verificada eficaz",
                     "15/10/2026", "Eva Ruiz", "Muestreo de 50 piezas"):
            self.assertIn(text, html)
        self.assertNotIn("EstadoNoConformidad", html)

    def test_the_detail_page_checks_the_read_permission_before_loading(self) -> None:
        from app.services import policy

        nc_id = self.seed()
        allowed = policy.can

        def no_nonconformity_reads(actor, action, resource):
            if (action, resource) == (policy.Action.READ, policy.Resource.NONCONFORMITIES):
                return False
            return allowed(actor, action, resource)

        self.login()
        with patch.object(policy, "can", side_effect=no_nonconformity_reads), patch(
            "app.services.nonconformities.get",
            side_effect=AssertionError("loaded before the route guard"),
        ):
            response = self.client.get(f"{BASE}/{nc_id}")
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith("/dashboard/"))
        self.assertIn(("danger", "No tienes permiso para acceder a esta página."),
                      self.flashes())

    def test_the_detail_page_shows_the_cancellation(self) -> None:
        nc_id = self.seed()
        self.force_state(nc_id, EstadoNoConformidad.cancelada, fecha_cierre=date(2026, 10, 9),
                         motivo_cancelacion="Registrada dos veces")
        self.login(RoleEnum.ADMINISTRADOR)
        html = self.client.get(f"{BASE}/{nc_id}").get_data(as_text=True)
        for text in ("Cancelada el 09/10/2026", "Registrada dos veces",
                     f'action="{BASE}/reabrir/{nc_id}"'):
            self.assertIn(text, html)
        for text in (f"{BASE}/cancelar/", f"{BASE}/cerrar/", "/acciones/nueva",
                     f'href="{BASE}/editar/{nc_id}"'):
            self.assertNotIn(text, html)

    def test_close_blockers_are_shown_instead_of_the_button(self) -> None:
        nc_id = self.seed()
        self.seed_action(nc_id, self.seed_person("Ana Pérez"))
        self.login(RoleEnum.AUDITOR)
        html = self.client.get(f"{BASE}/{nc_id}").get_data(as_text=True)
        self.assertIn("1 acción sin realizar", html)
        self.assertNotIn(f'action="{BASE}/cerrar/{nc_id}"', html)
        response = self.client.post(f"{BASE}/cerrar/{nc_id}")
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith(f"{BASE}/{nc_id}"))
        self.assertIn(("danger", "No se puede cerrar la no conformidad: 1 acción sin realizar."),
                      self.flashes())
        with self.app.app_context():
            self.assertEqual(EstadoNoConformidad.accion_planificada,
                             db.session.get(NoConformidad, nc_id).estado)

    def test_without_actions_the_page_says_closing_needs_one(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.ADMINISTRADOR)
        html = self.client.get(f"{BASE}/{nc_id}").get_data(as_text=True)
        self.assertIn("no tiene ninguna acción correctiva", html)

    def test_auditor_closes_once_every_action_proved_effective(self) -> None:
        ana, eva = self.seed_person("Ana Pérez"), self.seed_person("Eva Ruiz")
        nc_id = self.seed()
        self.seed_action(nc_id, ana, done=date(2026, 10, 12), verified=("eficaz", eva))
        self.login(RoleEnum.OPERATIVO)
        self.assertNotIn(f"{BASE}/cerrar/", self.client.get(f"{BASE}/{nc_id}").get_data(
            as_text=True))
        self.client.post(f"{BASE}/cerrar/{nc_id}")  # refused: back to the dashboard
        with self.app.app_context():
            self.assertEqual(EstadoNoConformidad.en_verificacion,
                             db.session.get(NoConformidad, nc_id).estado)
        self.login(RoleEnum.AUDITOR)
        self.assertIn(f'action="{BASE}/cerrar/{nc_id}"',
                      self.client.get(f"{BASE}/{nc_id}").get_data(as_text=True))
        with patch("app.routes.no_conformidad_routes.local_today",
                   return_value=date(2026, 10, 30)):
            response = self.client.post(f"{BASE}/cerrar/{nc_id}")
        self.assertTrue(response.headers["Location"].endswith(f"{BASE}/{nc_id}"))
        self.assertIn(("success", "No conformidad cerrada."), self.flashes())
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            self.assertEqual((EstadoNoConformidad.cerrada, date(2026, 10, 30)),
                             (nc.estado, nc.fecha_cierre))
        self.assertEqual("update", self.rows()[-1][0])

    def test_cancel_and_reopen_return_to_the_detail_page(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.ADMINISTRADOR)
        for url, data in ((f"{BASE}/cancelar/{nc_id}", {"motivo_cancelacion": "Duplicada"}),
                          (f"{BASE}/reabrir/{nc_id}", {})):
            with self.subTest(url=url):
                response = self.client.post(url, data=data)
                self.assertTrue(response.headers["Location"].endswith(f"{BASE}/{nc_id}"))

    # -- domain errors on HTML posts ---------------------------------------

    def test_missing_records_answer_404_as_before(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        for method, url in (
            ("get", f"{BASE}/editar/999"),
            ("post", f"{BASE}/editar/999"),
            ("post", f"{BASE}/eliminar/999"),
            ("get", f"{BASE}/exportar_pdf/999"),
            ("get", f"{BASE}/999"),
            ("post", f"{BASE}/cerrar/999"),
        ):
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url, data=FORM)
                self.assertEqual(404, response.status_code)
                self.assertEqual({"message": "Recurso no encontrado"}, response.get_json())

    def test_service_validation_error_shows_the_form_again_with_the_input(self) -> None:
        nc_id = self.seed()
        self.login()
        for url in (f"{BASE}/nueva", f"{BASE}/editar/{nc_id}"):
            target = "create" if url.endswith("nueva") else "update"
            with self.subTest(url=url):
                with patch(
                    f"app.services.nonconformities.{target}",
                    side_effect=errors.ValidationError("Dato rechazado."),
                ):
                    response = self.client.post(
                        url, data=FORM | {"descripcion": "Texto conservado"}
                    )
                self.assertEqual(200, response.status_code)
                html = response.get_data(as_text=True)
                self.assertIn("Dato rechazado.", html)
                self.assertIn("Texto conservado", html)
        self.assertEqual(["create"], [row[0] for row in self.rows()])

    def test_service_conflict_flashes_and_returns_to_the_list(self) -> None:
        nc_id = self.seed()
        self.login(RoleEnum.ADMINISTRADOR)
        with patch(
            "app.services.nonconformities.delete",
            side_effect=errors.Conflict("En uso."),
        ):
            response = self.client.post(
                f"{BASE}/eliminar/{nc_id}", headers={"Referer": f"http://localhost{BASE}/"}
            )
        self.assertEqual(302, response.status_code)
        self.assertEqual(f"{BASE}/", response.headers["Location"])
        self.assertIn(("danger", "En uso."), self.flashes())

    def test_json_clients_still_get_a_json_domain_error(self) -> None:
        self.login()
        with patch(
            "app.services.nonconformities.create",
            side_effect=errors.Conflict("Duplicado."),
        ):
            response = self.client.post(
                f"{BASE}/nueva", data=FORM, headers={"Accept": "application/json"}
            )
        self.assertEqual(409, response.status_code)
        self.assertEqual({"error": "Duplicado."}, response.get_json())

    def test_an_operativo_user_can_open_the_list_and_the_create_form(self) -> None:
        """The person picker reads PEOPLE, which every role may read."""
        self.login(RoleEnum.OPERATIVO)
        for url in ("/no_conformidades/", "/no_conformidades/nueva"):
            with self.subTest(url=url):
                self.assertEqual(200, self.client.get(url).status_code)


class SupplierNonconformityTestCase(ProviderScreensBase):
    """The provider picker (EP4 of external-providers), through the provider screens' base."""

    def test_a_supplier_nonconformity_names_the_provider_and_the_pages_link(self) -> None:
        pid = self.provider()
        unrelated = self.nonconformity(None, origen="cliente")
        self.login(RoleEnum.OPERATIVO)
        form = self.html(f"{BASE}/nueva")
        self.assertIn(f'value="{pid}">Aceros del Norte</option>', self.select(form, "proveedor_id"))
        self.assertIn("solo con el origen «Proveedor»", form)
        response = self.post(f"{BASE}/nueva", SUPPLIER_FORM | {"proveedor_id": str(pid)})
        nc_id = int(re.fullmatch(rf"{BASE}/(\d+)", response.headers["Location"]).group(1))
        self.assertEqual(pid, self.load(NoConformidad, nc_id).proveedor_id)
        self.assertIn(f'href="{PROVIDERS}/{pid}">Aceros del Norte</a>',
                      self.html(f"{BASE}/{nc_id}"))
        cited = self.block(self.html(f"{PROVIDERS}/{pid}"), "no-conformidades")
        self.assertIn(f'href="{BASE}/{nc_id}"', cited)
        self.assertIn(f'href="{BASE}/?proveedor_id={pid}"', cited)
        self.assertIn("1 / 1", self.row(f"{PROVIDERS}/", pid))
        filtered = self.html(f"{BASE}/?proveedor_id={pid}")
        self.assertIn(f'href="{BASE}/{nc_id}"', filtered)
        self.assertNotIn(f'href="{BASE}/{unrelated}"', filtered)
        self.assertIn(f'<option value="{pid}" selected>Aceros del Norte</option>', filtered)
        self.assertIn(f'href="{BASE}/{unrelated}"', self.html(f"{BASE}/?proveedor_id=99999"))

    def test_another_origin_is_refused_with_the_input_kept(self) -> None:
        pid = self.provider()
        self.login(RoleEnum.OPERATIVO)
        html = self.rerendered(f"{BASE}/nueva", SUPPLIER_FORM | {"origen": "cliente",
                                                                 "proveedor_id": str(pid)})
        self.assertIn(nonconformities.PROVIDER_NEEDS_ORIGIN, html)
        self.assertIn("Lote con rebabas", html)
        self.assertIn(f'<option selected value="{pid}">Aceros del Norte</option>', html)
        self.assertEqual(0, self.count(NoConformidad))
        nc_id = self.nonconformity(pid)
        html = self.rerendered(f"{BASE}/editar/{nc_id}", SUPPLIER_FORM | {
            "origen": "cliente", "proveedor_id": str(pid)})
        self.assertIn(nonconformities.CLEAR_PROVIDER_FIRST, html)
        self.post(f"{BASE}/editar/{nc_id}", SUPPLIER_FORM | {"origen": "cliente",
                                                             "proveedor_id": ""})
        self.assertIsNone(self.load(NoConformidad, nc_id).proveedor_id)


if __name__ == "__main__":
    unittest.main()
