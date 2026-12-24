"""Audit log screen: access per role, navigation, filters, paging, entry page and read-only."""

from __future__ import annotations

from datetime import datetime, timezone

from register_routes import RegisterRoutesBase

from app.extensions import db
from app.models import AuditLog, RoleEnum

ADMIN, AUDITOR, OPERATIVO = RoleEnum.ADMINISTRADOR, RoleEnum.AUDITOR, RoleEnum.OPERATIVO
ALLOWED = (ADMIN, AUDITOR)
URL = "/registro-auditoria/"


class AuditLogScreenBase(RegisterRoutesBase):
    BASE = URL

    def add(self, entity_type="risks", entity_id=1, action="create", *, user=None, label="Ana",
            before=None, after=None, at=None, channel="web", request_id=None) -> int:
        with self.app.app_context():
            row = AuditLog(
                entity_type=entity_type, entity_id=entity_id, action=action, actor_user_id=user,
                actor_label=label, channel=channel, before=before, after=after, request_id=request_id,
                occurred_at=at or datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc))
            db.session.add(row)
            db.session.commit()
            return row.id

    def page(self, query="", role=ADMIN) -> str:
        self.login(role)
        response = self.client.get(URL + (f"?{query}" if query else ""))
        self.assertEqual(200, response.status_code, query)
        return response.get_data(as_text=True)

    def entry(self, entry_id, role=ADMIN):
        self.login(role)
        return self.client.get(f"{URL}{entry_id}")


class AccessTestCase(AuditLogScreenBase):
    def test_only_administrator_and_auditor_open_the_list_and_the_entry(self):
        entry_id = self.add()
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                listing, entry = self.client.get(URL), self.client.get(f"{URL}{entry_id}")
                if role in ALLOWED:
                    self.assertEqual((200, 200), (listing.status_code, entry.status_code))
                else:
                    self.assertEqual((302, 302), (listing.status_code, entry.status_code))
                    self.assertNotIn("/registro-auditoria", listing.headers["Location"])

    def test_anonymous_is_sent_to_login(self):
        for path in (URL, f"{URL}1"):
            response = self.client.get(path)
            self.assertEqual(302, response.status_code)
            self.assertIn("/login", response.headers["Location"])

    def test_navigation_item_is_shown_only_to_allowed_roles(self):
        for role in RoleEnum:
            with self.subTest(role=role.name):
                self.login(role)
                response = self.client.get("/perfil/")  # any page that renders the menu
                self.assertEqual(200, response.status_code)
                html = response.get_data(as_text=True)
                self.assertEqual(role in ALLOWED, 'href="/registro-auditoria/"' in html)

    def test_the_screen_offers_no_write_route(self):
        entry_id = self.add()
        self.login(ADMIN)
        for path in (URL, f"{URL}{entry_id}"):
            for method in ("post", "put", "patch", "delete"):
                with self.subTest(path=path, method=method):
                    self.assertEqual(405, getattr(self.client, method)(path).status_code)
        self.assertEqual(1, self.count(AuditLog))
        with self.app.app_context():
            rules = [r for r in self.app.url_map.iter_rules() if r.endpoint.startswith("audit_log.")]
            self.assertTrue(rules)
            self.assertTrue(all(r.methods <= {"GET", "HEAD", "OPTIONS"} for r in rules))


