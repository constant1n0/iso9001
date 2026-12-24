"""Rendered delete forms of the strict-form route families carry and enforce the reason.

The test client adds ``motivo`` by itself, so these tests switch that off and
post exactly what the rendered form would submit (D8, T5b).
"""
from html.parser import HTMLParser

from register_routes import RegisterRoutesBase
from test_awareness import VALID, seed_people, ADMIN as AWARENESS_ADMIN
from test_design_screens import FORM as DESIGN_FORM
from test_production_screens import FORM as PRODUCTION_FORM
from test_product_release import ReleaseCase, CHECK
from app.extensions import db
from app.models import (AuditLog, DesignProject, DesignStage, ProductionOrder, ProductRelease,
                        ReleaseVerification, AwarenessSession, RoleEnum)
from app.services import awareness, people, process_operations

REASON = 'Registro duplicado'


class _Forms(HTMLParser):
    """POST forms with the attributes of every named input."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self._current: dict | None = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form' and attrs.get('method', 'get').lower() == 'post':
            self._current = {'action': attrs.get('action'), 'inputs': {}}
            self.forms.append(self._current)
        elif tag == 'input' and self._current is not None and attrs.get('name'):
            self._current['inputs'][attrs['name']] = attrs

    def handle_endtag(self, tag):
        if tag == 'form':
            self._current = None


class ReasonFormChecks:
    """Mixin: render a page, parse its delete form and post it without the client's help."""

    def deletes(self):
        with self.app.app_context():
            return [(r.entity_type, r.entity_id, r.motivo)
                    for r in AuditLog.query.filter_by(action='delete').order_by(AuditLog.id)]

    def exists(self, model, pk):
        with self.app.app_context():
            return db.session.get(model, pk) is not None

    def check_form(self, page, suffix, model, pk):
        self.client.auto_reason = False
        html = self.client.get(page).get_data(as_text=True)
        parser = _Forms()
        parser.feed(html)
        forms = [f for f in parser.forms if f['action'].endswith(suffix)]
        self.assertEqual(1, len(forms), f'{page}: {[f["action"] for f in parser.forms]}')
        form = forms[0]
        motivo = form['inputs'].get('motivo')
        self.assertIsNotNone(motivo, 'the delete form has no motivo input')
        self.assertIn('required', motivo)
        self.assertEqual('500', motivo.get('maxlength'))
        fields = {k: v.get('value', '') for k, v in form['inputs'].items() if k not in ('csrf_token', 'motivo')}
        before = self.deletes()
        for label, data in (('missing', fields), ('blank', fields | {'motivo': '   '})):
            self.client.post(form['action'], data=data)
            self.assertTrue(self.exists(model, pk), label)
            self.assertEqual(before, self.deletes(), label)
        self.client.post(form['action'], data=fields | {'motivo': REASON})
        self.assertFalse(self.exists(model, pk))
        new = [row for row in self.deletes() if row not in before]
        # Cascaded children are audited too, each with the same reason.
        self.assertIn((model.__tablename__, pk, REASON), new)
        self.assertEqual({REASON}, {motivo for _, _, motivo in new})


class RegisterReasonForms(ReasonFormChecks, RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)

    def test_awareness_session(self):
        with self.app.app_context():
            seed_people()
            awareness.create(db.session, AWARENESS_ADMIN, VALID)
            db.session.commit()
        self.check_form('/sensibilizacion/1', '/sensibilizacion/1/eliminar', AwarenessSession, 1)

    def _design_project(self):
        with self.app.app_context():
            people.create(db.session, AWARENESS_ADMIN, {'nombre': 'Owner'})
            db.session.commit()
        self.assertEqual(302, self.client.post('/diseno/nuevo', data=DESIGN_FORM).status_code)

    def test_design_stage(self):
        self._design_project()
        self.client.post('/diseno/1/etapas/nueva',
                         data=dict(name='P', owner_id='1', planned_date='2026-12-01'))
        self.check_form('/diseno/1', '/etapas/1/eliminar', DesignStage, 1)

    def test_design_project(self):
        self._design_project()
        self.check_form('/diseno/1', '/diseno/1/eliminar', DesignProject, 1)

    def test_production_order(self):
        with self.app.app_context():
            people.create(db.session, AWARENESS_ADMIN, {'nombre': 'Owner'})
            process_operations.create(db.session, AWARENESS_ADMIN, {'proceso': 'S'})
            db.session.commit()
        self.assertEqual(302, self.client.post('/produccion/nuevo', data=PRODUCTION_FORM).status_code)
        self.check_form('/produccion/1', '/produccion/1/eliminar', ProductionOrder, 1)


class ReleaseReasonForms(ReasonFormChecks, ReleaseCase):
    def setUp(self):
        super().setUp()
        self.login(RoleEnum.ADMINISTRADOR)
        from flask import g
        g.pop('_login_user', None)

    def test_release_verification(self):
        row = self.release()
        self.verification(row)
        self.check_form(f'/liberacion/{row.id}', '/verificaciones/1/eliminar',
                        ReleaseVerification, 1)

    def test_release(self):
        row = self.release()
        self.check_form(f'/liberacion/{row.id}', f'/liberacion/{row.id}/eliminar',
                        ProductRelease, row.id)


if __name__ == '__main__':
    import unittest
    unittest.main()
