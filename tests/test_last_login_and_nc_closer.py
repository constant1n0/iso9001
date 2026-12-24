"""Domain model leftovers (S9): ``User.last_login`` and ``NoConformidad.closed_by``/``closed_at``.

The last login is stamped by the web login route on success only, without an audit row (a
login must not flood the audit log). The closer of a nonconformity is stamped by the service
when it closes and cleared when it reopens.
"""

from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone

import test_nonconformity_routes as routes
import test_user_routes as user_routes
from mcp_support import ADMIN as MCP_ADMIN
from mcp_support import McpDbCase, mcp_actor

from app.extensions import db
from app.models import AuditLog, EstadoNoConformidad, NoConformidad, RoleEnum, User
from app.services import errors, nonconformities
from app.services import users as users_service
from app.services.actor import Actor

ADMIN = RoleEnum.ADMINISTRADOR
PASSWORD = user_routes.PASSWORD
WHEN = datetime(2026, 7, 1, 10, 30, tzinfo=timezone.utc)  # 12:30 in Madrid (summer time)
SHOWN = "01/07/2026 12:30"


def aware(moment: datetime | None) -> datetime | None:
    """SQLite hands back naive values; the application stores UTC."""
    if moment is not None and moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def borrow(source: type, *names: str):
    """Class decorator: take fixture methods from another test case without inheriting its tests."""
    def apply(cls: type) -> type:
        for name in names:
            setattr(cls, name, getattr(source, name))
        return cls
    return apply