class ListTestCase(AuditLogScreenBase):
    def test_lists_newest_first_with_label_actor_and_local_time(self):
        self.add(entity_id=11, label="Older", at=datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc))
        self.add(entity_id=22, label="Newer", at=datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc))
        html = self.page()
        self.assertLess(html.index("Newer"), html.index("Older"))
        self.assertIn("01/07/2026 10:00:00", html)  # Europe/Madrid, UTC+2 in July

    def test_each_filter_narrows_the_rows(self):
        # Record ids double as markers: the user menu also prints actor labels.
        self.add("risks", 101, "create", user=self.ids[ADMIN])
        self.add("no_conformidades", 102, "update", user=self.ids[AUDITOR], before={"a": 1},
                 after={"a": 2}, at=datetime(2026, 3, 5, 12, tzinfo=timezone.utc))
        self.add("no_conformidades", 103, "delete", user=self.ids[AUDITOR], before={"a": 1},
                 at=datetime(2026, 5, 5, 12, tzinfo=timezone.utc))
        cases = {
            "entity_type=risks": ({101}, {102, 103}),
            "entity_type=no_conformidades&entity_id=103": ({103}, {101, 102}),
            f"actor_user_id={self.ids[AUDITOR]}": ({102, 103}, {101}),
            "action=update": ({102}, {101, 103}),
            "date_from=2026-04-01": ({101, 103}, {102}),
            "date_to=2026-03-05": ({102}, {101, 103}),
            "date_from=2026-03-05&date_to=2026-03-05": ({102}, {101, 103}),
        }
        for query, (present, absent) in cases.items():
            with self.subTest(query=query):
                html = self.page(query)
                for marker in present:
                    self.assertIn(f"<td>{marker}</td>", html)
                for marker in absent:
                    self.assertNotIn(f"<td>{marker}</td>", html)

    def test_bad_filter_values_give_the_list_not_an_error(self):
        self.add(label="Visible")
        for query in ("entity_id=abc", "actor_user_id=-1",
                      "actor_user_id=x", "action=explode", "entity_type=nope", "entity_type=%00",
                      "date_from=not-a-date", "date_to=2026-13-45", "date_from=0001-01-01&date_to=9999-12-31",
                      "page=abc", "page=-5", "page=99999999", "per_page=0", "per_page=zzz",
                      "per_page=100000000"):
            with self.subTest(query=query):
                html = self.page(query)
                if query != "page=99999999":  # beyond the end: an empty page, not an error
                    self.assertIn("Visible", html)

    def test_an_id_no_record_can_have_lists_nothing(self):
        self.add(label="Visible")
        for query in ("entity_id=99999999999999999999999", "entity_id=-1", "entity_id=0"):
            with self.subTest(query=query):
                html = self.page(query)
                self.assertNotIn("Visible", html)

    def test_paging_links_and_page_beyond_the_end(self):
        for n in range(1, 6):
            self.add(entity_id=n, label=f"Row{n}")
        first = self.page("per_page=2")
        self.assertIn("Row5", first)
        self.assertIn("Row4", first)
        self.assertNotIn("Row3", first)
        self.assertIn("Siguiente", first)
        self.assertNotIn("Anterior", first)
        second = self.page("per_page=2&page=2")
        self.assertIn("Row3", second)
        self.assertIn("Anterior", second)
        self.assertIn("Página 2", second)
        beyond = self.page("per_page=2&page=50")
        self.assertNotIn("Row", beyond)

    def test_the_next_page_link_keeps_the_active_filter(self):
        import html
        import re

        for n in range(1, 4):
            self.add("risks", entity_id=n, label=f"Risk{n}")
            self.add("no_conformidades", entity_id=n, label=f"Other{n}")
        first = self.page("entity_type=risks&per_page=2")
        self.assertIn("Risk3", first)
        self.assertNotIn("Other", first)
        link = re.search(r'href="([^"]+)"[^>]*>Siguiente', first)
        self.assertIsNotNone(link)
        second = self.client.get(html.unescape(link.group(1)))
        self.assertEqual(200, second.status_code)
        text = second.get_data(as_text=True)
        self.assertIn("Risk1", text)
        self.assertNotIn("Other", text)
        self.assertIn("Página 2", text)

    def test_api_token_rows_are_hidden_from_the_auditor_everywhere(self):
        self.add("risks", 1, label="PlainRow", user=self.ids[ADMIN])
        self.add("api_tokens", 9, label="TokenOwner", user=self.ids[OPERATIVO])
        admin_html = self.page(role=ADMIN)
        self.assertIn("TokenOwner", admin_html)
        self.assertIn('value="api_tokens"', admin_html)
        auditor_html = self.page(role=AUDITOR)
        self.assertIn("PlainRow", auditor_html)
        self.assertNotIn("TokenOwner", auditor_html)
        self.assertNotIn("api_tokens", auditor_html)
        self.assertIn("1 registros", auditor_html)
        self.assertIn("2 registros", admin_html)
        self.assertNotIn("TokenOwner", self.page("entity_type=api_tokens", role=AUDITOR))
        self.assertNotIn("TokenOwner", self.page(f"actor_user_id={self.ids[OPERATIVO]}", role=AUDITOR))


