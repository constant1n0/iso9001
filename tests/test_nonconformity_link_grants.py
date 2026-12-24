"""A nonconformity edit by a viewer without the risk read grant keeps the 10.2 links (S2)."""

from __future__ import annotations

import test_nonconformity_links_screens as screens
from test_nonconformity_links_screens import BASE, FORM, OPERATIVO, _without_read

from app.extensions import db
from app.models import NoConformidad
from app.services.policy import Resource


class EditWithoutRiskGrantTestCase(screens.LinksScreensBase):
    cited = screens.PagesTestCase.cited

    def test_a_crafted_risk_post_is_ignored_and_does_not_fail(self) -> None:
        found = self.cited()
        other = self.risk(titulo="Otro")
        self.login(OPERATIVO)
        with _without_read(Resource.RISKS_OPPORTUNITIES, OPERATIVO):
            response = self.client.post(f"{BASE}/editar/{found['nc']}",
                                        data=FORM | {"riesgos": [str(other)]})
        self.assertEqual(200, response.status_code)  # the form is shown again, no server error
        self.assertEqual(([found["risk"]], [found["opportunity"]], [found["similar"]]),
                         self.links_of(found["nc"]))

    def test_other_fields_apply_and_the_risk_and_opportunity_links_stay(self) -> None:
        found = self.cited()
        self.login(OPERATIVO)
        with _without_read(Resource.RISKS_OPPORTUNITIES, OPERATIVO):
            self.post(f"{BASE}/editar/{found['nc']}",
                      FORM | {"gravedad": "mayor", "similares": [str(found["similar"])]},
                      expect=f"{BASE}/{found['nc']}")
        with self.app.app_context():
            self.assertEqual("mayor", db.session.get(NoConformidad, found["nc"]).gravedad.name)
        self.assertEqual(([found["risk"]], [found["opportunity"]], [found["similar"]]),
                         self.links_of(found["nc"]))
