"""The 10.2 nonconformity links on the web: form, pages and PDF.

The form offers three multi-selects (risks, opportunities, similar nonconformities);
the nonconformity page and its PDF list what it cites, the nonconformities that cite
it as similar and the QMS changes that originate from it (decision D9); the risk and
opportunity pages list the nonconformities that cite them and offer no delete while
one does. Every test runs with the audit flush guard.
"""

from __future__ import annotations

import re
from datetime import date
from unittest.mock import patch

from test_audit_screens import ADMIN, OPERATIVO, SYSTEM
from test_risk_screens import OPPORTUNITIES, RISKS, RiskScreensBase

from app.extensions import db
from app.models import NoConformidad
from app.services import nonconformities, qms_changes

BASE = "/no_conformidades"
FORM = {"descripcion": "Pieza fuera de tolerancia", "fecha_detectada": "2026-10-05",
        "responsable": "Ana", "origen": "auditoria", "gravedad": "menor", "contencion": "",
        "causa_raiz": "", "accion_correctiva": ""}


class LinksScreensBase(RiskScreensBase):
    def nc(self, **links) -> int:
        with self.app.app_context():
            found = nonconformities.create(db.session, SYSTEM, {
                "descripcion": "Pedido perdido", "fecha_detectada": date(2026, 9, 1)} | links)
            db.session.commit()
            return found.id

    def links_of(self, nc_id: int) -> tuple[list[int], list[int], list[int]]:
        with self.app.app_context():
            found = db.session.get(NoConformidad, nc_id)
            return found.riesgo_ids, found.oportunidad_ids, found.similar_ids

    def section(self, html: str, anchor: str) -> str:
        match = re.search(rf'id="{anchor}">(.*?)</article>', html, re.S)
        self.assertIsNotNone(match, f"no section {anchor}")
        return match.group(1)

    def pdf(self, nc_id: int) -> str:
        return self.pdf_html(f"{BASE}/exportar_pdf/{nc_id}", "app.routes.no_conformidad_routes")


