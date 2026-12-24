"""MCP ``registro_auditoria``: a read-only module over the audit log (7.5.3)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from mcp_support import ADMIN, AUDITOR, OPERATIVO, SEEDS, McpDbCase, mcp_actor

from app.extensions import db
from app.models import AuditLog

SLUG = "registro_auditoria"


def text(result) -> str:
    return result.content[0].text


class AuditLogMcpBase(McpDbCase):
    def add(self, entity_type="risks", entity_id=1, action="update", *, user=7, label="Ana",
            before=None, after=None, at=None) -> int:
        row = AuditLog(
            entity_type=entity_type, entity_id=entity_id, action=action, actor_user_id=user,
            actor_label=label, channel="web", before=before, after=after,
            occurred_at=at or datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc))
        db.session.add(row)
        db.session.commit()
        return row.id


class ReadTestCase(AuditLogMcpBase):
    async def test_lists_and_gets_an_entry_with_its_changes(self) -> None:
        entry = self.add(before={"estado": "a"}, after={"estado": "b"})
        listed = await self.call(mcp_actor(AUDITOR, scopes=("read",)), "qms_list", {"module": SLUG})
        self.assertFalse(listed.is_error, text(listed))
        self.assertEqual(1, listed.structured_content["total"])
        item = listed.structured_content["items"][0]
        self.assertEqual(
            {"id": entry, "occurred_at": "2026-10-01T12:00:00+00:00", "actor_user_id": 7,
             "actor_label": "Ana", "channel": "web", "entity_type": "risks", "entity_id": 1,
             "action": "update",
             "changes": [{"key": "estado", "before": "a", "after": "b"}]}, item)
        got = await self.call(mcp_actor(ADMIN), "qms_get", {"module": SLUG, "id": entry})
        self.assertEqual(item, got.structured_content)

    async def test_create_and_delete_show_one_side_and_sensitive_keys_are_dropped(self) -> None:
        created = self.add(action="create", before=None,
                           after={"nombre": "N", "password_hash": "zzz", "x": {"api_token": "t", "ok": 1}})
        got = await self.call(mcp_actor(ADMIN), "qms_get", {"module": SLUG, "id": created})
        changes = {c["key"]: c for c in got.structured_content["changes"]}
        self.assertEqual({"nombre", "x"}, set(changes))
        self.assertIsNone(changes["nombre"]["before"])
        self.assertNotIn("zzz", json.dumps(got.structured_content))
        self.assertNotIn("api_token", json.dumps(got.structured_content))

    async def test_filters_are_the_screens_and_bad_values_are_clean_errors(self) -> None:
        self.add("risks", 1, "create", user=7)
        self.add("no_conformidades", 2, "update", user=8,
                 at=datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc))
        cases = [
            ({"entity_type": "risks"}, 1), ({"entity_id": 2}, 1), ({"actor_user_id": 8}, 1),
            ({"action": "create"}, 1), ({"date_from": "2026-11-01"}, 1),
            ({"date_to": "2026-10-31"}, 1), ({"entity_id": 10**30}, 0),
        ]
        for filters, expected in cases:
            with self.subTest(filters=filters):
                result = await self.call(mcp_actor(ADMIN), "qms_list", {"module": SLUG, "filters": filters})
                self.assertFalse(result.is_error, text(result))
                self.assertEqual(expected, result.structured_content["total"])
        for filters in ({"date_from": "ayer"}, {"action": "purge"}, {"entity_id": "uno"},
                        {"actor_user_id": True}, {"nope": 1}):
            with self.subTest(filters=filters):
                result = await self.call(mcp_actor(ADMIN), "qms_list", {"module": SLUG, "filters": filters})
                self.assertTrue(result.is_error)
                self.assertNotIn("Traceback", text(result))

    async def test_paging_reports_the_total(self) -> None:
        for n in range(1, 4):
            self.add(entity_id=n)
        page = (await self.call(mcp_actor(ADMIN), "qms_list",
                                {"module": SLUG, "per_page": 2})).structured_content
        self.assertEqual((3, 2, True), (page["total"], len(page["items"]), page["has_more"]))
        self.assertEqual([3, 2], [i["entity_id"] for i in page["items"]])  # newest first

    async def test_only_administrator_and_auditor_read_and_a_read_scope_is_needed(self) -> None:
        entry = self.add()
        for actor in (mcp_actor(OPERATIVO), mcp_actor(ADMIN, scopes=("write",))):
            for tool, args in (("qms_list", {"module": SLUG}), ("qms_get", {"module": SLUG, "id": entry})):
                with self.subTest(role=actor.role.name, tool=tool):
                    denied = await self.call(actor, tool, args)
                    self.assertTrue(denied.is_error)
                    self.assertIn("No tienes permiso", text(denied))

    async def test_api_token_rows_are_hidden_in_list_and_get(self) -> None:
        shown = self.add("risks")
        hidden = self.add("api_tokens", 5)
        for actor in (mcp_actor(AUDITOR), mcp_actor(ADMIN)):  # MCP never reads tokens (policy)
            with self.subTest(role=actor.role.name):
                listed = await self.call(actor, "qms_list", {"module": SLUG})
                self.assertEqual([shown], [i["id"] for i in listed.structured_content["items"]])
                self.assertEqual(1, listed.structured_content["total"])
                got = await self.call(actor, "qms_get", {"module": SLUG, "id": hidden})
                self.assertTrue(got.is_error)
                self.assertIn("no encontrada", text(got))
                filtered = await self.call(actor, "qms_list",
                                           {"module": SLUG, "filters": {"entity_type": "api_tokens"}})
                self.assertEqual(0, filtered.structured_content["total"])


class ReadOnlyTestCase(AuditLogMcpBase):
    async def test_create_and_update_are_refused_before_the_service(self) -> None:
        entry = self.add()
        before = db.session.query(AuditLog).count()
        for tool, args in (
            ("qms_create", {"module": SLUG, "data": {"action": "create"}}),
            ("qms_update", {"module": SLUG, "id": entry, "data": {"actor_label": "Mallory"}}),
        ):
            with self.subTest(tool=tool):
                result = await self.call(mcp_actor(ADMIN), tool, args)
                self.assertTrue(result.is_error)
                self.assertIn("solo lectura", text(result))
        db.session.expire_all()
        self.assertEqual(before, db.session.query(AuditLog).count())
        self.assertEqual("Ana", db.session.get(AuditLog, entry).actor_label)

    async def test_qms_modules_reports_only_read_whatever_the_role_may_write(self) -> None:
        for actor in (mcp_actor(ADMIN), mcp_actor(AUDITOR)):
            with self.subTest(role=actor.role.name):
                result = await self.call(actor, "qms_modules")
                modules = {m["slug"]: m for m in result.structured_content["modules"]}
                self.assertEqual(dict(read=True, create=False, update=False),
                                 modules[SLUG]["permissions"])
                self.assertEqual([], modules[SLUG]["fields"])
                self.assertEqual(
                    ["entity_type", "entity_id", "actor_user_id", "action", "date_from", "date_to"],
                    [f["name"] for f in modules[SLUG]["filters"]])

    async def test_a_writable_module_still_creates_through_mcp(self) -> None:
        result = await self.call(mcp_actor(ADMIN), "qms_create",
                                 {"module": "clientes", "data": SEEDS["clientes"]})
        self.assertFalse(result.is_error, text(result))
        self.assertEqual("ACME", result.structured_content["nombre"])
