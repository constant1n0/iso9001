"""Management review action register and dashboard cards (MR-2 and RO-3).

Kept apart from ``test_management_review_screens`` and ``test_risk_screens`` so
the register and the cards can ship in their own commits. The register
(``/revisiones-direccion/acciones``) lists every review's actions, filters them
by state, owner, type and overdue, links each to its review and flags the
overdue ones. Its dashboard card lists the overdue actions to administrators and
auditors only, and empties once they are followed up. Other roles are refused.

The risks and opportunities card (clause 6.1, ``risks-opportunities``) counts
what ``risks.attention`` flags, each linked to the list filtered to the same
records, for every role; the external providers card (clause 8.4,
``external-providers``) does the same with ``providers.attention``, and the
changes card (clause 6.3, ``change-planning``) with ``qms_changes.attention``.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from html import unescape
from unittest.mock import patch

from test_audit_screens import ADMIN, AUDITOR, OPERATIVO, SYSTEM
from test_change_screens import BASE as CHANGES
from test_change_screens import TODAY as CHANGES_TODAY
from test_change_screens import ChangeScreensBase
from test_management_review_screens import BASE, OVERDUE, ReviewScreensBase
from test_provider_screens import BAD, ProviderScreensBase
from test_provider_screens import BASE as PROVIDERS
from test_risk_screens import OPPORTUNITIES, RISKS, RiskScreensBase

from app.extensions import db
from app.models import RoleEnum
from app.services import providers

CARD_ITEM = re.compile(r'<a href="([^"]+)">([^<]+)</a></span>\s*<span class="list__secondary">'
                       r'<span class="badge badge--danger">(\d+)</span>')


class ActionRegisterTestCase(ReviewScreensBase):
    def test_the_register_filters_by_state_owner_type_and_overdue(self) -> None:
        rid = self.review([self.ana])
        late = self.action(rid, fecha_limite=date(2026, 9, 30))
        going = self.action(rid, tipo="cambio_sgc", responsable_id=self.luis, estado="en_curso")
        done = self.action(rid, tipo="recursos", estado="completada",
                           fecha_completada=date(2026, 8, 1), fecha_limite=date(2026, 9, 1))
        older = self.review(fecha=date(2025, 11, 5), periodo_desde=date(2025, 1, 1),
                            periodo_hasta=date(2025, 10, 31))
        cancelled = self.action(older, estado="cancelada")
        self.login(AUDITOR)
        url = f"{BASE}/acciones"
        cases = {"": {late, going, done, cancelled}, "?estado=en_curso": {going},
                 f"?responsable_id={self.luis}": {going}, "?tipo=recursos": {done},
                 "?vencida=1": {late}, "?vencida=0": {going, done, cancelled},
                 "?estado=pendiente&vencida=1": {late},
                 "?estado=nada&tipo=nada&vencida=quizas": {late, going, done, cancelled},
                 "?responsable_id=99999": {late, going, done, cancelled}}
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(expected, self.listed(f"{url}{query}", "accion"))
        html = self.html(url)
        for text in (f'href="{BASE}/{rid}"', OVERDUE, "Eva Ruiz", "Oportunidad de mejora"):
            self.assertIn(text, self.row(html, "accion", late))
        self.assertIn(f'href="{BASE}/{older}"', self.row(html, "accion", cancelled))
        self.assertNotIn(OVERDUE, self.row(html, "accion", going))
        self.assertIn(f'<option selected value="{self.luis}">Luis Gil</option>',
                      self.html(f"{url}?responsable_id={self.luis}"))
        self.assertIn(f'href="{url}"', self.html(f"{BASE}/"))
        self.login(OPERATIVO)
        self.denied("get", url)


class DashboardCardTestCase(ReviewScreensBase):
    def card(self) -> str | None:
        match = re.search(r'<article class="card" id="acciones-revision">(.*?)</article>',
                          self.html("/dashboard/"), re.S)
        return match.group(1) if match else None

    def test_the_card_lists_overdue_actions_to_administrators_and_auditors(self) -> None:
        rid = self.review([self.ana])
        late = self.action(rid, descripcion="Revisar el plan de formación",
                           responsable_id=self.luis, fecha_limite=date(2026, 9, 30))
        self.action(rid, descripcion="Contratar un técnico", fecha_limite=date(2026, 10, 31))
        self.action(rid, descripcion="Cerrar el expediente", estado="completada",
                    fecha_completada=date(2026, 8, 1), fecha_limite=date(2026, 9, 1))
        self.advance(rid, "hold", "close")
        for role in (ADMIN, AUDITOR):
            with self.subTest(role=role.name):
                self.login(role)
                card = self.card()
                for text in (f'href="{BASE}/{rid}">Revisar el plan de formación</a>', "Luis Gil",
                             "1 vencida", f'href="{BASE}/acciones?vencida=1"'):
                    self.assertIn(text, card)
                self.assertNotIn("Contratar un técnico", card)
                self.assertNotIn("Cerrar el expediente", card)

        # Following the late action up on the closed review empties the card.
        self.post(f"{BASE}/{rid}/acciones/{late}/editar", {
            "estado": "completada", "fecha_completada": "2026-10-11",
            "resultado": "Plan revisado"}, expect=f"{BASE}/{rid}")
        self.assertIn("Ninguna acción de la revisión por la dirección está vencida.",
                      self.card())
        self.login(OPERATIVO)
        self.assertIsNone(self.card())


class RiskCardTestCase(RiskScreensBase):
    def card(self) -> str:
        match = re.search(r'<article class="card" id="riesgos-oportunidades">(.*?)</article>',
                          self.html("/dashboard/"), re.S)
        self.assertIsNotNone(match, "the dashboard card is missing")
        return match.group(1)

    def test_the_card_links_what_needs_attention_to_the_filtered_lists(self) -> None:
        high = self.risk(titulo="Crítico sin acción", probabilidad=5, impacto=5)
        late = self.risk(titulo="Revisión pasada", probabilidad=1, impacto=1,
                         fecha_identificacion=date(2026, 1, 1), fecha_revision=date(2026, 9, 30))
        pending = self.risk(titulo="Sin valorar")
        closed = self.risk(titulo="Cerrado sin valorar")
        self.update("risks", closed, {"estado": "cerrado"})
        waiting = self.opportunity(titulo="Oportunidad sin valorar")
        overdue = self.opportunity(titulo="Oportunidad por revisar", beneficio=3, viabilidad=3,
                                   fecha_identificacion=date(2026, 1, 1),
                                   fecha_revision=date(2026, 10, 16))
        expected = [
            (f"{RISKS}/?alto_sin_accion=1", "Riesgos altos o críticos sin acción abierta", {high}),
            (f"{RISKS}/?revision_vencida=1", "Riesgos con la revisión vencida", {late}),
            (f"{OPPORTUNITIES}/?revision_vencida=1", "Oportunidades con la revisión vencida",
             {overdue}),
            (f"{RISKS}/?sin_valorar=1&abierto=1", "Riesgos sin valorar", {pending}),
            (f"{OPPORTUNITIES}/?sin_valorar=1&abierto=1", "Oportunidades sin valorar", {waiting}),
        ]
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                items = [(unescape(href), label, int(count))
                         for href, label, count in CARD_ITEM.findall(self.card())]
                self.assertEqual([(href, label, len(ids)) for href, label, ids in expected],
                                 items)
        for href, _, ids in expected:
            with self.subTest(link=href):
                self.assertEqual(ids, set(self.rows(href)))

        self.action(riesgo_id=high)
        self.assertNotIn("sin acción abierta", self.card())
        for rid in (late, pending):
            self.update("risks", rid, {"estado": "cerrado"})
        for oid in (waiting, overdue):
            self.update("opportunities", oid, {"estado": "descartada"})
        self.assertIn("Ningún riesgo ni oportunidad requiere atención.", self.card())


class ProviderCardTestCase(ProviderScreensBase):
    """The external providers card (EP6 of external-providers)."""

    def card(self) -> str:
        match = re.search(r'<article class="card" id="proveedores">(.*?)</article>',
                          self.html("/dashboard/"), re.S)
        self.assertIsNotNone(match, "the dashboard card is missing")
        return match.group(1)

    def test_the_card_links_what_needs_attention_to_the_filtered_lists(self) -> None:
        compras = self.process("Compras")
        late = self.provider("Calibraciones Sur", fecha_proxima_evaluacion=date(2026, 10, 1))
        blocked = self.provider("Transportes Rápidos", procesos=[compras])
        self.login(ADMIN)  # blocked through its page, like an administrator does
        self.post(f"{PROVIDERS}/{blocked}/bloquear", {"motivo": "Lote rechazado"},
                  expect=f"{PROVIDERS}/{blocked}")
        self.decide(self.provider("Bloqueado sin procesos"), "block")
        unsuitable = self.provider("Aceros del Norte")
        self.decide(unsuitable, "approve")
        self.evaluate(unsuitable, BAD)
        expected = [
            (f"{PROVIDERS}/?evaluacion_vencida=1", "Proveedores con la evaluación vencida", {late}),
            (f"{PROVIDERS}/?estado=bloqueado&con_procesos=1", "Proveedores bloqueados con procesos",
             {blocked}),
            (f"{PROVIDERS}/?estado=aprobado&ultimo_resultado=no_apto",
             "Proveedores aprobados con resultado «No apto»", {unsuitable}),
        ]
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                items = [(unescape(href), label, int(count))
                         for href, label, count in CARD_ITEM.findall(self.card())]
                self.assertEqual([(href, label, len(ids)) for href, label, ids in expected],
                                 items)
        for href, _, ids in expected:
            with self.subTest(link=href):
                self.assertEqual(ids, set(self.rows(href)))

        self.evaluate(late, fecha_proxima=date(2027, 4, 1))
        self.evaluate(unsuitable, fecha=date(2026, 10, 15))
        with self.app.app_context():
            providers.providers.update(db.session, SYSTEM, blocked, {"procesos": []})
            db.session.commit()
        self.assertIn("Ningún proveedor requiere atención.", self.card())


class ChangeCardTestCase(ChangeScreensBase):
    """The changes card (CP6 of change-planning): what ``qms_changes.attention`` flags."""

    routes = ("app.routes.change_routes", "app.routes.dashboard_routes")

    def card(self) -> str | None:
        match = re.search(r'<article class="card" id="cambios">(.*?)</article>',
                          self.html("/dashboard/"), re.S)
        return match.group(1) if match else None

    def test_the_card_links_what_needs_attention_to_the_filtered_lists(self) -> None:
        self.login(ADMIN)
        self.assertIn("Ningún cambio requiere atención.", self.card())
        proposed = self.change("Firma digital")
        self.task(proposed, fecha_limite=CHANGES_TODAY - timedelta(days=1))
        late = self.approved("ERP con retraso",
                             fecha_prevista=CHANGES_TODAY - timedelta(days=1))
        self.approved("ERP al día")
        implemented = self.implemented("Portal de clientes")
        self.reviewed("Ya revisado")
        expected = [
            (f"{CHANGES}/?estado=propuesto", "Cambios pendientes de aprobación", {proposed}),
            (f"{CHANGES}/?fuera_de_plazo=1", "Cambios aprobados con la implantación vencida",
             {late}),
            (f"{CHANGES}/?tareas_vencidas=1", "Cambios con tareas vencidas", {proposed}),
            (f"{CHANGES}/?estado=implantado", "Cambios implantados sin revisar su eficacia",
             {implemented}),
        ]
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                items = [(unescape(href), label, int(count))
                         for href, label, count in CARD_ITEM.findall(self.card())]
                self.assertEqual([(href, label, len(ids)) for href, label, ids in expected],
                                 items)
                self.assertIn('<span class="badge badge--danger">4</span>', self.card())
        for href, _, ids in expected:
            with self.subTest(link=href):
                self.assertEqual(ids, set(self.rows(href)))
        self.login(ADMIN)  # who reads everything else the dashboard shows
        with patch("app.routes.dashboard_routes.can",
                   side_effect=lambda action, resource: resource != "qms_changes"):
            self.assertIsNone(self.card())

    def test_overdue_tasks_count_the_changes_holding_them_as_the_linked_list_does(self) -> None:
        """Two overdue tasks in one change count one change: the alert links to the change
        list filtered by ``tareas_vencidas``, which shows each change once."""
        change = self.change("Firma digital")
        for days in (1, 2):
            self.task(change, fecha_limite=CHANGES_TODAY - timedelta(days=days))
        other = self.change("Portal de clientes")
        self.task(other, fecha_limite=CHANGES_TODAY - timedelta(days=1))
        self.login(OPERATIVO)
        items = {label: (unescape(href), int(count))
                 for href, label, count in CARD_ITEM.findall(self.card())}
        href, count = items["Cambios con tareas vencidas"]
        self.assertEqual((f"{CHANGES}/?tareas_vencidas=1", 2), (href, count))
        self.assertEqual({change, other}, set(self.rows(href)))
        self.assertEqual(count, len(self.rows(href)))
        self.assertIn('<span class="badge badge--danger">4</span>', self.card())  # 2 + 2


# S5 of ui-refresh: operational controls, complaints and improvements on the dashboard, and
# the split between the cards that need attention and the compact «Al día» band.
from register_routes import RegisterRoutesBase  # noqa: E402

from app.models import EquipoMedicion  # noqa: E402
from app.services import (  # noqa: E402
    equipment, improvements, infrastructure, operational_controls, people, policy,
    process_operations, reclamaciones,
)
from app.services.actor import Actor  # noqa: E402
from app.services.policy import Action, Resource  # noqa: E402
from mcp_support import survey_values  # noqa: E402

PANEL_TODAY = date(2026, 10, 18)
NEW_CARDS = {"controles-operacionales": "operational_controls", "reclamaciones": "complaints",
             "mejoras": "improvements"}


def card_of(html: str, card_id: str) -> str | None:
    match = re.search(rf'<article class="card" id="{card_id}">(.*?)</article>', html, re.S)
    return match.group(1) if match else None


def sections(html: str) -> tuple[str, str]:
    """The «Requiere atención» and «Al día» parts of the dashboard, empty when absent."""
    pending = clear = ""
    if 'id="pendientes"' in html:
        pending = html.split('id="pendientes"', 1)[1].split('id="al-dia"', 1)[0]
    if 'id="al-dia"' in html:
        clear = html.split('id="al-dia"', 1)[1].split('id="tendencias"', 1)[0]
    return pending, clear


class PendingCardsTestCase(RegisterRoutesBase):
    def setUp(self) -> None:
        super().setUp()
        # The dashboard and the lists it links to judge «overdue» on the same day.
        for module in ("dashboard_routes", "operational_control_routes"):
            today = patch(f"app.routes.{module}.local_today", return_value=PANEL_TODAY)
            today.start()
            self.addCleanup(today.stop)
        self.who = Actor(self.ids[RoleEnum.ADMINISTRADOR], "administrador", RoleEnum.ADMINISTRADOR,
                         "cli", reason="Motivo de prueba")
        with self.app.app_context():
            process_operations.create(db.session, self.who, {"proceso": "Fabricación"})
            people.create(db.session, self.who, {"nombre": "Ana Ruiz",
                                                 "user_id": self.ids[RoleEnum.ADMINISTRADOR]})
            self.customer = survey_values("Talleres Norte")["cliente_id"]
            db.session.commit()

    def control(self, fecha_proxima: date) -> int:
        with self.app.app_context():
            found = operational_controls.items.create(db.session, self.who, {
                "proceso_id": 1, "descripcion": f"Inspección {fecha_proxima}", "criterio": "1 mm",
                "frecuencia": "Cada lote", "registro_esperado": "Informe",
                "fecha_proxima": fecha_proxima})
            db.session.commit()
            return found.id

    def complaint(self, respond: bool = False) -> int:
        with self.app.app_context():
            found = reclamaciones.create(db.session, self.who, {
                "cliente_id": self.customer, "descripcion": "Retraso"}, today=PANEL_TODAY)
            if respond:
                reclamaciones.respond(db.session, self.who, found.id, "Enviado", today=PANEL_TODAY)
            db.session.commit()
            return found.id

    def improvement(self, implemented: bool = False) -> int:
        with self.app.app_context():
            found = improvements.create(db.session, self.who, {
                "descripcion": "Etiqueta ilegible", "fecha_identificacion": PANEL_TODAY},
                today=PANEL_TODAY)
            key = found.id_mejora
            if implemented:  # the lifecycle moves only through the web
                web = Actor(self.ids[RoleEnum.ADMINISTRADOR], "administrador", RoleEnum.ADMINISTRADOR, "web")
                improvements.approve(db.session, web, key, today=PANEL_TODAY)
                improvements.implement(db.session, web, key, fecha=PANEL_TODAY,
                                       today=PANEL_TODAY)
            db.session.commit()
            return key

    def html(self, url: str) -> str:
        return self.client.get(url).get_data(as_text=True)

    def rows(self, href: str) -> set[int]:
        base = href.split("?", 1)[0].rstrip("/")
        body = self.html(href).split("<tbody>", 1)[1].split("</tbody>", 1)[0]
        return {int(found) for found in re.findall(rf'href="{base}/(\d+)"', body)}

    def test_each_new_card_links_what_is_pending_to_the_filtered_list(self) -> None:
        late = self.control(PANEL_TODAY - timedelta(days=1))
        self.control(PANEL_TODAY + timedelta(days=5))
        received = self.complaint()
        answered = self.complaint(respond=True)
        proposed = self.improvement()
        implemented = self.improvement(implemented=True)
        expected = {
            "controles-operacionales": [
                ("/controles/?vencida=1", "Controles operacionales vencidos", {late})],
            "reclamaciones": [
                ("/reclamaciones/?estado=recibida", "Reclamaciones sin responder", {received}),
                ("/reclamaciones/?estado=respondida", "Reclamaciones respondidas sin cerrar",
                 {answered})],
            "mejoras": [
                ("/mejoras/?estado=propuesta", "Mejoras propuestas pendientes de aprobación",
                 {proposed}),
                ("/mejoras/?estado=implantada", "Mejoras implantadas sin revisar su eficacia",
                 {implemented})],
        }
        for role in RoleEnum:
            self.login(role)
            html = self.html("/dashboard/")
            pending, _ = sections(html)
            reader = Actor(self.ids[role], role.name.lower(), role, "web")
            for card_id, resource in NEW_CARDS.items():
                with self.subTest(role=role.name, card=card_id):
                    card = card_of(html, card_id)
                    if not policy.can(reader, Action.READ, Resource(resource)):
                        self.assertIsNone(card)
                        continue
                    items = [(unescape(href), label, int(count))
                             for href, label, count in CARD_ITEM.findall(card)]
                    self.assertEqual([(href, label, len(ids))
                                      for href, label, ids in expected[card_id]], items)
                    self.assertIsNotNone(card_of(pending, card_id))
        self.login(RoleEnum.ADMINISTRADOR)
        for links in expected.values():
            for href, _, ids in links:
                with self.subTest(link=href):
                    self.assertEqual(ids, self.rows(href))

    def test_cards_with_nothing_pending_sit_in_the_up_to_date_band(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        pending, clear = sections(self.html("/dashboard/"))
        for card_id, text in (("controles-operacionales", "Ningún control operacional está vencido."),
                              ("reclamaciones", "Ninguna reclamación está pendiente de respuesta ni de cierre."),
                              ("mejoras", "Ninguna mejora está pendiente de aprobación ni de revisar su eficacia."),
                              ("riesgos-oportunidades", "Ningún riesgo ni oportunidad requiere atención."),
                              ("no-conformidades-abiertas", "Ninguna abierta.")):
            with self.subTest(card=card_id):
                self.assertIsNone(card_of(pending, card_id))
                self.assertIn(text, card_of(clear, card_id))
        self.complaint()
        pending, clear = sections(self.html("/dashboard/"))
        self.assertIsNotNone(card_of(pending, "reclamaciones"))
        self.assertIsNone(card_of(clear, "reclamaciones"))
        self.assertIsNotNone(card_of(clear, "mejoras"))


class DueEquipmentAndInfrastructureTestCase(PendingCardsTestCase):
    """Equipment and infrastructure cards, and the list filters they link to (S5 of ui-refresh)."""

    def setUp(self) -> None:
        super().setUp()
        for module in ("equipment_routes", "infrastructure_routes"):
            today = patch(f"app.routes.{module}.local_today", return_value=PANEL_TODAY)
            today.start()
            self.addCleanup(today.stop)

    def equipment(self, code: str, *checks: dict, retirado: bool = False) -> int:
        with self.app.app_context():
            item = equipment.equipment.create(db.session, self.who, {
                "codigo": code, "nombre": f"Balanza {code}", "retirado": retirado})
            for values in checks:
                equipment.checks.create(db.session, self.who, {
                    "equipo_id": item.id, "tipo": "calibracion", "realizado_por": "Laboratorio",
                    "referencia": "Patrón C-1", "certificado": "CERT-1",
                    "etiqueta_actualizada": True, "proteccion_intacta": True} | values,
                    today=PANEL_TODAY)
            db.session.commit()
            return item.id

    def element(self, code: str, fecha_proxima: date, retirado: bool = False) -> int:
        with self.app.app_context():
            item = infrastructure.items.create(db.session, self.who, {
                "codigo": code, "nombre": f"Prensa {code}", "tipo": "equipo_proceso",
                "frecuencia": "Cada mes", "fecha_proxima": fecha_proxima, "retirado": retirado})
            db.session.commit()
            return item.id

    def seed_equipment(self) -> dict[str, set[int]]:
        def fit(fecha, proxima):
            return {"fecha": fecha, "resultado": "apto", "fecha_proxima": proxima}
        unfit = {"fecha": PANEL_TODAY - timedelta(days=3), "resultado": "no_apto",
                 "evaluacion_impacto": "Lotes revisados", "acciones": "Reparar"}
        old = PANEL_TODAY - timedelta(days=400)
        apto = self.equipment("E-1", fit(PANEL_TODAY - timedelta(days=10), PANEL_TODAY))
        renewed = self.equipment("E-2", fit(old, PANEL_TODAY - timedelta(days=30)),
                                 fit(PANEL_TODAY - timedelta(days=5), PANEL_TODAY + timedelta(days=360)))
        vencido = self.equipment("E-3", fit(old, PANEL_TODAY - timedelta(days=1)))
        no_apto = self.equipment("E-4", unfit)
        # Two checks on one day: the later one decides, as ``latest`` reads them.
        same_day = self.equipment("E-5", fit(PANEL_TODAY - timedelta(days=3), PANEL_TODAY + timedelta(days=30)),
                                  unfit)
        sin_comprobar = self.equipment("E-6")
        retirado = self.equipment("E-7", fit(old, PANEL_TODAY - timedelta(days=1)), retirado=True)
        return {"apto": {apto, renewed}, "vencido": {vencido}, "no_apto": {no_apto, same_day},
                "sin_comprobar": {sin_comprobar}, "retirado": {retirado}}

    def test_the_equipment_list_filters_by_the_state_it_shows(self) -> None:
        expected = self.seed_equipment()
        self.login(RoleEnum.ADMINISTRADOR)
        with self.app.app_context():
            for state, ids in expected.items():
                for item_id in ids:
                    item = db.session.get(EquipoMedicion, item_id)
                    self.assertEqual(state, equipment.status(db.session, item, today=PANEL_TODAY))
        for state, ids in expected.items():
            with self.subTest(state=state):
                self.assertEqual(ids, self.rows(f"/equipos/?estado={state}"))
        self.assertEqual(set().union(*expected.values()), self.rows("/equipos/?estado=otro"))

    def test_the_infrastructure_list_filters_overdue_maintenance(self) -> None:
        late = self.element("I-1", PANEL_TODAY - timedelta(days=1))
        due_today = self.element("I-2", PANEL_TODAY)
        retired = self.element("I-3", PANEL_TODAY - timedelta(days=9), retirado=True)
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual({late}, self.rows("/infraestructura/?vencida=1"))
        self.assertEqual({due_today, retired}, self.rows("/infraestructura/?vencida=0"))
        self.assertEqual({late, due_today, retired}, self.rows("/infraestructura/?vencida=x"))

    def test_the_cards_link_what_is_due_to_the_filtered_lists(self) -> None:
        states = self.seed_equipment()
        late = self.element("I-1", PANEL_TODAY - timedelta(days=1))
        self.element("I-2", PANEL_TODAY + timedelta(days=3))
        expected = {
            "equipos": [
                ("/equipos/?estado=vencido", "Equipos con la comprobación vencida", states["vencido"]),
                ("/equipos/?estado=no_apto", "Equipos no aptos", states["no_apto"]),
                ("/equipos/?estado=sin_comprobar", "Equipos sin comprobar", states["sin_comprobar"])],
            "infraestructura": [
                ("/infraestructura/?vencida=1", "Elementos con el mantenimiento vencido", {late})],
        }
        resources = {"equipos": "measuring_equipment", "infraestructura": "infrastructure"}
        for role in RoleEnum:
            self.login(role)
            html = self.html("/dashboard/")
            reader = Actor(self.ids[role], role.name.lower(), role, "web")
            for card_id, resource in resources.items():
                with self.subTest(role=role.name, card=card_id):
                    card = card_of(html, card_id)
                    if not policy.can(reader, Action.READ, Resource(resource)):
                        self.assertIsNone(card)
                        continue
                    items = [(unescape(href), label, int(count))
                             for href, label, count in CARD_ITEM.findall(card)]
                    self.assertEqual([(href, label, len(ids))
                                      for href, label, ids in expected[card_id]], items)
                    self.assertIsNotNone(card_of(sections(html)[0], card_id))
        self.login(RoleEnum.ADMINISTRADOR)
        for links in expected.values():
            for href, _, ids in links:
                with self.subTest(link=href):
                    self.assertEqual(ids, self.rows(href))

    def test_nothing_due_leaves_both_cards_in_the_up_to_date_band(self) -> None:
        self.equipment("E-1", {"fecha": PANEL_TODAY, "resultado": "apto",
                               "fecha_proxima": PANEL_TODAY + timedelta(days=30)})
        self.element("I-1", PANEL_TODAY)
        self.login(RoleEnum.ADMINISTRADOR)
        pending, clear = sections(self.html("/dashboard/"))
        for card_id, text in (("equipos", "Todos los equipos en uso están comprobados y aptos."),
                              ("infraestructura", "Ningún elemento tiene el mantenimiento vencido.")):
            with self.subTest(card=card_id):
                self.assertIsNone(card_of(pending, card_id))
                self.assertIn(text, card_of(clear, card_id))
