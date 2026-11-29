"""S3: inclusive cohorts, response-date semantics and target boundaries."""
from datetime import date
from test_nonconformity_service import ServiceBase, actor
from mcp_support import survey_values
from app.extensions import db
from app.services import satisfaction, reclamaciones, satisfaction_targets as targets
from app.services.satisfaction_analysis import analyse

D = date.fromisoformat
START, END = D('2024-03-01'), D('2024-03-31')


class AnalysisBoundaryProbe(ServiceBase):
    def test_hand_computed_cohorts_and_target_boundaries(self):
        def survey(day, score, customer='A'):
            values = survey_values(customer)
            db.session.commit()
            satisfaction.create(db.session, actor(), values | {
                'fecha_encuesta': D(day), 'puntuacion': score})
            db.session.commit()

        def complaint(day, response=None, state=None, customer='A'):
            cid = survey_values(customer)['cliente_id']
            db.session.commit()
            row = reclamaciones.create(db.session, actor(), {
                'cliente_id': cid, 'descripcion': 'Delay', 'fecha_recepcion': D(day)},
                today=D('2024-05-01'))
            if response:
                reclamaciones.respond(db.session, actor(), row.id, 'Done', today=D(response))
            if state == 'closed':
                reclamaciones.close(db.session, actor(), row.id, today=D('2024-04-10'))
            if state == 'cancelled':
                reclamaciones.cancel(db.session, actor(), row.id, 'Duplicate')
            db.session.commit()

        for day, score, customer in [('2024-02-29', 1, 'A'), ('2024-03-01', 3, 'A'),
                ('2024-03-15', 6, 'A'), ('2024-03-31', 9, 'B'), ('2024-04-01', 10, 'B')]:
            survey(day, score, customer)
        complaint('2024-02-28', '2024-03-01')
        complaint('2024-03-01', '2024-03-05', 'closed')
        complaint('2024-03-31', '2024-04-02', customer='B')
        complaint('2024-03-31')
        complaint('2024-03-10', state='cancelled')
        complaint('2024-04-01', '2024-04-02')
        base = dict(periodo_desde=START, periodo_hasta=END,
                    indicador='media_encuestas', valor_objetivo=6, sentido='minimo')
        equal = []
        for indicator, value in [('media_encuestas', 6), ('numero_reclamaciones', 4),
                                 ('plazo_respuesta', 3)]:
            for direction in ('minimo', 'maximo'):
                equal.append(targets.create(db.session, actor(), base | {
                    'indicador': indicator, 'valor_objetivo': value, 'sentido': direction}).id)
        for changes in [{'valor_objetivo': 7}, {'valor_objetivo': 5, 'sentido': 'maximo'},
                        {'retirada': True}, {'periodo_desde': D('2024-03-02')}]:
            targets.create(db.session, actor(), base | changes)
        db.session.commit()
        before = len(self.audit_rows())
        result = analyse(db.session, actor(), START, END)
        self.assertEqual(dict(encuestas=3, media_encuestas=6.0, recibidas=4, abiertas=2,
            cerradas=1, canceladas=1, respuestas=2, plazo_respuesta=3.0), result['totales'])
        self.assertEqual([('A', 2, 4.5, 3, 1, 2, 3.0), ('B', 1, 9.0, 1, 1, 0, None)],
            [(c['cliente'], *(c['metricas'][k] for k in ['encuestas', 'media_encuestas',
                'recibidas', 'abiertas', 'respuestas', 'plazo_respuesta']))
             for c in result['clientes']])
        self.assertEqual(8, len(result['metas']))
        for target in result['metas']:
            self.assertEqual('cumplida' if target['id'] in equal else 'no cumplida',
                             target['resultado'])
        empty = analyse(db.session, actor(), D('2024-03-02'), D('2024-03-02'))
        self.assertTrue(empty['metas'])
        self.assertTrue(all(m['resultado'] == 'sin datos' and m['valor_real'] is None
                            for m in empty['metas']))
        self.assertEqual(before, len(self.audit_rows()))
