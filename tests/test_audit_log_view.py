"""Audit log reading service: authorization, filters, paging, redaction and diff view.

Rows are inserted directly: the log is append-only and the service only reads it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from test_nonconformity_service import ServiceBase, actor, errors

from app.extensions import db
from app.models import AuditLog, RoleEnum

ADMIN, AUDITOR = RoleEnum.ADMINISTRADOR, RoleEnum.AUDITOR


def service():
    from app.services import audit_log

    return audit_log


class AuditLogBase(ServiceBase):
    def add(self, entity_type="risks", entity_id=1, action="create", *, user=7,
            label="user7", before=None, after=None, at=None, channel="web") -> AuditLog:
        row = AuditLog(
            entity_type=entity_type, entity_id=entity_id, action=action,
            actor_user_id=user, actor_label=label, channel=channel,
            before=before, after=after,
            occurred_at=at or datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc),
        )
        db.session.add(row)
        db.session.commit()
        return row

    def ids(self, who=None, **filters):
        rows, _ = service().list_page(db.session, who or actor(ADMIN), **filters)
        return [row.id for row in rows]


class AccessTestCase(AuditLogBase):
    def test_administrator_and_auditor_may_read_every_other_role_is_refused(self):
        row = self.add()
        for role in RoleEnum:
            with self.subTest(role=role.name):
                if role in (ADMIN, AUDITOR):
                    self.assertEqual([row.id], self.ids(actor(role)))
                    self.assertIs(row, service().get(db.session, actor(role), row.id))
                else:
                    with self.assertRaises(errors().PermissionDenied):
                        service().list_page(db.session, actor(role))
                    with self.assertRaises(errors().PermissionDenied):
                        service().get(db.session, actor(role), row.id)
                    with self.assertRaises(errors().PermissionDenied):
                        service().entity_types(db.session, actor(role))
                    with self.assertRaises(errors().PermissionDenied):
                        service().actors(db.session, actor(role))

    def test_a_write_only_scope_cannot_read(self):
        with self.assertRaises(errors().PermissionDenied):
            service().list_page(db.session, actor(ADMIN, scopes={"write"}))

    def test_missing_entry_is_not_found(self):
        with self.assertRaises(errors().NotFound):
            service().get(db.session, actor(ADMIN), 999)


class ListTestCase(AuditLogBase):
    def test_newest_first(self):
        old = self.add(at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        new = self.add(at=datetime(2026, 6, 1, tzinfo=timezone.utc))
        same_instant = self.add(at=datetime(2026, 6, 1, tzinfo=timezone.utc))
        self.assertEqual([same_instant.id, new.id, old.id], self.ids())

    def test_filters_narrow_the_rows(self):
        a = self.add("risks", 1, "create", user=1)
        b = self.add("risks", 2, "update", user=2, before={"x": 1}, after={"x": 2})
        c = self.add("no_conformidades", 1, "delete", user=1, before={"x": 1})
        self.assertEqual([b.id, a.id], self.ids(entity_type="risks"))
        self.assertEqual([c.id, a.id], self.ids(entity_id=1))
        self.assertEqual([b.id], self.ids(entity_type="risks", entity_id=2))
        self.assertEqual([c.id, a.id], self.ids(actor_user_id=1))
        self.assertEqual([b.id], self.ids(action="update"))
        self.assertEqual([], self.ids(entity_type="risks", action="delete"))

    def test_date_range_is_inclusive_of_both_days_in_the_given_timezone(self):
        madrid = ZoneInfo("Europe/Madrid")
        # 23:30 UTC on 30 Sep is 01:30 on 1 Oct in Madrid (UTC+2).
        edge = self.add(at=datetime(2026, 9, 30, 23, 30, tzinfo=timezone.utc))
        first = self.add(at=datetime(2026, 10, 1, 10, tzinfo=timezone.utc))
        last = self.add(at=datetime(2026, 10, 2, 21, 59, tzinfo=timezone.utc))
        after = self.add(at=datetime(2026, 10, 2, 22, 0, tzinfo=timezone.utc))
        got = self.ids(date_from=date(2026, 10, 1), date_to=date(2026, 10, 2), tz=madrid)
        self.assertEqual([last.id, first.id, edge.id], got)
        self.assertEqual([after.id, last.id, first.id, edge.id], self.ids(date_from=date(2026, 10, 1), tz=madrid))
        self.assertEqual([edge.id], self.ids(date_to=date(2026, 10, 1), tz=madrid)[-1:])
        self.assertNotIn(after.id, got)

    def test_an_unknown_action_is_ignored(self):
        row = self.add()
        self.assertEqual([row.id], self.ids(action="explode"))

    def test_an_id_no_record_can_have_matches_nothing(self):
        # The filter shows the id it was given, so the list must not pretend it applied.
        self.add()
        self.assertEqual([], self.ids(entity_id=2**70))
        self.assertEqual([], self.ids(actor_user_id=2**40))
        self.assertEqual([], self.ids(entity_id=-3))
        self.assertEqual([], self.ids(actor_user_id=0))

    def test_date_range_follows_local_midnight_on_daylight_saving_days(self):
        madrid = ZoneInfo("Europe/Madrid")
        utc = timezone.utc
        # 25 October 2026 lasts 25 hours in Madrid: 24 Oct 22:00 UTC to 25 Oct 23:00 UTC.
        autumn = {name: self.add(at=datetime(*when, tzinfo=utc)).id for name, when in (
            ("before", (2026, 10, 24, 21, 59)), ("first", (2026, 10, 24, 22, 0)),
            ("last", (2026, 10, 25, 22, 59)), ("after", (2026, 10, 25, 23, 0)))}
        day = date(2026, 10, 25)
        self.assertEqual([autumn["last"], autumn["first"]],
                         self.ids(date_from=day, date_to=day, tz=madrid))
        # 29 March 2026 lasts 23 hours in Madrid: 28 Mar 23:00 UTC to 29 Mar 22:00 UTC.
        spring = {name: self.add(at=datetime(*when, tzinfo=utc)).id for name, when in (
            ("before", (2026, 3, 28, 22, 59)), ("first", (2026, 3, 28, 23, 0)),
            ("last", (2026, 3, 29, 21, 59)), ("after", (2026, 3, 29, 22, 0)))}
        day = date(2026, 3, 29)
        self.assertEqual([spring["last"], spring["first"]],
                         self.ids(date_from=day, date_to=day, tz=madrid))

    def test_extreme_dates_do_not_overflow(self):
        row = self.add()
        self.assertEqual([row.id], self.ids(date_from=date(1, 1, 1), date_to=date(9999, 12, 31)))

    def test_paging_returns_the_total_and_clamps_the_page(self):
        made = [self.add(entity_id=n) for n in range(5)]
        rows, total = service().list_page(db.session, actor(ADMIN), page=2, per_page=2)
        self.assertEqual((5, [made[2].id, made[1].id]), (total, [r.id for r in rows]))
        rows, total = service().list_page(db.session, actor(ADMIN), page=99999, per_page=2)
        self.assertEqual((5, []), (total, rows))
        rows, _ = service().list_page(db.session, actor(ADMIN), page=-4, per_page=0)
        self.assertEqual(5, len(rows))

    def test_entity_types_and_actors_list_what_exists(self):
        self.add("risks", user=2, label="Ana")
        self.add("no_conformidades", user=2, label="Ana Renamed")
        self.add("risks", user=None, label="system")
        self.assertEqual(["no_conformidades", "risks"], service().entity_types(db.session, actor(ADMIN)))
        found = dict(service().actors(db.session, actor(ADMIN)))
        self.assertEqual({2}, set(found))

    def test_actors_show_the_label_of_the_latest_row_not_the_alphabetically_last(self):
        self.add(user=2, label="Zoe Old", at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        self.add(user=2, label="Ana New", at=datetime(2026, 10, 1, tzinfo=timezone.utc))
        self.add(user=3, label="Bea", at=datetime(2026, 10, 2, tzinfo=timezone.utc))
        self.assertEqual([(2, "Ana New"), (3, "Bea")], service().actors(db.session, actor(ADMIN)))

    def test_actors_label_comes_from_the_latest_moment_not_the_greatest_id(self):
        # A row added later can carry an earlier moment (an import): the latest moment wins.
        self.add(user=4, label="Nueva", at=datetime(2026, 10, 2, tzinfo=timezone.utc))
        self.add(user=4, label="Antigua", at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        self.assertEqual([(4, "Nueva")], service().actors(db.session, actor(ADMIN)))

    def test_actors_latest_label_ignores_rows_hidden_from_the_viewer(self):
        self.add("risks", user=2, label="Visible")
        self.add("api_tokens", user=2, label="Token Row")  # latest, but hidden from the auditor
        self.assertEqual([(2, "Visible")], service().actors(db.session, actor(AUDITOR)))
        self.assertEqual([(2, "Token Row")], service().actors(db.session, actor(ADMIN)))


class ApiTokenVisibilityTestCase(AuditLogBase):
    def test_token_rows_are_hidden_from_a_viewer_who_may_not_read_tokens(self):
        plain = self.add("risks", user=1)
        token = self.add("api_tokens", 5, user=2, label="Bea")
        self.assertEqual([token.id, plain.id], self.ids(actor(ADMIN)))
        self.assertEqual([plain.id], self.ids(actor(AUDITOR)))
        self.assertEqual([], self.ids(actor(AUDITOR), entity_type="api_tokens"))
        self.assertEqual([], self.ids(actor(AUDITOR), actor_user_id=2))
        rows, total = service().list_page(db.session, actor(AUDITOR))
        self.assertEqual((1, [plain.id]), (total, [r.id for r in rows]))
        self.assertEqual(["api_tokens", "risks"], service().entity_types(db.session, actor(ADMIN)))
        self.assertEqual(["risks"], service().entity_types(db.session, actor(AUDITOR)))
        self.assertEqual({1}, {user for user, _ in service().actors(db.session, actor(AUDITOR))})
        self.assertEqual({1, 2}, {user for user, _ in service().actors(db.session, actor(ADMIN))})

    def test_token_entry_is_not_found_for_the_auditor(self):
        token = self.add("api_tokens", 5)
        self.assertIs(token, service().get(db.session, actor(ADMIN), token.id))
        with self.assertRaises(errors().NotFound):
            service().get(db.session, actor(AUDITOR), token.id)


class ChangesTestCase(AuditLogBase):
    def changes(self, row):
        return [(c.key, c.before, c.after) for c in service().changes(row)]

    def test_update_shows_each_changed_key_before_and_after(self):
        row = self.add(action="update", before={"b": "old", "a": 1}, after={"b": "new", "a": 2})
        self.assertEqual([("a", "1", "2"), ("b", "old", "new")], self.changes(row))

    def test_update_key_present_on_one_side_only_keeps_the_other_absent(self):
        row = self.add(action="update", before={"a": None}, after={"a": "x", "b": True})
        self.assertEqual([("a", "—", "x"), ("b", None, "Sí")], self.changes(row))

    def test_create_shows_the_after_snapshot_and_delete_the_before_snapshot(self):
        created = self.add(action="create", after={"name": "Rule", "open": False})
        deleted = self.add(action="delete", before={"name": "Rule"})
        self.assertEqual([("name", None, "Rule"), ("open", None, "No")], self.changes(created))
        self.assertEqual([("name", "Rule", None)], self.changes(deleted))

    def test_lists_and_nested_values_are_readable(self):
        row = self.add(action="create", after={"ids": [3, 4], "extra": {"k": [1, {"z": 2}]}, "empty": []})
        got = {key: after for key, _, after in self.changes(row)}
        self.assertEqual("3, 4", got["ids"])
        self.assertEqual("—", got["empty"])
        self.assertIn('"z": 2', got["extra"])
        self.assertIn("\n", got["extra"])

    def test_sensitive_keys_are_dropped_again_at_display_time_even_when_nested(self):
        row = self.add(
            action="update",
            before={"password_hash": "SECRETVALUE", "name": "a", "nested": {"api_token": "TOPSECRET", "keep": 1}},
            after={"password_hash": "OTHERSECRET", "name": "b",
                   "nested": {"api_token": "TOPSECRET2", "keep": 2},
                   "rows": [{"client_secret": "S3", "ok": 1}]},
        )
        text = repr(service().changes(row))
        for leaked in ("password_hash", "SECRETVALUE", "OTHERSECRET", "api_token", "TOPSECRET",
                       "client_secret", "S3"):
            self.assertNotIn(leaked, text)
        self.assertIn("keep", text)

    def test_null_snapshots_give_no_changes(self):
        self.assertEqual([], self.changes(self.add(action="create", after=None)))