class EntryTestCase(AuditLogScreenBase):
    def test_update_shows_who_when_channel_and_each_key_before_and_after(self):
        entry_id = self.add(action="update", entity_id=7, label="Bea", user=self.ids[ADMIN], channel="mcp",
                            request_id="req-123", before={"estado": "Abierta", "n": 1},
                            after={"estado": "Cerrada", "n": 2})
        html = self.entry(entry_id).get_data(as_text=True)
        for text in ("Bea", "mcp", "req-123", "01/10/2026 14:00:00", "Abierta", "Cerrada", "estado", "Antes", "Después"):
            self.assertIn(text, html)
        self.assertIn(f'href="/usuarios/{self.ids[ADMIN]}/editar"', html)

    def test_create_and_delete_show_the_whole_snapshot(self):
        created = self.add(action="create", after={"title": "Created title", "level": 3})
        deleted = self.add(action="delete", entity_id=None, before={"title": "Deleted title"})
        page = self.entry(created).get_data(as_text=True)
        self.assertIn("Created title", page)
        self.assertIn("level", page)
        page = self.entry(deleted).get_data(as_text=True)
        self.assertIn("Deleted title", page)
        self.assertIn("—", page)  # the missing record id

    def test_sensitive_keys_never_reach_the_page_even_when_stored(self):
        entry_id = self.add(action="update", before={"password_hash": "HASHBEFORE", "name": "a",
                                                     "nested": {"api_token": "TOKENBEFORE", "keep": 1}},
                            after={"password_hash": "HASHAFTER", "name": "b",
                                   "nested": {"api_token": "TOKENAFTER", "keep": 2}})
        html = self.entry(entry_id).get_data(as_text=True)
        for leaked in ("password_hash", "HASHBEFORE", "HASHAFTER", "api_token", "TOKENBEFORE", "TOKENAFTER"):
            self.assertNotIn(leaked, html)
        self.assertIn("keep", html)

    def test_stored_html_is_escaped(self):
        payload = "<script>alert(1)</script><b>x</b>"
        entry_id = self.add(action="create", label="<i>Eve</i>", after={"title": payload, "list": [payload]},
                            request_id="<img src=x>")
        html = self.entry(entry_id).get_data(as_text=True)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<i>Eve</i>", html)
        self.assertNotIn("<img src=x>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        listing = self.page()
        self.assertNotIn("<i>Eve</i>", listing)
        self.assertIn("&lt;i&gt;Eve&lt;/i&gt;", listing)

    def test_a_none_value_never_fails_the_page_whatever_the_action(self):
        # The service gives text for every key of the shown side, so ``None`` is not
        # reachable through the stored data; the template stays safe if it ever is.
        from unittest.mock import patch

        from app.services.audit_log import Change

        for action in ("create", "delete", "update"):
            with self.subTest(action=action):
                entry_id = self.add(action=action, before={"a": 1}, after={"a": 1})
                with patch("app.services.audit_log.changes", return_value=[Change("a", None, None)]):
                    response = self.entry(entry_id)
                self.assertEqual(200, response.status_code)
                self.assertIn("sin valor", response.get_data(as_text=True))

    def test_api_token_entry_is_a_404_for_the_auditor_only(self):
        entry_id = self.add("api_tokens", 4, after={"prefix": "abc"})
        self.assertEqual(200, self.entry(entry_id, ADMIN).status_code)
        self.assertEqual(404, self.entry(entry_id, AUDITOR).status_code)

    def test_missing_entry_is_a_404(self):
        self.assertEqual(404, self.entry(12345).status_code)
