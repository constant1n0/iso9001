"""S3/S4: one period analysis beside existing review and monthly outputs."""
from copy import deepcopy
from datetime import date
from unittest.mock import patch

from flask import render_template

from mcp_support import survey_values
from test_audit_screens import ADMIN, AUDITOR, SYSTEM
from test_management_review_screens import BASE, ROUTES, TODAY, ReviewScreensBase

from app.extensions import db
from app.services import management_reviews as mr, reclamaciones, satisfaction, satisfaction_targets
from app.services.satisfaction_analysis import analyse
from app.utils import reports

START, END = date(2026, 6, 1), date(2026, 6, 30)
TITLE = 'Análisis de satisfacción del cliente'
EXPECTED = dict(encuestas=2, media_encuestas=8.0, recibidas=4, abiertas=2,
                cerradas=1, canceladas=1, respuestas=2, plazo_respuesta=2.0)


class SatisfactionReportingTestCase(ReviewScreensBase):
    def survey(self, day, score, customer='A'):
        with self.app.app_context():
            values = survey_values(customer)
            db.session.commit()
            satisfaction.create(db.session, SYSTEM, values | {
                'fecha_encuesta': day, 'puntuacion': score})
            db.session.commit()

    def seed_analysis(self):
        for day, score, customer in ((date(2026, 5, 31), 1, 'A'), (START, 6, 'A'),
                                     (END, 10, 'B'), (date(2026, 7, 1), 1, 'B')):
            self.survey(day, score, customer)
        with self.app.app_context():
            cid = survey_values('A')['cliente_id']
            db.session.commit()
            for received, response, state in (
                    (date(2026, 5, 31), START, 'respondida'),
                    (START, date(2026, 6, 4), 'cerrada'),
                    (END, date(2026, 7, 2), 'respondida'),
                    (END, None, 'recibida'), (START, None, 'cancelada')):
                row = reclamaciones.create(db.session, SYSTEM, {
                    'cliente_id': cid, 'descripcion': 'Delay', 'fecha_recepcion': received},
                    today=TODAY)
                if response:
                    reclamaciones.respond(db.session, SYSTEM, row.id, 'Done', today=response)
                if state == 'cerrada':
                    reclamaciones.close(db.session, SYSTEM, row.id, today=TODAY)
                if state == 'cancelada':
                    reclamaciones.cancel(db.session, SYSTEM, row.id, 'Duplicate')
            for indicator, value, direction in (
                    ('media_encuestas', 8, 'minimo'), ('numero_reclamaciones', 3, 'maximo'),
                    ('plazo_respuesta', 2, 'maximo')):
                satisfaction_targets.create(db.session, SYSTEM, {
                    'periodo_desde': date(2026, 1, 1), 'periodo_hasta': date(2026, 12, 31),
                    'indicador': indicator, 'valor_objetivo': value, 'sentido': direction})
            db.session.commit()

    def period_review(self):
        return self.review([self.ana], periodo_desde=START, periodo_hasta=END)

    def preview(self, rid):
        with self.app.app_context():
            review = mr.reviews.get(db.session, SYSTEM, rid)
            return deepcopy(mr.preview(db.session, SYSTEM, review, today=TODAY))

    def test_review_period_hand_computed_metrics_and_http_minutes(self):
        self.seed_analysis()
        rid = self.period_review()
        before = self.audit_rows()
        result = self.preview(rid)['analisis_satisfaccion']
        self.assertEqual(EXPECTED, result['totales'])
        self.assertEqual(('2026-06-01', '2026-06-30'),
                         (result['periodo_desde'], result['periodo_hasta']))
        self.assertEqual([('A', 6.0, 4, 2.0), ('B', 10.0, 0, None)], [
            (c['cliente'], c['metricas']['media_encuestas'], c['metricas']['recibidas'],
             c['metricas']['plazo_respuesta']) for c in result['clientes']])
        self.assertEqual({'media_encuestas': 'cumplida', 'numero_reclamaciones': 'no cumplida',
                          'plazo_respuesta': 'cumplida'},
                         {m['indicador']: m['resultado'] for m in result['metas']})
        with self.app.app_context():
            self.assertEqual(analyse(db.session, SYSTEM, START, END), {
                k: v for k, v in result.items() if k not in ('numero_clientes', 'numero_metas')})
        for role in (ADMIN, AUDITOR):
            self.login(role)
            html = self.inputs(rid)
            self.assertIn(TITLE, html)
            self.assertEqual('4', self.figure(html, 'Reclamaciones recibidas'))
            self.assertEqual('2', self.figure(html, 'Plazo medio de respuesta (días)'))
            self.assertIn('no cumplida', html)
            pdf = self.pdf_html(f'{BASE}/{rid}/pdf', ROUTES)
            self.assertIn(TITLE, pdf)
            self.assertEqual('4', self.pdf_fields(pdf)['Reclamaciones recibidas'])
            self.assertIn('no cumplida', pdf)
        self.assertEqual(before, self.audit_rows())

    def test_monthly_html_and_pdf_use_the_month_not_the_review_or_generation_date(self):
        self.seed_analysis()
        before = self.audit_rows()
        with self.app.app_context():
            html = reports.render_monthly_report_html(END, today=TODAY)
            self.assertIn(TITLE, html)
            self.assertIn('<tr><th>Reclamaciones recibidas</th><td>4</td></tr>', html)
            self.assertIn('<tr><th>Plazo medio de respuesta (días)</th><td>2</td></tr>', html)
            self.assertIn('no cumplida', html)
            self.assertIn('<td>B</td>', html)
            rendered = []

            def capture(template, **context):
                self.assertEqual(EXPECTED, context['analisis_satisfaccion']['totales'])
                rendered.append(render_template(template, **context))
                return b'%PDF-test'

            with patch.object(reports, 'render_pdf', side_effect=capture):
                self.assertEqual(b'%PDF-test', reports.generar_reporte_pdf(END, today=TODAY))
            self.assertEqual([html], rendered)
        self.assertEqual(before, self.audit_rows())

    def test_empty_period_means_sin_datos_in_review_minutes_and_monthly_report(self):
        self.seed_analysis()
        rid = self.review([self.ana], periodo_desde=date(2026, 2, 1),
                          periodo_hasta=date(2026, 2, 28))
        result = self.preview(rid)['analisis_satisfaccion']
        self.assertEqual((0, None, 0, 0, 0, 0, 0, None), tuple(result['totales'].values()))
        self.assertTrue(all(m['resultado'] == 'sin datos' and m['valor_real'] is None
                            for m in result['metas']))
        self.login()
        page = self.inputs(rid)
        self.assertEqual('sin datos', self.figure(page, 'Media de encuestas'))
        self.assertEqual('sin datos', self.figure(page, 'Plazo medio de respuesta (días)'))
        self.assertNotIn('no cumplida', page)
        minutes = self.pdf_html(f'{BASE}/{rid}/pdf', ROUTES)
        with self.app.app_context():
            monthly = reports.render_monthly_report_html(date(2026, 2, 28), today=TODAY)
        for html in (minutes, monthly):
            self.assertIn(TITLE, html)
            self.assertIn('<tr><th>Media de encuestas</th><td>sin datos</td></tr>', html)
            self.assertIn('<tr><th>Plazo medio de respuesta (días)</th><td>sin datos</td></tr>', html)
            self.assertNotIn('no cumplida', html)

    def test_hold_freezes_analysis_and_closed_and_older_reviews_never_backfill(self):
        self.seed_analysis()
        rid = self.period_review()
        expected = self.preview(rid)
        self.advance(rid, 'hold')
        self.survey(START, 2)
        with self.app.app_context():
            for target in satisfaction_targets.list_(db.session, SYSTEM):
                satisfaction_targets.update(db.session, SYSTEM, target.id, {'retirada': True})
            for complaint in reclamaciones.list_(db.session, SYSTEM):
                if complaint.estado.name == 'recibida':
                    reclamaciones.respond(db.session, SYSTEM, complaint.id, 'Late response',
                                          today=TODAY)
            db.session.commit()
        self.assertEqual(expected, self.preview(rid))
        self.advance(rid, 'close')
        self.assertEqual(expected, self.preview(rid))
        old = {k: v for k, v in expected.items() if k != 'analisis_satisfaccion'}
        old_rid = self.held_with(old)
        self.assertEqual(old, self.preview(old_rid))
        self.login()
        self.assertEqual('8', self.figure(self.inputs(rid), 'Media de encuestas'))
        self.assertNotIn(TITLE, self.inputs(old_rid))
        self.assertNotIn(TITLE, self.pdf_html(f'{BASE}/{old_rid}/pdf', ROUTES))
        self.advance(old_rid, 'close')
        self.assertEqual(old, self.preview(old_rid))
        self.assertNotIn(TITLE, self.inputs(old_rid))

    def test_review_lists_are_bounded_but_totals_and_monthly_lists_are_not(self):
        for i in range(mr.LIST_LIMIT + 1):
            self.survey(START, 8, f'Customer {i:02d} ' + 'x' * 150)
            with self.app.app_context():
                satisfaction_targets.create(db.session, SYSTEM, {
                    'periodo_desde': START, 'periodo_hasta': END, 'indicador': 'media_encuestas',
                    'valor_objetivo': 8, 'sentido': 'minimo'})
                db.session.commit()
        result = self.preview(self.period_review())['analisis_satisfaccion']
        self.assertEqual(11, result['totales']['encuestas'])
        self.assertEqual((11, 11), (result['numero_clientes'], result['numero_metas']))
        self.assertEqual((10, 10), (len(result['clientes']), len(result['metas'])))
        self.assertEqual(mr.SHORT_TEXT, len(result['clientes'][0]['cliente']))
        self.login()
        self.assertIn('Se muestran los 10 primeros por nombre de 11.',
                      self.inputs(self.period_review()))
        with self.app.app_context():
            html = reports.render_monthly_report_html(END, today=TODAY)
        self.assertIn('Customer 10', html)
        self.assertEqual(11, html.count('<td>cumplida</td>'))

    def test_previous_review_inputs_and_monthly_sections_remain_unchanged(self):
        self.seed_analysis()
        self.nonconformity(START)
        rid = self.period_review()
        inputs = self.preview(rid)
        self.assertEqual({'encuestas': 2, 'media': 8.0}, inputs['satisfaccion'])
        self.assertEqual({'periodo', 'fecha_corte', 'acciones_previas', 'contexto', 'satisfaccion',
            'objetivos', 'indicadores', 'no_conformidades', 'auditorias', 'mejoras',
            'capacitaciones', 'proveedores', 'conformidad', 'eficacia_riesgos', 'cambios'},
            inputs.keys() - {'analisis_satisfaccion'})
        self.assertEqual(1, inputs['no_conformidades']['abiertas_en_periodo'])
        self.login()
        html = self.inputs(rid)
        self.assertEqual('2', self.figure(html, 'Encuestas en el periodo'))
        self.assertEqual('8', self.figure(html, 'Puntuación media'))
        self.assertEqual('1', self.figure(html, 'Detectadas en el periodo'))
        with self.app.app_context():
            monthly = reports.render_monthly_report_html(END, today=TODAY)
        for title in ('No conformidades por estado', 'Acciones correctivas verificadas',
                      'Auditorías internas', 'Hallazgos de auditoría por tipo',
                      'Objetivos de calidad', 'Conformidad de productos y servicios', 'Alcance'):
            self.assertIn(f'<h2>{title}</h2>', monthly)
        self.assertIn('<span class="kpi__label">Satisfacción media</span>'
                      '<span class="kpi__value">8.0</span>', monthly)
        self.assertIn('<tr><th>Abierta</th><td>1</td></tr>', monthly)
        self.assertIn('<tr><th>Liberadas sin concesión</th><td>0</td></tr>', monthly)
