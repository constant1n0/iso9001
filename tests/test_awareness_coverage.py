"""Awareness coverage: closed attendance, calendar age and read-only screens."""
from datetime import date, timedelta
from html.parser import HTMLParser
from unittest.mock import patch

from register_routes import RegisterRoutesBase
from test_nonconformity_service import ServiceBase
from test_communication_independent import hashes

from app.extensions import db
from app.models import AwarenessResult, RoleEnum
from app.services import awareness, people
from app.services.actor import Actor
from app.services.errors import PermissionDenied

TODAY = date(2026, 11, 30)
ADMIN = Actor(None, 'coverage test', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")


def add_person(name, **values):
    person = people.create(db.session, ADMIN, dict(nombre=name) | values)
    db.session.commit()
    return person.id


def add_session(person_id, when=TODAY, result='comprende', closed=True):
    outcome = dict(result=result, method='pregunta',
                   reinforcement_action='Repeat exercise' if result == 'requiere_refuerzo' else None)
    row = awareness.create(db.session, ADMIN, dict(
        fecha=when, presenter_id=person_id, topic_a=True, attendee_ids=[person_id],
        evidence='Minutes', results={str(person_id): outcome}))
    if closed:
        awareness.close(db.session, ADMIN, row.id)
    db.session.commit()
    return row.id


class CoverageServiceTestCase(ServiceBase):
    def setUp(self):
        super().setUp()
        self.person_id = add_person('Coverage Person')

    def coverage(self, **filters):
        before = hashes()
        rows = awareness.coverage(db.session, ADMIN, today=TODAY, **filters)
        self.assertEqual(before, hashes(), 'Coverage reads must not change records or audit counts')
        return rows

    def assert_status(self, status, reason, session_id=None, result=None, **filters):
        (row,) = self.coverage(**filters)
        self.assertEqual(self.person_id, row.person.id)
        self.assertEqual((status, reason), (row.status, row.reason))
        self.assertEqual(session_id, row.latest_session.id if row.latest_session else None)
        self.assertEqual(result, row.result.name if row.result else None)
        return row

    def test_no_closed_session_is_pending_without_result_or_link(self):
        self.assert_status('pendiente', 'sin_sesion')

    def test_latest_reinforcement_is_pending_even_when_recent(self):
        add_session(self.person_id, TODAY - timedelta(days=1))
        latest = add_session(self.person_id, result='requiere_refuerzo')
        self.assert_status('pendiente', 'requiere_refuerzo', latest, 'requiere_refuerzo')

    def test_older_than_default_period_is_pending(self):
        latest = add_session(self.person_id, date(2025, 11, 29))
        row = self.assert_status('pendiente', 'antiguedad', latest, 'comprende')
        self.assertEqual(date(2025, 11, 29), row.latest_session.fecha)

    def test_calendar_boundary_is_inclusive_and_newer_sessions_are_current(self):
        for when in (date(2025, 11, 30), date(2025, 12, 1)):
            with self.subTest(when=when):
                latest = add_session(self.person_id, when)
                self.assert_status('al_dia', None, latest, 'comprende')

    def test_period_override_clamps_the_day_at_month_end(self):
        latest = add_session(self.person_id, date(2026, 2, 28))
        self.assert_status('al_dia', None, latest, 'comprende', period_months=9)
        self.assert_status('pendiente', 'antiguedad', latest, 'comprende', period_months=8)
        older_person = add_person('Older Person')
        add_session(older_person, date(2026, 2, 27))
        self.assertEqual([older_person], [row.person.id for row in self.coverage(
            period_months=9, reason='antiguedad')])

    def test_leap_day_boundary_is_clamped_to_february_28(self):
        latest = add_session(self.person_id, date(2023, 2, 28))
        (row,) = awareness.coverage(db.session, ADMIN, today=date(2024, 2, 29))
        self.assertEqual(('al_dia', None, latest), (row.status, row.reason, row.latest_session.id))

    def test_inactive_people_are_excluded_even_with_closed_attendance(self):
        add_session(self.person_id)
        people.update(db.session, ADMIN, self.person_id, {'activo': False})
        db.session.commit()
        self.assertEqual([], self.coverage())

    def test_drafts_neither_clear_pending_nor_replace_the_latest_closed_result(self):
        add_session(self.person_id, closed=False)
        self.assert_status('pendiente', 'sin_sesion')
        latest = add_session(self.person_id, TODAY - timedelta(days=1), 'requiere_refuerzo')
        add_session(self.person_id, closed=False)
        self.assert_status('pendiente', 'requiere_refuerzo', latest, 'requiere_refuerzo')

    def test_latest_uses_session_date_then_id_and_own_attendance_not_presenting(self):
        add_session(self.person_id, date(2026, 10, 1), 'requiere_refuerzo')
        latest = add_session(self.person_id, date(2026, 10, 1))
        add_session(self.person_id, date(2026, 9, 1), 'requiere_refuerzo')
        self.assert_status('al_dia', None, latest, 'comprende')
        other = add_person('Other Attendee')
        row = awareness.create(db.session, ADMIN, dict(fecha=TODAY, presenter_id=self.person_id,
            topic_a=True, attendee_ids=[other], evidence='Minutes',
            results={str(other): dict(result='comprende', method='pregunta')}))
        awareness.close(db.session, ADMIN, row.id)
        db.session.commit()
        self.assertEqual(latest, next(r for r in self.coverage()
                                     if r.person.id == self.person_id).latest_session.id)

    def test_filters_combine_and_ignore_unknown_values_and_people_order_is_preserved(self):
        current = add_person('A Current')
        add_session(current)
        reinforcement = add_person('B Reinforcement')
        add_session(reinforcement, result='requiere_refuerzo')
        self.assertEqual([current, reinforcement, self.person_id],
                         [r.person.id for r in self.coverage(status='unknown', reason='unknown')])
        self.assertEqual([reinforcement, self.person_id],
                         [r.person.id for r in self.coverage(status='pendiente')])
        self.assertEqual([self.person_id], [r.person.id for r in self.coverage(reason='sin_sesion')])
        self.assertEqual([], self.coverage(status='al_dia', reason='sin_sesion'))

    def test_reads_follow_awareness_policy_for_each_role_and_scope(self):
        for role in RoleEnum:
            actor = Actor(None, 'reader', role, 'web')
            self.assertEqual(1, len(awareness.coverage(db.session, actor, today=TODAY)))
            row, history = awareness.person_status(db.session, actor, self.person_id, today=TODAY)
            self.assertEqual(('pendiente', []), (row.status, history))
        denied = Actor(None, 'token', RoleEnum.ADMINISTRADOR, 'mcp', frozenset({'write'}))
        before = hashes()
        for call in (lambda: awareness.coverage(db.session, denied, today=TODAY),
                     lambda: awareness.person_status(db.session, denied, self.person_id, today=TODAY)):
            with self.assertRaises(PermissionDenied):
                call()
            self.assertEqual(before, hashes())


class TableRows(HTMLParser):
    """Capture coverage table cells only, without depending on navigation copy."""
    def __init__(self, html):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag == 'td':
            self.cell = ''

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag == 'td':
            self.row.append(self.cell.strip())
            self.cell = None
        elif tag == 'tr' and self.row:
            self.rows.append(self.row)
            self.row = None


class CoverageWebTestCase(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        with self.app.app_context():
            self.missing = add_person('No Session')
            self.current = add_person('Current Person')
            self.current_session = add_session(self.current, date(2025, 11, 30))
            self.reinforcement = add_person('Reinforcement Person')
            self.reinforcement_session = add_session(self.reinforcement, result='requiere_refuerzo')
            self.old = add_person('Old Person')
            self.old_session = add_session(self.old, date(2025, 11, 29))
            self.draft = add_session(self.missing, closed=False)
            add_person('Inactive Person', activo=False)
        self.login()
        self.clock = patch('app.routes.awareness_routes.local_today', return_value=TODAY)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def get_coverage(self, query=''):
        with self.app.app_context():
            before = hashes()
        response = self.client.get('/sensibilizacion/estado' + query)
        self.assertEqual(200, response.status_code)
        with self.app.app_context():
            self.assertEqual(before, hashes())
        return response.get_data(as_text=True)

    def test_screen_lists_active_people_latest_closed_links_results_and_all_reasons(self):
        html = self.get_coverage()
        self.assertEqual([
            ['Current Person', '30/11/2025', 'Comprende', 'Al día', '—'],
            ['No Session', '—', '—', 'Pendiente', 'Sin sesión'],
            ['Old Person', '29/11/2025', 'Comprende', 'Pendiente', 'Antigüedad mayor que la periodicidad'],
            ['Reinforcement Person', '30/11/2026', 'Requiere refuerzo', 'Pendiente', 'Requiere refuerzo'],
        ], TableRows(html).rows)
        for person_id, session_id in ((self.current, self.current_session),
                                     (self.old, self.old_session),
                                     (self.reinforcement, self.reinforcement_session)):
            self.assertIn(f'href="/personas/{person_id}"', html)
            self.assertIn(f'href="/sensibilizacion/{session_id}"', html)
        self.assertNotIn('Inactive Person', html)
        self.assertNotIn(f'href="/sensibilizacion/{self.draft}"', html)
        self.assertIn('12 meses', html)
        listing = self.client.get('/sensibilizacion/')
        self.assertEqual(200, listing.status_code)
        self.assertIn('href="/sensibilizacion/estado"', listing.get_data(as_text=True))

    def test_screen_filters_status_and_reason_and_ignores_unknown_values(self):
        for query, names in (
            ('?status=pendiente', ['No Session', 'Old Person', 'Reinforcement Person']),
            ('?status=al_dia', ['Current Person']),
            ('?reason=sin_sesion', ['No Session']),
            ('?reason=requiere_refuerzo', ['Reinforcement Person']),
            ('?status=pendiente&reason=antiguedad', ['Old Person']),
            ('?status=al_dia&reason=sin_sesion', []),
            ('?status=unknown&reason=unknown',
             ['Current Person', 'No Session', 'Old Person', 'Reinforcement Person']),
        ):
            with self.subTest(query=query):
                html = self.get_coverage(query)
                self.assertEqual(names, [row[0] for row in TableRows(html).rows])
        self.assertIn('value="pendiente" selected', self.get_coverage('?status=pendiente'))
        self.assertIn('value="antiguedad" selected', self.get_coverage('?reason=antiguedad'))

    def test_application_setting_override_applies_to_coverage_and_person_page(self):
        self.app.config['AWARENESS_PERIOD_MONTHS'] = 24
        html = self.get_coverage('?status=al_dia')
        self.assertEqual(['Current Person', 'Old Person'], [r[0] for r in TableRows(html).rows])
        self.assertIn('24 meses', html)
        with patch('app.routes.people_routes.local_today', return_value=TODAY):
            response = self.client.get(f'/personas/{self.old}')
        self.assertEqual(200, response.status_code)
        self.assertIn('Al día', response.get_data(as_text=True))

    def test_person_section_shows_status_and_attendance_history_including_labelled_drafts(self):
        with patch('app.routes.people_routes.local_today', return_value=TODAY):
            response = self.client.get(f'/personas/{self.missing}')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn('Pendiente', html)
        self.assertIn('Sin sesión', html)
        self.assertIn('Borrador', html)
        self.assertIn(f'href="/sensibilizacion/{self.draft}"', html)
        with patch('app.routes.people_routes.local_today', return_value=TODAY):
            response = self.client.get(f'/personas/{self.reinforcement}')
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn('Requiere refuerzo', html)
        self.assertIn('Cerrada', html)
        self.assertIn(f'href="/sensibilizacion/{self.reinforcement_session}"', html)

    def test_coverage_requires_login_and_is_readable_by_every_role(self):
        for role in RoleEnum:
            self.login(role)
            self.get_coverage()
        with self.client.session_transaction() as session:
            session.clear()
        response = self.client.get('/sensibilizacion/estado')
        self.assertEqual(302, response.status_code)
        self.assertIn('/login', response.location)
