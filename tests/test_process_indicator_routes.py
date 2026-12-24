"""JSON registers of processes and audit indicators as thin adapters over their services."""

from __future__ import annotations

import unittest

from json_register_routes import JsonRegisterContract
from register_routes import RegisterRoutesBase

from app.models import AuditoriaIndicador, ProcesoOperacion, RoleEnum
from app.services import audit_indicators, process_operations


class ProcessRoutesTestCase(JsonRegisterContract, RegisterRoutesBase):
    BASE = "/proceso_operacion/"
    MODEL = ProcesoOperacion
    PK = "id_proceso"
    CREATE = {"proceso": "Compras", "criterio_calidad": "Homologados",
              "no_conformidad": "Retraso"}
    UPDATE = {"criterio_calidad": "Evaluación anual"}
    UPDATED_KEY = "criterio_calidad"
    SERVICE = process_operations
    SEED = {"proceso": "Producción"}
    BAD = ({"criterio_calidad": "x"}, {"proceso": " "}, {"proceso": "x" * 101},
           {"proceso": "Ok", "control_proveedor": True})  # derived from the providers (D17)
    UNIQUE = ("proceso", "Producción")
    PAGE_KEY = "proceso"
    PAGE_VALUES = ({"proceso": "Uno"}, {"proceso": "Dos"}, {"proceso": "Tres"})


class IndicatorRoutesTestCase(RegisterRoutesBase):
    """The legacy register is read-only history (D19): it lists, shows and deletes as before and
    refuses to create or edit entries."""

    BASE = "/auditoria_indicador/"
    SEEDS = ({"area_auditoria": "Uno", "fecha_auditoria": "2026-10-05T09:30:00"},
             {"area_auditoria": "Dos"}, {"area_auditoria": "Tres"})

    def seeded(self) -> list[int]:
        return [self.seed_with(audit_indicators, values) for values in self.SEEDS]

    def rows(self):
        return self.client.get(self.BASE).get_json()

    def test_listing_is_paginated_in_id_order_and_serialized_as_iso(self) -> None:
        ids = self.seeded()
        self.login()
        response = self.client.get(self.BASE)
        self.assertEqual(200, response.status_code)
        rows = response.get_json()
        self.assertEqual(["Uno", "Dos", "Tres"], [row["area_auditoria"] for row in rows])
        self.assertEqual(ids, [row["id_auditoria"] for row in rows])
        self.assertEqual("2026-10-05T09:30:00", rows[0]["fecha_auditoria"])
        second = self.client.get(f"{self.BASE}?per_page=2&page=2").get_json()
        self.assertEqual(["Tres"], [row["area_auditoria"] for row in second])
        for query in ("page=0", "page=-3", "page=abc", "per_page=0", "per_page=" + "9" * 40):
            with self.subTest(query=query):
                self.assertEqual(200, self.client.get(f"{self.BASE}?{query}").status_code)
        self.assertEqual([], self.client.get(f"{self.BASE}?page=" + "9" * 40).get_json())

    def test_page_size_is_clamped_to_the_documented_maximum(self) -> None:
        from unittest.mock import patch

        from app.services import crud

        self.seeded()
        self.login()
        with patch.object(crud, "MAX_PER_PAGE", 2):
            self.assertEqual(2, len(self.client.get(f"{self.BASE}?per_page=50").get_json()))

    def test_unknown_records_answer_404_even_when_the_write_would_be_refused(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        json_accept = {"Accept": "application/json"}
        for response in (self.client.put(f"{self.BASE}999", json={"resultado": "x"}),
                         self.client.delete(f"{self.BASE}999", headers=json_accept)):
            self.assertEqual(404, response.status_code)
            self.assertIn("error", response.get_json())

    def test_creating_and_editing_are_refused_with_the_quality_objectives_message(self) -> None:
        (record_id, *_) = self.seeded()
        self.login(RoleEnum.ADMINISTRADOR)
        before = self.rows()
        for response in (self.client.post(self.BASE, json={"area_auditoria": "Nueva"}),
                         self.client.post(self.BASE, json={"campo_inventado": 1}),
                         self.client.put(f"{self.BASE}{record_id}", json={"resultado": "x"})):
            self.assertEqual(422, response.status_code)
            self.assertEqual(audit_indicators.READ_ONLY, response.get_json()["error"])
        self.assertEqual(400, self.client.post(self.BASE, json={}).status_code)  # as before
        self.assertEqual(before, self.rows())
        self.assertEqual(["create"] * 3, self.actions())  # nothing but the seeds

    def test_the_matrix_still_decides_before_the_refusal_and_only_administrators_delete(self) -> None:
        (record_id, *_) = self.seeded()
        url = f"{self.BASE}{record_id}"
        json_accept = {"Accept": "application/json"}
        self.login(RoleEnum.OPERATIVO)
        self.assertEqual(200, self.client.get(self.BASE).status_code)  # everyone reads
        for response in (self.client.post(self.BASE, json={"area_auditoria": "N"}),
                         self.client.put(url, json={"resultado": "x"}),
                         self.client.delete(url, headers=json_accept)):
            self.assertEqual(403, response.status_code)
        self.login(RoleEnum.AUDITOR)
        self.assertEqual(403, self.client.delete(url, headers=json_accept).status_code)
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.client.delete(url, headers=json_accept)
        self.assertEqual((200, {"message"}), (response.status_code, set(response.get_json())))
        self.assertEqual(2, self.count(AuditoriaIndicador))
        self.assertEqual("delete", self.actions()[-1])


if __name__ == "__main__":
    unittest.main()
