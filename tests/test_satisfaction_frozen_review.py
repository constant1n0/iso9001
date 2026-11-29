"""S3/S4: snapshots keep targets and figures; legacy snapshots stay legacy."""
from copy import deepcopy
from datetime import date
from mcp_support import survey_values
from test_audit_screens import SYSTEM
from test_management_review_screens import ReviewScreensBase, BASE, ROUTES, TODAY
from app.extensions import db
from app.services import management_reviews as mr, satisfaction, satisfaction_targets as targets

START, END = date(2026, 6, 1), date(2026, 6, 30)
TITLE = 'Análisis de satisfacción del cliente'


class FrozenSatisfactionProbe(ReviewScreensBase):
    def survey(self, score):
        with self.app.app_context():
            values = survey_values('Snapshot customer')
            db.session.commit()
            satisfaction.create(db.session, SYSTEM, values | {
                'fecha_encuesta': START, 'puntuacion': score})
            db.session.commit()

    def preview(self, rid):
        with self.app.app_context():
            review = mr.reviews.get(db.session, SYSTEM, rid)
            return deepcopy(mr.preview(db.session, SYSTEM, review, today=TODAY))

    def test_live_changes_do_not_rewrite_held_closed_or_legacy_inputs(self):
        self.survey(8)
        with self.app.app_context():
            target = targets.create(db.session, SYSTEM, dict(periodo_desde=START,
                periodo_hasta=END, indicador='media_encuestas', valor_objetivo=8,
                sentido='minimo'))
            target_id = target.id
            db.session.commit()
        rid = self.review([self.ana], periodo_desde=START, periodo_hasta=END)
        frozen = self.preview(rid)
        self.assertEqual('cumplida', frozen['analisis_satisfaccion']['metas'][0]['resultado'])
        self.advance(rid, 'hold')
        self.survey(1)
        with self.app.app_context():
            targets.update(db.session, SYSTEM, target_id, {'retirada': True})
            db.session.commit()
        fresh = self.review([self.ana], periodo_desde=START, periodo_hasta=END)
        current = self.preview(fresh)['analisis_satisfaccion']
        self.assertEqual(4.5, current['totales']['media_encuestas'])
        self.assertEqual([], current['metas'])
        self.login()
        for steps in ((), ('close',)):
            self.advance(rid, *steps)
            self.assertEqual(frozen, self.preview(rid))
            self.assertEqual('8', self.figure(self.inputs(rid), 'Media de encuestas'))
            pdf = self.pdf_html(f'{BASE}/{rid}/pdf', ROUTES)
            self.assertEqual('8', self.pdf_fields(pdf)['Media de encuestas'])
            self.assertIn('<td>cumplida</td>', pdf)
        legacy = {k: v for k, v in frozen.items() if k != 'analisis_satisfaccion'}
        old = self.held_with(legacy)
        for steps in ((), ('close',)):
            self.advance(old, *steps)
            self.assertEqual(legacy, self.preview(old))
            self.assertNotIn(TITLE, self.inputs(old))
            self.assertNotIn(TITLE, self.pdf_html(f'{BASE}/{old}/pdf', ROUTES))
