"""Read-only process citations from the existing QMS change register (8.1/6.3)."""

import re
from datetime import date
from unittest.mock import patch

from test_audit_screens import ADMIN
from test_change_screens import ChangeScreensBase, TODAY

from app.extensions import db
from app.models import RoleEnum
from app.services import policy, process_operations, qms_changes


class ProcessChangesTestCase(ChangeScreensBase):
    def test_the_process_lists_only_citing_changes_in_register_order_for_every_role(self):
        process = self.process("Purchasing")
        other = self.process("Sales")
        proposed = self.change("New proposal", procesos=[process, other],
                               fecha_propuesta=date(2026, 10, 5))
        approved = self.approved("Approved plan", procesos=[process])
        implemented = self.implemented("Implemented plan", procesos=[process])
        reviewed = self.implemented("Reviewed plan", procesos=[process])
        cancelled = self.change("Cancelled plan", procesos=[process])
        self.change("Unrelated plan", procesos=[other])
        with self.app.app_context():
            qms_changes.review_effectiveness(db.session, self.web(ADMIN), reviewed,
                                             eficacia="eficaz", fecha=TODAY, today=TODAY)
            qms_changes.cancel(db.session, self.web(ADMIN), cancelled,
                               motivo="No longer needed", today=TODAY)
            db.session.commit()
        expected = [proposed, cancelled, reviewed, implemented, approved]
        labels = {proposed: ("New proposal", "Propuesto"),
                  approved: ("Approved plan", "Aprobado"),
                  implemented: ("Implemented plan", "Implantado"),
                  reviewed: ("Reviewed plan", "Eficacia revisada"),
                  cancelled: ("Cancelled plan", "Cancelado")}
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                register = self.rows(f"/cambios/?proceso_id={process}")
                self.assertEqual(expected, list(register))
                before = self.html("/proceso_operacion/")
                block = self.block(self.html(f"/procesos/{process}"), "cambios-sgc")
                self.assertEqual([str(change) for change in expected],
                                 re.findall(r'href="/cambios/(\d+)"', block))
                for change, (title, state) in labels.items():
                    self.assertIn(f'href="/cambios/{change}">{title}</a>', block)
                    self.assertIn(f'<span class="list__secondary">{state}</span>', block)
                    self.html(f"/cambios/{change}")
                self.assertNotIn("Unrelated plan", block)
                self.assertNotIn("<form", block)
                self.assertEqual(register, self.rows(f"/cambios/?proceso_id={process}"))
                self.assertEqual(before, self.html("/proceso_operacion/"))

    def test_an_uncited_process_keeps_its_fields_empty_sections_and_delete_flow(self):
        process = self.process("Unchanged process", entradas="Confirmed orders",
                               salidas="Accepted output", criterio_calidad="Control plan",
                               criterios_aceptacion="No critical defects")
        self.login(ADMIN)
        page = self.html(f"/procesos/{process}")
        for text in ("Unchanged process", "Confirmed orders", "Accepted output",
                     "Control plan", "No critical defects"):
            self.assertIn(text, page)
        for section in ("relacionados", "objetivos", "riesgos", "oportunidades",
                        "no-conformidades", "controles-operacionales", "condiciones-ambiente"):
            self.assertIn('class="empty"', self.block(page, section))
        self.assertIn('class="empty">Ningún cambio en el SGC cita este proceso.</p>',
                      self.block(page, "cambios-sgc"))
        self.assertIn(f'action="/procesos/{process}/eliminar"', page)
        self.post(f"/procesos/{process}/eliminar", expect="/procesos/")
        self.assertIn(("success", "Proceso eliminado."), self.flashes())
        self.assertEqual(404, self.client.get(f"/procesos/{process}").status_code)

    def test_a_change_citation_hides_delete_and_the_existing_guard_preserves_both_records(self):
        process = self.process("Protected process")
        change = self.change("Existing change", procesos=[process])
        self.login(ADMIN)
        url = f"/procesos/{process}"
        before = self.html("/proceso_operacion/")
        register = self.rows("/cambios/")
        self.assertNotIn(f'action="{url}/eliminar"', self.html(url))
        self.post(f"{url}/eliminar", expect=url)
        self.assertIn(("danger", process_operations.LINKED_TO_CHANGES), self.flashes())
        self.assertEqual(before, self.html("/proceso_operacion/"))
        self.assertEqual(register, self.rows("/cambios/"))
        self.assertIn(f'href="/procesos/{process}">Protected process</a>',
                      self.block(self.html(f"/cambios/{change}"), "procesos"))

    def test_changes_are_not_loaded_or_shown_when_the_read_grant_is_denied(self):
        process = self.process("Readable process")
        self.change("Restricted change", procesos=[process])
        self.login(ADMIN)
        original = policy.can

        def permitted(actor, action, resource):
            if action == "read" and resource == "qms_changes":
                return False
            return original(actor, action, resource)

        with (patch.object(policy, "can", side_effect=permitted),
              patch.object(qms_changes, "changes", wraps=qms_changes.changes) as register):
            page = self.html(f"/procesos/{process}")
            register.list_.assert_not_called()
        self.assertIn("Readable process", page)
        for hidden in ('id="cambios-sgc"', "Restricted change",
                       f'action="/procesos/{process}/eliminar"'):
            self.assertNotIn(hidden, page)