class FormTestCase(LinksScreensBase):
    def test_the_form_offers_the_three_pickers_and_saves_each_link(self) -> None:
        risk, opportunity, similar = self.risk(), self.opportunity(), self.nc()
        self.login(ADMIN)
        page = self.html(f"{BASE}/nueva")
        for name in ("riesgos", "oportunidades", "similares"):
            self.assertRegex(page, rf'<select[^>]*multiple[^>]*name="{name}"')
        response = self.post(f"{BASE}/nueva", FORM | {
            "riesgos": [str(risk)], "oportunidades": [str(opportunity)],
            "similares": [str(similar)]})
        nc_id = int(response.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(([risk], [opportunity], [similar]), self.links_of(nc_id))
        edit = self.html(f"{BASE}/editar/{nc_id}")
        for name, value in (("riesgos", risk), ("oportunidades", opportunity),
                            ("similares", similar)):
            self.assertRegex(edit, rf'<select[^>]*name="{name}".*?<option selected value="{value}"',
                             name)

    def test_a_nonconformity_is_not_offered_as_similar_to_itself(self) -> None:
        nc_id, other = self.nc(), self.nc()
        self.login(ADMIN)
        select = self.select(self.html(f"{BASE}/editar/{nc_id}"), "similares")
        self.assertNotIn(f'value="{nc_id}"', select)
        self.assertIn(f'value="{other}"', select)

    def test_editing_replaces_and_clears_the_links(self) -> None:
        first, second = self.risk(titulo="Uno"), self.risk(titulo="Dos")
        nc_id = self.nc(riesgos=[first])
        self.login(ADMIN)
        self.post(f"{BASE}/editar/{nc_id}", FORM | {"riesgos": [str(second), str(first)]},
                  expect=f"{BASE}/{nc_id}")
        self.assertEqual([first, second], self.links_of(nc_id)[0])
        self.post(f"{BASE}/editar/{nc_id}", FORM, expect=f"{BASE}/{nc_id}")
        self.assertEqual(([], [], []), self.links_of(nc_id))

    def test_a_closed_nonconformity_shows_no_form_and_refuses_a_post(self) -> None:
        risk = self.risk()
        nc_id = self.nc()
        with self.app.app_context():
            nonconformities.cancel(db.session, SYSTEM, nc_id, "Duplicada",
                                   today=date(2026, 10, 2))
            db.session.commit()
        self.login(ADMIN)
        self.assertNotIn('name="riesgos"', self.html(f"{BASE}/editar/{nc_id}"))
        page = self.rerendered(f"{BASE}/editar/{nc_id}", FORM | {"riesgos": [str(risk)]})
        self.assertIn(nonconformities.READ_ONLY_MESSAGE, page)
        self.assertEqual(([], [], []), self.links_of(nc_id))

    def test_a_form_without_the_link_fields_behaves_as_before(self) -> None:
        self.login(ADMIN)
        response = self.post(f"{BASE}/nueva", FORM)
        nc_id = int(response.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(([], [], []), self.links_of(nc_id))
        self.post(f"{BASE}/editar/{nc_id}", FORM | {"gravedad": "mayor"},
                  expect=f"{BASE}/{nc_id}")
        with self.app.app_context():
            self.assertEqual("mayor", db.session.get(NoConformidad, nc_id).gravedad.name)

    def select(self, html: str, name: str) -> str:
        match = re.search(rf'<select[^>]*name="{name}".*?</select>', html, re.S)
        self.assertIsNotNone(match, name)
        return match.group(0)


class PagesTestCase(LinksScreensBase):
    def cited(self) -> dict[str, int]:
        found = {"risk": self.risk(titulo="Fallo de proveedor"),
                 "opportunity": self.opportunity(titulo="Venta en línea"),
                 "similar": self.nc()}
        found["nc"] = self.nc(riesgos=[found["risk"]], oportunidades=[found["opportunity"]],
                              similares=[found["similar"]])
        return found

    def test_the_page_and_the_pdf_list_what_the_nonconformity_cites_with_links(self) -> None:
        found = self.cited()
        self.login(OPERATIVO)
        page = self.html(f"{BASE}/{found['nc']}")
        for text in (f'href="{RISKS}/{found["risk"]}">Fallo de proveedor</a>',
                     f'href="{OPPORTUNITIES}/{found["opportunity"]}">Venta en línea</a>',
                     f'href="{BASE}/{found["similar"]}">'):
            self.assertIn(text, page)
        pdf = self.pdf(found["nc"])
        for text in ("Fallo de proveedor", "Venta en línea", f"n.º {found['similar']}"):
            self.assertIn(text, pdf)

    def test_the_cited_nonconformity_lists_who_cites_it_as_similar(self) -> None:
        found = self.cited()
        self.login(OPERATIVO)
        page = self.html(f"{BASE}/{found['similar']}")
        self.assertIn("citada como similar por", page.lower())
        self.assertIn(f'href="{BASE}/{found["nc"]}">', self.section(page, "citada-por"))
        self.assertIn(f"n.º {found['nc']}", self.pdf(found["similar"]))

    def test_the_page_and_the_pdf_list_the_changes_that_originate_from_it(self) -> None:
        nc_id = self.nc()
        with self.app.app_context():
            change = qms_changes.changes.create(db.session, SYSTEM, {
                "titulo": "Nuevo control de entrada", "descripcion": "d",
                "origen": "no_conformidad", "proposito": "p", "responsable_id": self.eva,
                "fecha_propuesta": date(2026, 9, 5), "no_conformidad_id": nc_id},
                today=date(2026, 9, 6))
            db.session.commit()
            change_id = change.id
        self.login(ADMIN)
        page = self.html(f"{BASE}/{nc_id}")
        self.assertIn(f'href="/cambios/{change_id}">Nuevo control de entrada</a>', page)
        self.assertIn("Nuevo control de entrada", self.pdf(nc_id))

    def test_the_risk_and_the_opportunity_list_the_citing_nonconformities(self) -> None:
        found = self.cited()
        self.login(OPERATIVO)
        for base, key in ((RISKS, "risk"), (OPPORTUNITIES, "opportunity")):
            with self.subTest(base=base):
                card = self.section(self.html(f"{base}/{found[key]}"), "no-conformidades")
                self.assertIn(f'href="{BASE}/{found["nc"]}"', card)
        empty = self.risk(titulo="Sin citas")
        self.assertIn("Ninguna no conformidad", self.section(
            self.html(f"{RISKS}/{empty}"), "no-conformidades"))

    def test_a_cited_risk_or_opportunity_offers_no_delete_and_the_post_is_refused(self) -> None:
        found = self.cited()
        free = self.risk(titulo="Libre")
        self.login(ADMIN)
        for base, key in ((RISKS, "risk"), (OPPORTUNITIES, "opportunity")):
            with self.subTest(base=base):
                self.assertNotIn(f"{base}/{found[key]}/eliminar", self.html(f"{base}/{found[key]}"))
        self.assertIn(f"{RISKS}/{free}/eliminar", self.html(f"{RISKS}/{free}"))
        with patch("app.routes.risk_routes.local_today", return_value=date(2026, 10, 17)):
            response = self.client.post(f"{RISKS}/{found['risk']}/eliminar", data={})
        self.assertEqual(302, response.status_code)
        with self.app.app_context():
            from app.models import Riesgo
            self.assertIsNotNone(db.session.get(Riesgo, found["risk"]))

    def test_the_pages_without_any_link_say_so(self) -> None:
        nc_id = self.nc()
        self.login(OPERATIVO)
        page = self.html(f"{BASE}/{nc_id}")
        self.assertIn("No cita ningún riesgo.", page)
        self.assertIn("No cita ninguna oportunidad.", page)
        self.assertIn("No cita ninguna no conformidad similar.", page)


def _without_read(resource, *roles):
    """Patch the policy so that ``roles`` lose the read grant on ``resource`` (S2 of
    quality-hardening: no role lacks it today, but the pages must not depend on that)."""
    from dataclasses import replace

    from app.services import policy

    grant = policy._MATRIX[resource]
    return patch.dict(policy._MATRIX, {resource: replace(grant, read=grant.read - set(roles))})


class GrantTestCase(LinksScreensBase):
    """Each 10.2 card and picker follows the read grant of the register it shows."""

    cited = PagesTestCase.cited

    def test_the_risk_and_opportunity_cards_need_their_read_grant(self) -> None:
        from app.services.policy import Resource

        found = self.cited()
        self.login(OPERATIVO)
        with _without_read(Resource.RISKS_OPPORTUNITIES, OPERATIVO):
            page = self.html(f"{BASE}/{found['nc']}")
            pdf = self.pdf(found["nc"])
        for text in ("Fallo de proveedor", "Venta en línea", 'id="riesgos-citados"',
                     'id="oportunidades-citadas"'):
            self.assertNotIn(text, page)
        for text in ("Fallo de proveedor", "Venta en línea", "Riesgos actualizados",
                     "Oportunidades actualizadas"):
            self.assertNotIn(text, pdf)
        self.assertIn(f'href="{BASE}/{found["similar"]}">', self.section(page, "similares"))
        self.assertIn(f"n.º {found['similar']}", pdf)

    def test_the_form_works_without_the_risk_read_grant(self) -> None:
        from app.services.policy import Resource

        self.risk(titulo="Fallo de proveedor")
        similar = self.nc()
        self.login(OPERATIVO)
        with _without_read(Resource.RISKS_OPPORTUNITIES, OPERATIVO):
            page = self.html(f"{BASE}/nueva")
            self.assertNotIn("Fallo de proveedor", page)
            self.assertNotIn("<option", self.select(page, "riesgos"))
            self.assertNotIn("<option", self.select(page, "oportunidades"))
            self.assertIn(f'value="{similar}"', self.select(page, "similares"))
            response = self.post(f"{BASE}/nueva", FORM | {"similares": [str(similar)]})
        nc_id = int(response.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(([], [], [similar]), self.links_of(nc_id))

    def test_a_cited_record_offers_no_delete_whatever_the_viewer_reads(self) -> None:
        from app.services.policy import Resource

        found = self.cited()
        self.login(ADMIN)
        with _without_read(Resource.NONCONFORMITIES, ADMIN):
            for base, key in ((RISKS, "risk"), (OPPORTUNITIES, "opportunity")):
                with self.subTest(base=base):
                    page = self.html(f"{base}/{found[key]}")
                    self.assertNotIn('id="no-conformidades"', page)
                    self.assertNotIn(f"{base}/{found[key]}/eliminar", page)
            free = self.risk(titulo="Libre")
            self.assertIn(f"{RISKS}/{free}/eliminar", self.html(f"{RISKS}/{free}"))

    def test_a_record_cited_by_a_change_offers_no_delete_whatever_the_viewer_reads(self) -> None:
        from app.services.policy import Resource

        risk = self.risk(titulo="Citado por un cambio")
        with self.app.app_context():
            qms_changes.changes.create(db.session, SYSTEM, {
                "titulo": "Control nuevo", "descripcion": "d", "origen": "riesgo",
                "proposito": "p", "responsable_id": self.eva,
                "fecha_propuesta": date(2026, 9, 5), "riesgo_id": risk},
                today=date(2026, 9, 6))
            db.session.commit()
        self.login(ADMIN)
        with _without_read(Resource.QMS_CHANGES, ADMIN):
            self.assertNotIn(f"{RISKS}/{risk}/eliminar", self.html(f"{RISKS}/{risk}"))

    def test_editing_without_the_risk_read_grant_keeps_the_links_it_cannot_see(self) -> None:
        from app.services.policy import Resource

        found = self.cited()
        self.login(OPERATIVO)
        with _without_read(Resource.RISKS_OPPORTUNITIES, OPERATIVO):
            self.post(f"{BASE}/editar/{found['nc']}", FORM | {"descripcion": "Otra"})
        self.assertEqual(([found["risk"]], [found["opportunity"]], []),
                         self.links_of(found["nc"]))
