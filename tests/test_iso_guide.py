"""The «Guía ISO 9001» page (S6 of ui-refresh).

Chapters 0 to 3 of ISO 9001:2026 hold no requirements, so they have no register; the guide
explains them in the application's own words, gives a glossary of the terms the screens use,
and maps chapters 4 to 10 to the screens that support each clause. Every signed-in role reads
it; the map links only the screens the role may open, as the sidebar does.
"""

from __future__ import annotations

import re
import unittest

from register_routes import RegisterRoutesBase

from app.models import RoleEnum

GUIDE = "/guia-iso-9001/"
PRINCIPLES = ("Enfoque al cliente", "Liderazgo", "Compromiso de las personas",
              "Enfoque a procesos", "Mejora", "Toma de decisiones basada en la evidencia",
              "Gestión de las relaciones")
CHAPTERS = ("4 Contexto de la organización", "5 Liderazgo", "6 Planificación", "7 Apoyo",
            "8 Operación", "9 Evaluación del desempeño", "10 Mejora")
# Sidebar links outside chapters 4 to 10: the Panel, the guide itself and administration.
NOT_IN_MAP = {"/dashboard/", GUIDE, "/usuarios/", "/registro-auditoria/", "/configuracion/"}
NAV_LINK = re.compile(r'class="nav__link" href="([^"]+)"')


class IsoGuideTestCase(RegisterRoutesBase):
    def html(self, url: str) -> str:
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return response.get_data(as_text=True)

    def section(self, html: str, section_id: str) -> str:
        match = re.search(rf'<section[^>]* id="{section_id}"[^>]*>(.*?)</section>', html, re.S)
        self.assertIsNotNone(match, f"section {section_id} is missing")
        return match.group(1)

    def test_every_role_reads_chapters_0_to_3_and_the_glossary(self) -> None:
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                html = self.html(GUIDE)
                self.assertIn("<h1>Guía ISO 9001</h1>", html)
                for section_id, heading in (("introduccion", "0 Introducción"),
                                            ("objeto", "1 Objeto y campo de aplicación"),
                                            ("normas", "2 Normas para consulta"),
                                            ("terminos", "3 Términos y definiciones"),
                                            ("mapa", "Mapa de la norma")):
                    self.assertIn(f"<h2>{heading}</h2>", self.section(html, section_id))
                introduction = self.section(html, "introduccion")
                for principle in PRINCIPLES:
                    self.assertIn(principle, introduction)
                self.assertIn("Planificar, hacer, verificar y actuar", introduction)
                # Chapter 1 sends the reader to the organization's own scope (4.3).
                self.assertIn('href="/alcance/"', self.section(html, "objeto"))
                glossary = self.section(html, "terminos")
                for term in ("No conformidad", "Acción correctiva", "Información documentada",
                             "Parte interesada", "Riesgo"):
                    self.assertRegex(glossary, rf"<dt[^>]*>{term}</dt>\s*<dd>[^<]{{20,}}")

    def test_the_map_links_each_clause_to_the_screens_the_role_can_open(self) -> None:
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                sidebar = set(NAV_LINK.findall(self.html("/dashboard/"))) - NOT_IN_MAP
                clause_map = self.section(self.html(GUIDE), "mapa")
                for chapter in CHAPTERS:
                    self.assertIn(f"<h3>{chapter}</h3>", clause_map)
                linked = set(re.findall(r'<a href="([^"]+)"', clause_map))
                self.assertEqual(sidebar, linked)
                # A screen the role cannot open is still named, without a link.
                if "/auditorias/" not in sidebar:
                    self.assertIn("Auditorías", clause_map)
                    self.assertNotIn('href="/auditorias/"', clause_map)

    def test_the_sidebar_and_its_footer_lead_to_the_guide(self) -> None:
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                html = self.html("/dashboard/")
                self.assertIn(f'class="nav__link" href="{GUIDE}"', html)
                self.assertRegex(html, rf'<div class="sidebar__footer">\s*<a class="sidebar__guide" '
                                       rf'href="{GUIDE}">Cláusulas ISO 9001:2026</a>\s*</div>')
        html = self.html(GUIDE)
        self.assertRegex(html, rf'href="{GUIDE}"\s+aria-current="page"')
        self.assertIn('<span class="topbar__crumb">Guía ISO 9001</span>', html)
        # No chapter section opens on the guide: it is not one of them.
        self.assertEqual([], re.findall(r'<details class="nav__section[^"]*" open>', html))

    def test_signing_in_is_required(self) -> None:
        response = self.client.get(GUIDE)
        self.assertEqual(302, response.status_code)
        self.assertIn("/login", response.headers["Location"])


if __name__ == "__main__":
    unittest.main()
