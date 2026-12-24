"""S5: independently pinned calendar boundaries through service and HTTP."""
import re
from datetime import date, timedelta
from unittest.mock import patch
from register_routes import RegisterRoutesBase
from app.extensions import db
from app.models import RoleEnum
from app.services import awareness, people
from app.services.actor import Actor

ACTOR = Actor(None, 'boundary probe', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")


class BoundaryProbe(RegisterRoutesBase):
    def test_calendar_cutoffs_in_both_adapters(self):
        self.login()
        cases = (
            (date(2026, 11, 30), 12, date(2025, 11, 30)),
            (date(2026, 11, 30), 9, date(2026, 2, 28)),
            (date(2026, 11, 30), 6, date(2026, 5, 30)),
            (date(2026, 8, 31), 6, date(2026, 2, 28)),
            (date(2024, 8, 31), 6, date(2024, 2, 29)),
            (date(2026, 3, 31), 1, date(2026, 2, 28)),
            (date(2024, 3, 31), 1, date(2024, 2, 29)),
            (date(2024, 2, 29), 12, date(2023, 2, 28)),
        )
        for i, (today, months, cutoff) in enumerate(cases):
            self.app.config['AWARENESS_PERIOD_MONTHS'] = months
            for delta in (-1, 0, 1):
                name = f'Boundary {i} {delta}'
                when = cutoff + timedelta(days=delta)
                expected = 'pendiente' if delta < 0 else 'al_dia'
                reason = 'antiguedad' if delta < 0 else None
                label = 'Pendiente' if delta < 0 else 'Al día'
                with self.subTest(today=today, months=months, when=when):
                    with self.app.app_context():
                        p = people.create(db.session, ACTOR, {'nombre': name})
                        pid = p.id
                        s = awareness.create(db.session, ACTOR, dict(
                            fecha=when, presenter_id=pid, attendee_ids=[pid],
                            topic_a=True, evidence='Attendance record',
                            results={str(pid): dict(result='comprende', method='pregunta')}))
                        awareness.close(db.session, ACTOR, s.id)
                        sid = s.id
                        db.session.commit()
                        rows = awareness.coverage(db.session, ACTOR, today=today,
                                                  period_months=months)
                        r = next(r for r in rows if r.person.id == pid)
                        self.assertEqual((sid, expected, reason),
                                         (r.latest_session.id, r.status, r.reason))
                    with patch('app.routes.awareness_routes.local_today', return_value=today):
                        response = self.client.get('/sensibilizacion/estado')
                    self.assertEqual(200, response.status_code)
                    html = response.get_data(as_text=True)
                    row = next(r for r in re.findall(r'<tr>(.*?)</tr>', html, re.S)
                               if f'>{name}</a>' in r)
                    self.assertIn(label, row)
                    self.assertIn('Antigüedad mayor que la periodicidad' if delta < 0
                                  else '—', row)
                    with patch('app.routes.people_routes.local_today', return_value=today):
                        response = self.client.get(f'/personas/{pid}')
                    self.assertEqual(200, response.status_code)
                    section = response.get_data(as_text=True).split(
                        '<section aria-labelledby="sensibilizacion">', 1)[1]
                    self.assertIn(label, section)
                    self.assertIn(f'href="/sensibilizacion/{sid}"', section)