@borrow(user_routes.UserRoutesTestCase, "setUp", "_teardown", "login", "flashes")
class LastLoginTestCase(unittest.TestCase):
    """Runs on the user-screens fixture: one active account per role."""

    def last_login(self, role: RoleEnum = RoleEnum.OPERATIVO) -> datetime | None:
        with self.app.app_context():
            return aware(db.session.get(User, self.ids[role]).last_login)

    def set_last_login(self, role: RoleEnum, moment: datetime | None) -> None:
        with self.app.app_context():
            db.session.get(User, self.ids[role]).last_login = moment
            db.session.commit()

    def post_login(self, username: str, password: str = PASSWORD):
        return self.client.post("/login", data={"username": username, "password": password})

    def test_a_new_account_has_never_logged_in(self) -> None:
        self.assertIsNone(self.last_login())

    def test_a_successful_login_stamps_an_aware_moment(self) -> None:
        before = datetime.now(timezone.utc) - timedelta(seconds=1)
        response = self.post_login("operativo")
        after = datetime.now(timezone.utc) + timedelta(seconds=1)
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith("/dashboard/"))
        stamped = self.last_login()
        self.assertIsNotNone(stamped)
        self.assertTrue(before <= stamped <= after)
        with self.app.app_context():
            column = User.__table__.c.last_login
            self.assertTrue(column.type.timezone)
            self.assertTrue(column.nullable)

    def test_each_login_moves_the_moment_forward_and_only_for_that_user(self) -> None:
        self.set_last_login(RoleEnum.OPERATIVO, WHEN)
        self.post_login("operativo")
        self.assertGreater(self.last_login(), WHEN)
        self.assertIsNone(self.last_login(ADMIN))

    def test_a_login_writes_no_audit_row(self) -> None:
        self.post_login("operativo")
        self.post_login("operativo")
        with self.app.app_context():
            self.assertEqual(0, AuditLog.query.count())

    def test_a_failure_to_stamp_never_blocks_the_login(self) -> None:
        from unittest.mock import patch

        from sqlalchemy.exc import OperationalError

        failure = OperationalError("UPDATE users", {}, Exception("database down"))
        with patch("app.routes.auth_routes.users_service.record_login", side_effect=failure), \
                self.assertLogs("app.routes.auth_routes", level="WARNING") as logged:
            response = self.post_login("operativo")
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers["Location"].endswith("/dashboard/"))
        self.assertEqual(200, self.client.get("/dashboard/").status_code)
        self.assertIn(f"user {self.ids[RoleEnum.OPERATIVO]} ", logged.output[0])
        self.assertIsNone(self.last_login())

    def test_a_failed_login_never_touches_it(self) -> None:
        self.set_last_login(RoleEnum.OPERATIVO, WHEN)
        for username, password in (("operativo", "wrong-password-1"),
                                   ("nadie", PASSWORD), ("operativo", "")):
            with self.subTest(username=username):
                self.post_login(username, password)
                self.assertEqual(WHEN, self.last_login())
        self.assertIsNone(self.last_login(ADMIN))

    def test_an_inactive_account_cannot_log_in_and_is_not_stamped(self) -> None:
        with self.app.app_context():
            db.session.get(User, self.ids[RoleEnum.OPERATIVO]).active = False
            db.session.commit()
        response = self.post_login("operativo")
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.assertIsNone(self.last_login())

    def test_it_is_not_writable_through_the_users_service(self) -> None:
        with self.app.app_context():
            actor = Actor(self.ids[ADMIN], "admin", ADMIN, "web", reason="Motivo de prueba")
            for write in (
                lambda: users_service.update(db.session, actor, self.ids[RoleEnum.OPERATIVO],
                                             {"role": "OPERATIVO", "last_login": WHEN}),
                lambda: users_service.create(db.session, actor, {
                    **{k: v for k, v in user_routes.NEW_USER.items() if k != "confirm_password"},
                    "last_login": WHEN}),
            ):
                with self.assertRaises(errors.ValidationError):
                    write()
                db.session.rollback()
        self.assertIsNone(self.last_login())

    def test_the_list_and_the_page_show_it_in_the_application_time_zone(self) -> None:
        self.set_last_login(RoleEnum.OPERATIVO, WHEN)
        for role in (ADMIN, RoleEnum.AUDITOR):
            with self.subTest(role=role.name):
                self.login(role)
                html = self.client.get(f"{user_routes.BASE}/").get_data(as_text=True)
                self.assertIn("Último acceso", html)
                self.assertIn(SHOWN, html)
                self.assertIn("Nunca", html)  # the other accounts never logged in
        self.login(ADMIN)
        page = self.client.get(f"{user_routes.BASE}/{self.ids[RoleEnum.OPERATIVO]}/editar")
        html = page.get_data(as_text=True)
        self.assertIn("Último acceso", html)
        self.assertIn(SHOWN, html)
        other = self.client.get(f"{user_routes.BASE}/{self.ids[RoleEnum.AUDITOR]}/editar")
        self.assertIn("Nunca", other.get_data(as_text=True))

    def test_the_time_zone_follows_the_configuration(self) -> None:
        self.app.config["APP_TIMEZONE"] = "UTC"
        self.set_last_login(RoleEnum.OPERATIVO, WHEN)
        self.login(ADMIN)
        self.assertIn("01/07/2026 10:30", self.client.get(f"{user_routes.BASE}/")
                      .get_data(as_text=True))

    def test_an_operative_cannot_see_the_users_screens(self) -> None:
        self.set_last_login(RoleEnum.OPERATIVO, WHEN)
        self.login(RoleEnum.OPERATIVO)
        response = self.client.get(f"{user_routes.BASE}/")
        self.assertEqual(302, response.status_code)
        self.assertNotIn(SHOWN, self.client.get(f"{user_routes.BASE}/", follow_redirects=True)
                         .get_data(as_text=True))

    def test_users_have_no_mcp_module(self) -> None:
        from app.mcp_server.registry import MODULES

        self.assertFalse({"users", "usuarios"} & set(MODULES))


@borrow(routes.NonconformityRoutesTestCase, "setUp", "_teardown", "login", "seed",
        "seed_person", "seed_action", "pdf_html")
