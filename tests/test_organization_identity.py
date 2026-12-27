"""The company's logo and where its name and logo show (company-settings S2 and S4).

S2: the logo is a PNG or JPEG of at most 2 MB, uploaded with the company data and stored under
the document storage directory; replacing or removing it deletes the old file. S4: the company
name and logo replace the generic «ISO 9001» mark on the sign-in page and in the PDF header and
footer; the sidebar keeps the generic mark and shows the company at its foot, the logo in a
circle, else the initials (Log L13). The logo is public (the sign-in page shows it); nothing
else is.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import tempfile
import unittest
from datetime import datetime
from unittest import mock

from flask import render_template_string
from register_routes import RegisterRoutesBase

from app.extensions import db
from app.models import AuditLog, OrganizationSettings, RoleEnum
from app.services import document_files
from app.services import organization_settings as settings

URL = "/configuracion/"
LOGO_URL = "/configuracion/logo"
# A 1x1 transparent PNG and the start of a JPEG: the upload checks the magic bytes.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63f8ffff3f0005fe02fea7d6a4c10000000049454e44ae426082"
)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
GIF = b"GIF89a" + b"\x00" * 32
COMPANY = {"razon_social": "Talleres Norte S.L.", "nombre_comercial": "Talleres Norte"}


class StorageBase(RegisterRoutesBase):
    """Each test stores files in its own document directory."""

    def setUp(self) -> None:
        super().setUp()
        storage = tempfile.mkdtemp(prefix="iso9001-logo-test-")
        self.addCleanup(shutil.rmtree, storage, ignore_errors=True)
        self.app.config["DOCUMENT_STORAGE_DIR"] = storage


class LogoTestCase(StorageBase):
    def setUp(self) -> None:
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)

    def post(self, content: bytes | None = None, name: str = "logo.png", **extra):
        data = {**COMPANY, **extra}
        if content is not None:
            data["logo"] = (io.BytesIO(content), name)
        return self.client.post(f"{URL}empresa", data=data, content_type="multipart/form-data")

    def directory(self) -> str:
        return os.path.join(self.app.config["DOCUMENT_STORAGE_DIR"], settings.LOGO_SUBDIRECTORY)

    def stored(self) -> list[str]:
        if not os.path.isdir(self.directory()):
            return []
        return sorted(entry.name for entry in document_files.stored_names(self.directory()).stored)

    def test_an_uploaded_logo_is_stored_audited_and_served_to_anyone(self) -> None:
        self.assertEqual(404, self.app.test_client().get(LOGO_URL).status_code)
        response = self.post(PNG)
        self.assertEqual(302, response.status_code)
        row = self.fetch(OrganizationSettings, 1)
        self.assertRegex(row.logo_archivo, r"^[0-9a-f]{32}$")
        self.assertEqual("image/png", row.logo_tipo)
        self.assertEqual([row.logo_archivo], self.stored())
        with self.app.app_context():
            entry = AuditLog.query.one()
            self.assertEqual(row.logo_archivo, entry.after["logo_archivo"])
        served = self.app.test_client().get(LOGO_URL)
        self.assertEqual(200, served.status_code)
        self.assertEqual("image/png", served.mimetype)
        self.assertEqual(PNG, served.data)
        self.assertEqual("nosniff", served.headers["X-Content-Type-Options"])

    def test_a_new_logo_replaces_the_old_file_and_removing_it_deletes_the_file(self) -> None:
        self.post(PNG)
        first = self.fetch(OrganizationSettings, 1).logo_archivo
        self.post(JPEG, "logo.jpg")
        row = self.fetch(OrganizationSettings, 1)
        self.assertNotEqual(first, row.logo_archivo)
        self.assertEqual("image/jpeg", row.logo_tipo)
        self.assertEqual([row.logo_archivo], self.stored())
        self.post(quitar_logo="y")
        row = self.fetch(OrganizationSettings, 1)
        self.assertIsNone(row.logo_archivo)
        self.assertIsNone(row.logo_tipo)
        self.assertEqual([], self.stored())
        self.assertEqual(404, self.app.test_client().get(LOGO_URL).status_code)
        self.assertEqual(["create", "update", "update"], self.actions())

    def test_a_refused_logo_leaves_nothing_behind(self) -> None:
        cases = [
            (GIF, "logo.png", settings.LOGO_UNRECOGNIZED),
            (PDF, "logo.png", document_files.EXTENSION_MISMATCH),
            (PNG, "logo.gif", settings.LOGO_UNSUPPORTED),
            (PNG + b"\x00" * settings.LOGO_MAX_BYTES, "logo.png",
             document_files.too_large(settings.LOGO_MAX_BYTES)),
        ]
        for content, name, message in cases:
            with self.subTest(name=name, size=len(content)):
                response = self.post(content, name)
                self.assertEqual(200, response.status_code)
                self.assertIn(message, response.get_data(as_text=True))
                self.assertEqual([], self.stored())
        self.assertEqual(0, self.count(OrganizationSettings))
        # Company data refused by the service also deletes the logo just stored.
        response = self.post(PNG, web="ftp://x.es")
        self.assertIn(settings.WEB_INVALID, response.get_data(as_text=True))
        self.assertEqual([], self.stored())

    def test_a_missing_logo_file_is_a_logged_404(self) -> None:
        self.post(PNG)
        os.remove(os.path.join(self.directory(), self.stored()[0]))
        with self.assertLogs("app.routes.settings_routes", "WARNING") as logs:
            self.assertEqual(404, self.app.test_client().get(LOGO_URL).status_code)
        self.assertIn("could not be read", "\n".join(logs.output))

    def test_a_failed_cleanup_after_saving_still_reports_the_save(self) -> None:
        self.post(PNG)
        first = self.stored()[0]
        with mock.patch.object(document_files, "remove", side_effect=OSError("read-only")), \
                self.assertLogs("app.routes.settings_routes", "WARNING") as logs:
            response = self.post(JPEG, "logo.jpg")
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "Datos de la empresa guardados."), self.flashes())
        self.assertIn(first, "\n".join(logs.output))
        self.assertEqual("image/jpeg", self.fetch(OrganizationSettings, 1).logo_tipo)

    def test_other_roles_cannot_upload_a_logo(self) -> None:
        for role in RoleEnum:
            if role is RoleEnum.ADMINISTRADOR:
                continue
            with self.subTest(role=role.name):
                self.login(role)
                self.assertTrue(self.post(PNG).headers["Location"].endswith("/dashboard/"))
        self.assertEqual([], self.stored())
        self.assertEqual(0, self.count(OrganizationSettings))


class LogoCleanupTestCase(LogoTestCase):
    def orphan(self, name: str, age_seconds: int) -> str:
        import time
        directory = settings.logo_storage(self.app.config["DOCUMENT_STORAGE_DIR"])
        path = os.path.join(directory, name)
        with open(path, "wb") as handle:
            handle.write(b"x")
        moment = time.time() - age_seconds
        os.utime(path, (moment, moment))
        return name

    def test_cleanup_deletes_only_old_logo_files_no_setting_references(self) -> None:
        self.post(PNG)
        referenced = self.stored()[0]
        old, recent = self.orphan("a" * 32, 2 * 3600), self.orphan("b" * 32, 60)
        result = self.app.test_cli_runner().invoke(args=["cleanup-document-files"])
        self.assertEqual(0, result.exit_code, result.output)
        self.assertIn("Organization logo: 1 referenced, 1 orphaned, 1 too recent, 0 ignored.",
                      result.output)
        self.assertIn("Deleted 1 orphaned logo file(s).", result.output)
        self.assertEqual(sorted([referenced, recent]), self.stored())
        self.assertNotIn(old, self.stored())


class IdentityTestCase(StorageBase):
    BRAND_NAME = re.compile(r'class="brand__name">([^<]+)<')

    def save(self, logo: bytes | None = None, **data) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        payload = dict(data)
        if logo is not None:
            payload["logo"] = (io.BytesIO(logo), "logo.png")
        self.client.post(f"{URL}empresa", data=payload, content_type="multipart/form-data")

    def brand(self, client, url: str) -> tuple[str, str]:
        html = client.get(url).get_data(as_text=True)
        start = html.index('class="brand"')
        return self.BRAND_NAME.search(html, start).group(1), html[start:html.index("</a>", start)]

    def company_card(self, url: str = "/dashboard/") -> str | None:
        """The company card at the foot of the sidebar, or ``None`` when the page has none."""
        html = self.client.get(url).get_data(as_text=True)
        start = html.find('class="org-card"')
        return None if start < 0 else html[start:html.index('class="sidebar__guide"', start)]

    def test_without_settings_the_generic_mark_stays(self) -> None:
        self.login(RoleEnum.OPERATIVO)
        name, brand = self.brand(self.client, "/dashboard/")
        self.assertEqual("ISO 9001", name)
        self.assertIn('class="brand__mark"', brand)
        self.assertIsNone(self.company_card())
        self.assertEqual("ISO 9001", self.brand(self.app.test_client(), "/login")[0])

    def test_the_sign_in_page_carries_the_trade_name_or_else_the_legal_name_and_the_logo(self) -> None:
        self.save(razon_social="Talleres Norte S.L.")
        self.assertEqual("Talleres Norte S.L.", self.brand(self.app.test_client(), "/login")[0])
        self.save(PNG, razon_social="Talleres Norte S.L.", nombre_comercial="Talleres Norte")
        stored = self.fetch(OrganizationSettings, 1).logo_archivo
        name, brand = self.brand(self.app.test_client(), "/login")
        self.assertEqual("Talleres Norte", name)
        self.assertIn(f'src="{LOGO_URL}?v={stored}"', brand)
        self.assertNotIn('class="brand__mark"', brand)

    def test_the_sidebar_keeps_the_generic_mark_and_shows_the_company_at_its_foot(self) -> None:
        self.save(PNG, razon_social="Talleres Norte S.L.", nombre_comercial="Talleres Norte")
        stored = self.fetch(OrganizationSettings, 1).logo_archivo
        self.login(RoleEnum.OPERATIVO)
        name, brand = self.brand(self.client, "/dashboard/")
        self.assertEqual("ISO 9001", name)
        self.assertIn('class="brand__mark"', brand)
        self.assertNotIn("brand__logo", brand)
        card = self.company_card()
        self.assertIn(f'<img class="org-card__avatar" src="{LOGO_URL}?v={stored}" alt="">', card)
        self.assertIn('<span class="org-card__name">Talleres Norte</span>', card)
        self.assertNotIn("org-card__avatar--initials", card)

    def test_without_a_logo_the_circle_shows_the_initials_of_the_name(self) -> None:
        self.save(razon_social="Talleres Norte, S.L.")
        self.login(RoleEnum.OPERATIVO)
        card = self.company_card()
        self.assertIn('<span class="org-card__avatar org-card__avatar--initials" aria-hidden="true">TN</span>',
                      card)
        self.assertIn('<span class="org-card__name">Talleres Norte, S.L.</span>', card)
        self.assertNotIn("<img", card)

    def test_the_settings_screen_says_where_the_company_shows(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        text = " ".join(self.client.get(URL).get_data(as_text=True).split())
        self.assertIn("aparecen al pie de la barra lateral, con el logotipo en un círculo", text)
        self.assertIn("sustituyen a «ISO 9001» en la pantalla de acceso y en los informes en PDF", text)
        self.assertNotIn("«ISO 9001» en la barra lateral", text)

    def test_a_logo_without_a_name_shows_alone_with_a_text_alternative(self) -> None:
        self.save(PNG)
        stored = self.fetch(OrganizationSettings, 1).logo_archivo
        self.login(RoleEnum.OPERATIVO)
        card = self.company_card()
        self.assertIn(f'<img class="org-card__avatar" src="{LOGO_URL}?v={stored}" '
                      'alt="Logotipo de la organización">', card)
        self.assertNotIn("org-card__name", card)

    def test_a_name_without_letters_or_digits_shows_no_empty_circle(self) -> None:
        self.save(razon_social="---")
        self.login(RoleEnum.OPERATIVO)
        card = self.company_card()
        self.assertNotIn("org-card__avatar", card)
        self.assertIn('<span class="org-card__name">---</span>', card)

    def test_initials_take_the_first_letter_of_up_to_two_words(self) -> None:
        for name, initials in (("Talleres Norte S.L.", "TN"), ("acme", "A"), ("  la  huerta ", "LH"),
                               ("3M España", "3E"), ("«Ñandú» Textil", "ÑT"), ("", ""), (None, "")):
            with self.subTest(name=name):
                self.assertEqual(initials, settings.Identity(name, name, None, None).initials)

    def test_the_pdf_header_and_footer_carry_the_company_name_and_logo(self) -> None:
        template = ('{% extends "_partials/pdf_base.html" %}{% block title %}Prueba{% endblock %}'
                    '{% block clause %}9.3{% endblock %}')
        with self.app.test_request_context():
            html = render_template_string(template, generado=datetime(2026, 12, 26))
        self.assertIn('class="doc-mark"', html)
        self.assertIn("ISO 9001 · Sistema de gestión de calidad", html)
        self.save(PNG, razon_social="Talleres Norte S.L.", nombre_comercial="Talleres Norte")
        with self.app.test_request_context():
            html = render_template_string(template, generado=datetime(2026, 12, 26))
        self.assertIn('<div class="doc-brand">Talleres Norte<small>', html)
        self.assertIn("Talleres Norte S.L. · Sistema de gestión de calidad", html)
        self.assertIn('src="data:image/png;base64,', html)
        self.assertNotIn('class="doc-mark"', html)

    def test_a_pdf_rendered_outside_a_request_keeps_the_company_identity(self) -> None:
        # Background jobs (the monthly report) render with only an application context.
        self.save(PNG, razon_social="Talleres Norte S.L.")
        template = ('{% extends "_partials/pdf_base.html" %}{% block title %}Prueba{% endblock %}'
                    '{% block clause %}9.3{% endblock %}')
        with self.app.app_context():
            html = render_template_string(template, generado=datetime(2026, 12, 26))
        self.assertIn("Talleres Norte S.L. · Sistema de gestión de calidad", html)
        self.assertIn('src="data:image/png;base64,', html)


if __name__ == "__main__":
    unittest.main()
