"""Administración › Configuración: the company that runs the installation (company-settings).

S1: one settings row per installation, read and changed only by administrators, in the web
only (never through the ``mcp`` channel), and audited like every register. S2: the company
data; every field is optional and is normalized before it is stored.
"""

from __future__ import annotations

import unittest

from register_routes import RegisterRoutesBase

from app.extensions import db
from app.models import AuditLog, OrganizationSettings, RoleEnum
from app.services import organization_settings as settings
from app.services.actor import Actor
from app.services.errors import PermissionDenied, ValidationError

URL = "/configuracion/"
COMPANY = {
    "razon_social": "Talleres Norte S.L.",
    "nombre_comercial": "Talleres Norte",
    "nif": "b-1234 5678",
    "direccion": "Calle Mayor 1",
    "codigo_postal": "28001",
    "localidad": "Madrid",
    "provincia": "Madrid",
    "pais": "España",
    "telefono": "+34 910 00 00 00",
    "email": "Calidad@TalleresNorte.es",
    "web": "www.talleresnorte.es",
}
ADMIN = Actor(1, "admin", RoleEnum.ADMINISTRADOR, "web")
OTHER_ROLES = [role for role in RoleEnum if role is not RoleEnum.ADMINISTRADOR]


class CompanyDataServiceTestCase(RegisterRoutesBase):
    def save(self, data, actor: Actor = ADMIN) -> None:
        with self.app.app_context():
            settings.update_company(db.session, actor, data)
            db.session.commit()

    def test_the_first_save_creates_the_single_row_with_normalized_values(self) -> None:
        self.save(COMPANY)
        row = self.fetch(OrganizationSettings, 1)
        self.assertEqual("Talleres Norte S.L.", row.razon_social)
        self.assertEqual("Talleres Norte", row.nombre_comercial)
        self.assertEqual("B12345678", row.nif)
        self.assertEqual("calidad@talleresnorte.es", row.email)
        self.assertEqual("https://www.talleresnorte.es", row.web)
        self.assertEqual("+34 910 00 00 00", row.telefono)
        self.assertEqual(1, row.created_by_id)
        self.assertIsNotNone(row.created_at)
        self.assertEqual(1, self.count(OrganizationSettings))
        self.assertEqual(["create"], self.actions())

    def test_a_later_save_audits_what_changed_and_an_unchanged_one_writes_nothing(self) -> None:
        self.save(COMPANY)
        self.save({**COMPANY, "localidad": "Getafe"})
        self.save({**COMPANY, "localidad": "Getafe"})
        self.assertEqual(["create", "update"], self.actions())
        with self.app.app_context():
            entry = AuditLog.query.order_by(AuditLog.id.desc()).first()
            self.assertEqual("configuracion_organizacion", entry.entity_type)
            self.assertEqual("Madrid", entry.before["localidad"])
            self.assertEqual("Getafe", entry.after["localidad"])
            self.assertNotIn("razon_social", entry.after)
        self.assertEqual(1, self.count(OrganizationSettings))

    def test_a_blank_field_clears_the_stored_value(self) -> None:
        self.save(COMPANY)
        self.save({**COMPANY, "nombre_comercial": "  ", "web": ""})
        row = self.fetch(OrganizationSettings, 1)
        self.assertIsNone(row.nombre_comercial)
        self.assertIsNone(row.web)

    def test_invalid_values_are_refused_and_nothing_is_stored(self) -> None:
        cases = {
            "email": ("no-es-un-correo", "Introduce una dirección de correo electrónico válida."),
            "web": ("javascript:alert(1)", settings.WEB_INVALID),
            "nif": ("B-123/456", settings.NIF_INVALID),
            "telefono": ("llámame", settings.PHONE_INVALID),
            "razon_social": ("x" * 201, "El campo «razon_social» admite como máximo 200 caracteres."),
        }
        for key, (value, message) in cases.items():
            with self.subTest(key=key), self.app.app_context():
                with self.assertRaises(ValidationError) as caught:
                    settings.update_company(db.session, ADMIN, {**COMPANY, key: value})
                self.assertEqual(message, caught.exception.message)
                db.session.rollback()
        with self.app.app_context(), self.assertRaises(ValidationError) as caught:
            settings.update_company(db.session, ADMIN, {"logo_archivo": "x"})
        self.assertEqual("Campos no permitidos: logo_archivo.", caught.exception.message)
        self.assertEqual(0, self.count(OrganizationSettings))
        self.assertEqual([], self.actions())

    def test_only_administrators_in_the_web_read_or_change_the_settings(self) -> None:
        refused = [Actor(2, role.name, role, "web") for role in OTHER_ROLES]
        refused.append(Actor(1, "agent", RoleEnum.ADMINISTRADOR, "mcp"))
        for actor in refused:
            with self.subTest(role=actor.role.name, channel=actor.channel), self.app.app_context():
                with self.assertRaises(PermissionDenied):
                    settings.update_company(db.session, actor, COMPANY)
                with self.assertRaises(PermissionDenied):
                    settings.load(db.session, actor)
        self.assertEqual(0, self.count(OrganizationSettings))
        with self.app.app_context():
            self.assertIsNone(settings.load(db.session, ADMIN))


class SettingsScreenTestCase(RegisterRoutesBase):
    def test_the_administrator_saves_and_sees_the_company_data(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        page = self.client.get(URL)
        self.assertEqual(200, page.status_code)
        html = page.get_data(as_text=True)
        self.assertIn("<h1>Configuración</h1>", html)
        self.assertIn('name="razon_social"', html)
        response = self.client.post(f"{URL}empresa", data=COMPANY)
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith(URL))
        self.assertIn(("success", "Datos de la empresa guardados."), self.flashes())
        html = self.client.get(URL).get_data(as_text=True)
        self.assertIn('value="Talleres Norte S.L."', html)
        self.assertIn('value="B12345678"', html)
        self.assertEqual(["create"], self.actions())

    def test_a_refused_value_is_shown_and_what_was_typed_stays(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.client.post(f"{URL}empresa", data={**COMPANY, "web": "ftp://x.es"})
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn(settings.WEB_INVALID, html)
        self.assertIn('value="Calle Mayor 1"', html)
        self.assertEqual(0, self.count(OrganizationSettings))

    def test_other_roles_and_anonymous_visitors_cannot_open_or_change_it(self) -> None:
        for role in OTHER_ROLES:
            with self.subTest(role=role.name):
                self.login(role)
                for response in (self.client.get(URL),
                                 self.client.post(f"{URL}empresa", data=COMPANY)):
                    self.assertEqual(302, response.status_code)
                    self.assertTrue(response.headers["Location"].endswith("/dashboard/"))
        self.assertEqual(0, self.count(OrganizationSettings))
        anonymous = self.app.test_client().get(URL)
        self.assertEqual(302, anonymous.status_code)
        self.assertIn("/login", anonymous.headers["Location"])

    def test_only_administrators_see_the_link_in_the_administration_section(self) -> None:
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                html = self.client.get("/dashboard/").get_data(as_text=True)
                self.assertEqual(role is RoleEnum.ADMINISTRADOR,
                                 f'class="nav__link" href="{URL}"' in html)


if __name__ == "__main__":
    unittest.main()