class ClosedByTestCase(unittest.TestCase):
    """The closer is stamped by ``close`` and cleared by ``reopen``."""

    def closer(self, role: RoleEnum = RoleEnum.AUDITOR) -> Actor:
        return Actor(self.ids[role], role.name.lower(), role, "web", reason="Motivo de prueba")

    def closable(self, **values) -> int:
        owner, verifier = self.seed_person("Ana Pérez"), self.seed_person("Eva Ruiz")
        nc_id = self.seed(**values)
        self.seed_action(nc_id, owner, done=date(2026, 10, 12), verified=("eficaz", verifier))
        return nc_id

    def close(self, nc_id: int, role: RoleEnum = RoleEnum.AUDITOR) -> None:
        with self.app.app_context():
            nonconformities.close(db.session, self.closer(role), nc_id,
                                  today=date(2026, 10, 30))
            db.session.commit()

    def stored(self, nc_id: int) -> NoConformidad:
        with self.app.app_context():
            nc = db.session.get(NoConformidad, nc_id)
            db.session.expunge(nc)
            return nc

    def test_a_new_record_has_no_closer(self) -> None:
        nc = self.stored(self.seed())
        self.assertEqual((None, None), (nc.closed_by_id, nc.closed_at))
        columns = NoConformidad.__table__.c
        self.assertTrue(columns.closed_at.type.timezone)
        self.assertEqual(("users", "SET NULL"), (
            next(iter(columns.closed_by_id.foreign_keys)).column.table.name,
            next(iter(columns.closed_by_id.foreign_keys)).ondelete))

    def test_closing_stamps_the_person_and_an_aware_moment(self) -> None:
        nc_id = self.closable()
        before = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.close(nc_id)
        nc = self.stored(nc_id)
        self.assertEqual((EstadoNoConformidad.cerrada, self.ids[RoleEnum.AUDITOR]),
                         (nc.estado, nc.closed_by_id))
        self.assertTrue(before <= aware(nc.closed_at) <= datetime.now(timezone.utc)
                        + timedelta(seconds=1))
        with self.app.app_context():  # the audit row of the closing carries both values
            row = AuditLog.query.filter_by(entity_type="no_conformidades", action="update") \
                .order_by(AuditLog.id.desc()).first()
            self.assertEqual(self.ids[RoleEnum.AUDITOR], row.after["closed_by_id"])
            self.assertIn("closed_at", row.after)

    def test_reopening_clears_them_and_a_second_closing_stamps_the_new_closer(self) -> None:
        nc_id = self.closable()
        self.close(nc_id)
        with self.app.app_context():
            nonconformities.reopen(db.session, self.closer(RoleEnum.ADMINISTRADOR), nc_id)
            db.session.commit()
        reopened = self.stored(nc_id)
        self.assertEqual((None, None, None),
                         (reopened.closed_by_id, reopened.closed_at, reopened.fecha_cierre))
        self.close(nc_id, RoleEnum.ADMINISTRADOR)
        self.assertEqual(self.ids[RoleEnum.ADMINISTRADOR], self.stored(nc_id).closed_by_id)

    def test_cancelling_is_not_closing(self) -> None:
        nc_id = self.seed()
        with self.app.app_context():
            nonconformities.cancel(db.session, self.closer(RoleEnum.ADMINISTRADOR), nc_id,
                                   "Duplicada", today=date(2026, 10, 30))
            db.session.commit()
        nc = self.stored(nc_id)
        self.assertEqual((EstadoNoConformidad.cancelada, None, None),
                         (nc.estado, nc.closed_by_id, nc.closed_at))

    def test_callers_cannot_write_them(self) -> None:
        nc_id = self.seed()
        with self.app.app_context():
            who = self.closer(RoleEnum.ADMINISTRADOR)
            for key, value in (("closed_by_id", self.ids[RoleEnum.ADMINISTRADOR]),
                               ("closed_at", datetime.now(timezone.utc)),
                               ("closed_by", 1)):
                with self.subTest(key=key):
                    with self.assertRaises(errors.ValidationError):
                        nonconformities.update(db.session, who, nc_id, {key: value})
                    db.session.rollback()
                    with self.assertRaises(errors.ValidationError):
                        nonconformities.create(db.session, who, {
                            "descripcion": "x", "fecha_detectada": date(2026, 10, 1), key: value})
                    db.session.rollback()
        nc = self.stored(nc_id)
        self.assertEqual((None, None), (nc.closed_by_id, nc.closed_at))

    def test_a_closer_cleared_by_the_database_keeps_the_record_closed(self) -> None:
        # ON DELETE SET NULL itself is proved on PostgreSQL in tests/test_migrations.py; here the
        # page and the state must cope with a closed record whose closer is gone.
        nc_id = self.closable()
        self.close(nc_id)
        with self.app.app_context():
            db.session.execute(NoConformidad.__table__.update()
                               .where(NoConformidad.id == nc_id).values(closed_by_id=None))
            db.session.commit()
        self.assertEqual(EstadoNoConformidad.cerrada, self.stored(nc_id).estado)

    def test_the_page_and_the_pdf_show_who_closed_it_and_when(self) -> None:
        nc_id = self.closable()
        self.close(nc_id)
        with self.app.app_context():  # a known moment: 1 July 2026, 12:30 in Madrid
            db.session.execute(NoConformidad.__table__.update()
                               .where(NoConformidad.id == nc_id).values(closed_at=WHEN))
            db.session.commit()
        self.login()
        page = self.client.get(f"{routes.BASE}/{nc_id}").get_data(as_text=True)
        pdf = self.pdf_html(nc_id)
        for html in (page, pdf):
            self.assertIn("Cierre registrado por", html)
            self.assertIn("auditor", html)
            self.assertIn("Cierre registrado", html)
            self.assertIn(SHOWN, html)

    def test_a_record_closed_before_the_columns_existed_shows_no_closer(self) -> None:
        nc_id = self.closable()
        with self.app.app_context():
            db.session.execute(NoConformidad.__table__.update()
                               .where(NoConformidad.id == nc_id)
                               .values(estado=EstadoNoConformidad.cerrada,
                                       fecha_cierre=date(2026, 10, 30)))
            db.session.commit()
        self.login()
        page = self.client.get(f"{routes.BASE}/{nc_id}").get_data(as_text=True)
        self.assertIn("Cerrada el 30/10/2026", page)  # the date of the closing stays as it was
        self.assertNotIn("Cierre registrado por", page)
        self.assertNotIn("Cierre registrado por", self.pdf_html(nc_id))

    def test_a_cancelled_record_shows_no_closer(self) -> None:
        nc_id = self.seed()
        with self.app.app_context():
            nonconformities.cancel(db.session, self.closer(RoleEnum.ADMINISTRADOR), nc_id,
                                   "Duplicada", today=date(2026, 10, 30))
            db.session.commit()
        self.login()
        self.assertNotIn("Cierre registrado por", self.client.get(f"{routes.BASE}/{nc_id}")
                         .get_data(as_text=True))

    def test_closing_through_the_web_stamps_the_logged_in_user(self) -> None:
        nc_id = self.closable()
        self.login(RoleEnum.AUDITOR)
        response = self.client.post(f"{routes.BASE}/cerrar/{nc_id}")
        self.assertEqual(302, response.status_code)
        self.assertEqual(self.ids[RoleEnum.AUDITOR], self.stored(nc_id).closed_by_id)


