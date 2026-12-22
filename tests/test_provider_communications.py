"""8.4.3: the provider page lists the communication plans addressed to that provider.

A plan whose recipients include the provider appears with a link to it and its
latest recorded communication (date and evidence), or an empty note; plans for
other providers do not appear; a retired plan is listed marked as retired; a user
who may not read communications gets the page without the section. Every role
reads communications today, so that last rule is tested by withdrawing the read
grant from the policy the communications list also uses.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

from sqlalchemy import event
from test_audit_screens import ADMIN, OPERATIVO, SYSTEM
from test_provider_screens import BASE, TODAY, ProviderScreensBase

from app.extensions import db
from app.services import communication, communication_log
from app.services import policy as central_policy
from app.services.policy import Action, Resource

SECTION = "comunicaciones"
EMPTY = "Ningún plan de comunicación se dirige a este proveedor."


class ProviderCommunicationsTestCase(ProviderScreensBase):
    def plan(self, title: str, provider_ids: list[int], **values) -> int:
        with self.app.app_context():
            found = communication.items.create(db.session, SYSTEM, {
                "title": title, "content": "Requisitos de calidad", "scope": "externa",
                "channel": "correo", "owner_id": self.eva, "frequency": "Anual",
                "next_date": date(2027, 1, 1), "provider_ids": provider_ids} | values)
            db.session.commit()
            return found.id

    def record(self, plan_id: int, day: date, evidence: str) -> None:
        with self.app.app_context():
            communication_log.items.create(db.session, SYSTEM, {
                "plan_id": plan_id, "date": day, "communicator_id": self.eva,
                "channel": "correo", "audience_text": "Proveedor", "summary": "Enviado",
                "evidence": evidence, "next_date": date(2027, 6, 1)}, today=TODAY)
            db.session.commit()

    def retire(self, plan_id: int) -> None:
        with self.app.app_context():
            communication.items.update(db.session, SYSTEM, plan_id, {"retired": True})
            db.session.commit()

    def section(self, provider_id: int) -> str:
        return self.text(self.block(self.html(f"{BASE}/{provider_id}"), SECTION))

    def test_a_plan_addressed_to_the_provider_shows_its_link_and_latest_communication(self) -> None:
        mine = self.provider("Aceros del Norte")
        plan = self.plan("Requisitos de compra", [mine])
        self.record(plan, date(2026, 9, 1), "Correo antiguo")
        self.record(plan, date(2026, 10, 1), "Acta de entrega 42")
        self.login(ADMIN)
        page = self.html(f"{BASE}/{mine}")
        self.assertIn(f'href="/comunicaciones/{plan}">Requisitos de compra</a>',
                      self.block(page, SECTION))
        text = self.section(mine)
        self.assertIn("01/10/2026", text)
        self.assertIn("Acta de entrega 42", text)
        self.assertNotIn("Correo antiguo", text)

    def test_a_plan_without_communications_says_so(self) -> None:
        mine = self.provider("Aceros del Norte")
        self.plan("Requisitos de compra", [mine])
        self.login(ADMIN)
        self.assertIn("Requisitos de compra", self.section(mine))
        self.assertIn("Sin comunicaciones registradas", self.section(mine))

    def test_a_provider_without_plans_shows_the_empty_state(self) -> None:
        mine = self.provider("Aceros del Norte")
        self.login(ADMIN)
        self.assertIn(EMPTY, self.section(mine))

    def test_plans_for_other_providers_do_not_appear(self) -> None:
        mine = self.provider("Aceros del Norte")
        other = self.provider("Plásticos del Sur")
        both = self.plan("Plan compartido", [mine, other])
        self.plan("Plan ajeno", [other])
        self.record(both, date(2026, 10, 1), "Acta compartida")
        self.login(ADMIN)
        text = self.section(mine)
        self.assertIn("Plan compartido", text)
        self.assertNotIn("Plan ajeno", text)
        self.assertIn(EMPTY, self.section(self.provider("Sin planes")))

    def test_a_retired_plan_is_listed_marked_as_retired(self) -> None:
        mine = self.provider("Aceros del Norte")
        plan = self.plan("Plan retirado", [mine])
        self.record(plan, date(2026, 10, 1), "Acta final")
        self.plan("Plan vigente", [mine])
        self.retire(plan)
        self.login(ADMIN)
        text = self.section(mine)
        self.assertIn("Plan retirado", text)
        self.assertIn("Retirada", text)
        self.assertIn("Acta final", text)
        self.assertEqual(1, text.count("Retirada"))
        self.assertLess(text.index("Plan vigente"), text.index("Plan retirado"))

    def test_a_user_who_cannot_read_communications_gets_the_page_without_the_section(self) -> None:
        mine = self.provider("Aceros del Norte")
        self.plan("Requisitos de compra", [mine])
        self.login(OPERATIVO)
        self.assertIn('id="comunicaciones"', self.html(f"{BASE}/{mine}"))
        real = central_policy.can

        def without_communications(actor, action, resource):
            if Resource(resource) is Resource.COMMUNICATION and Action(action) is Action.READ:
                return False
            return real(actor, action, resource)

        with patch.object(central_policy, "can", without_communications):
            response = self.client.get(f"{BASE}/{mine}")
            page = response.get_data(as_text=True)
        self.assertEqual(200, response.status_code)
        self.assertNotIn('id="comunicaciones"', page)
        self.assertNotIn("Requisitos de compra", page)
        self.assertNotIn(EMPTY, page)
        self.assertIn("Aceros del Norte", page)

    def read_counting_queries(self, provider_id: int) -> tuple[int, dict[str, str | None]]:
        statements: list[str] = []

        def count(conn, cursor, statement, *args) -> None:
            statements.append(statement)

        with self.app.app_context():
            event.listen(db.engine, "before_cursor_execute", count)
            try:
                found = communication.for_provider(db.session, SYSTEM, provider_id)
            finally:
                event.remove(db.engine, "before_cursor_execute", count)
            return len(statements), {plan.title: log and log.evidence for plan, log in found}

    def test_reading_the_latest_communications_does_not_grow_with_the_plans(self) -> None:
        alone = self.provider("Aceros del Norte")
        crowded = self.provider("Plásticos del Sur")
        self.record(self.plan("Compras", [alone]), date(2026, 10, 1), "Pedido firmado")
        plans = [self.plan(title, [crowded]) for title in ("Auditorías", "Cambios", "Compras")]
        self.record(plans[0], date(2026, 9, 1), "Acta antigua")
        self.record(plans[0], date(2026, 10, 1), "Acta de auditoría")
        self.record(plans[2], date(2026, 8, 1), "Pedido firmado")
        queries_alone, latest_alone = self.read_counting_queries(alone)
        queries_crowded, latest_crowded = self.read_counting_queries(crowded)
        self.assertEqual({"Compras": "Pedido firmado"}, latest_alone)
        self.assertEqual({"Auditorías": "Acta de auditoría", "Cambios": None,
                          "Compras": "Pedido firmado"}, latest_crowded)
        # The latest logs of all the plans come from one query, not one query per plan.
        self.assertEqual(queries_alone, queries_crowded)

    def test_the_provider_page_keeps_its_existing_sections(self) -> None:
        mine = self.provider("Aceros del Norte")
        self.login(ADMIN)
        response = self.client.get(f"{BASE}/{mine}")
        page = response.get_data(as_text=True)
        self.assertEqual(200, response.status_code)
        for marker in ("Aceros del Norte", "Identificación", "Pendiente", "Desempeño",
                       "Sin evaluaciones todavía.", "No conformidades"):
            self.assertIn(marker, page)