class ClosedByMcpTestCase(McpDbCase):
    async def test_the_read_output_returns_both_and_no_tool_writes_them(self) -> None:
        nc_id = self.seed("no_conformidades")
        self.force_nc_state(nc_id, EstadoNoConformidad.cerrada)
        from sqlalchemy import update

        db.session.execute(update(NoConformidad).where(NoConformidad.id == nc_id)
                           .values(closed_at=WHEN))
        db.session.commit()
        got = await self.call(mcp_actor(MCP_ADMIN), "qms_get",
                              {"module": "no_conformidades", "id": nc_id})
        self.assertFalse(got.is_error, got.content)
        record = got.structured_content
        self.assertIsNone(record["closed_by_id"])
        self.assertTrue(record["closed_at"].startswith("2026-07-01T10:30"))
        listed = await self.call(mcp_actor(MCP_ADMIN), "qms_list",
                                 {"module": "no_conformidades"})
        self.assertEqual(record, listed.structured_content["items"][0])
        modules = await self.call(mcp_actor(MCP_ADMIN), "qms_modules")
        module = {m["slug"]: m for m in modules.structured_content["modules"]}["no_conformidades"]
        writable = {f["name"] for f in module["fields"]}
        self.assertFalse({"closed_by_id", "closed_at", "closed_by"} & writable)
        refused = await self.call(mcp_actor(MCP_ADMIN), "qms_update", {
            "module": "no_conformidades", "id": nc_id, "data": {"closed_by_id": 1}})
        self.assertTrue(refused.is_error)


if __name__ == "__main__":
    unittest.main()
