"""Command line: settings, stdio token bootstrap and transport selection."""

from __future__ import annotations

import asyncio
import io
import unittest
from contextlib import asynccontextmanager, redirect_stderr
from datetime import datetime, timedelta
from unittest.mock import patch

import anyio
import uvicorn
from mcp import ClientSession
from mcp.server import MCPServer
from mcp.server.mcpserver import server as sdk_server

from mcp_support import ADMIN, OPERATIVO, McpDbCase
from test_mcp_deployment import unit

from app.mcp_server import __main__ as cli
from app.mcp_server import context
from app.mcp_server.server import build_server
from app.models import RoleEnum

BAD_TOKEN = f"iso_{'0' * 8}_{'A' * 43}"


class SettingsTestCase(unittest.TestCase):
    def test_defaults_bind_to_localhost_and_allow_only_local_hosts(self) -> None:
        settings = cli.parse_args([], {})
        self.assertEqual(("stdio", "127.0.0.1", 8765), (settings.transport, settings.host, settings.port))
        self.assertEqual(["127.0.0.1:8765", "localhost:8765", "[::1]:8765"], settings.allowed_hosts)

    def test_environment_and_flags_override_the_defaults(self) -> None:
        env = {"MCP_HOST": "0.0.0.0", "MCP_PORT": "9000",
               "MCP_ALLOWED_HOSTS": " qms.example.com , qms.example.com:443 ,"}
        settings = cli.parse_args(["--transport", "http"], env)
        self.assertEqual(("http", "0.0.0.0", 9000), (settings.transport, settings.host, settings.port))
        self.assertEqual(["qms.example.com", "qms.example.com:443"], settings.allowed_hosts)
        flagged = cli.parse_args(["--transport", "http", "--host", "127.0.0.1", "--port", "8799"], env)
        self.assertEqual(("127.0.0.1", 8799), (flagged.host, flagged.port))

    def test_a_bad_port_is_refused(self) -> None:
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            cli.parse_args([], {"MCP_PORT": "http"})


class MainTestCase(McpDbCase):
    def run_main(self, argv, env):
        """Run ``main`` against the test app; returns (exit code, stderr text, run calls)."""
        calls, seen = [], []

        def fake_run(server, transport, **kwargs):
            calls.append((transport, kwargs))
            seen.append(context.current_actor())

        err = io.StringIO()
        with (patch.object(MCPServer, "run", autospec=True, side_effect=fake_run),
              redirect_stderr(err)):
            code = cli.main(argv, env, app_factory=lambda: self.app)
        return code, err.getvalue(), calls, seen

    def test_stdio_serves_as_the_token_owner_and_clears_it_afterwards(self) -> None:
        token, row, user = self.issue_token(OPERATIVO, ("read",))
        code, err, calls, seen = self.run_main(["--transport", "stdio"], {"ISO9001_MCP_TOKEN": token})
        self.assertEqual((0, [("stdio", {})]), (code, calls))
        actor = seen[0]  # what a tool call resolves to while the server runs
        self.assertEqual(("mcp", user.id, OPERATIVO, frozenset({"read"})),
                         (actor.channel, actor.user_id, actor.role, actor.scopes))
        self.assertNotIn(token, err)
        with self.assertRaises(Exception):  # the identity does not outlive the run
            context.current_actor()

    def test_stdio_refuses_to_start_without_a_valid_token(self) -> None:
        good, _, _ = self.issue_token(ADMIN)
        revoked, row, _ = self.issue_token(ADMIN)
        from app.extensions import db
        from app.services import api_tokens

        api_tokens.revoke(db.session, self.cli(), row.id)
        db.session.commit()
        for label, env in {"unset": {}, "blank": {"ISO9001_MCP_TOKEN": " "},
                           "unknown": {"ISO9001_MCP_TOKEN": BAD_TOKEN},
                           "revoked": {"ISO9001_MCP_TOKEN": revoked}}.items():
            with self.subTest(case=label):
                code, err, calls, _ = self.run_main(["--transport", "stdio"], env)
                self.assertEqual((2, []), (code, calls))
                self.assertIn("ISO9001_MCP_TOKEN", err)
                for secret in (good, revoked, BAD_TOKEN):
                    self.assertNotIn(secret, err)

    def test_http_serves_without_a_process_wide_token(self) -> None:
        with patch.object(cli.uvicorn, "run") as run:
            code = cli.main(["--transport", "http", "--host", "127.0.0.1", "--port", "8799"],
                            {"MCP_ALLOWED_HOSTS": "qms.example.com"}, app_factory=lambda: self.app)
        self.assertEqual(0, code)
        (args, kwargs), = [run.call_args]
        self.assertEqual(("127.0.0.1", 8799), (kwargs["host"], kwargs["port"]))
        self.assertIsNone(context._current.get())

    def test_http_trusts_proxy_headers_only_from_the_configured_proxies(self) -> None:
        for env, expected in ({}, "127.0.0.1"), ({"MCP_TRUSTED_PROXIES": "10.0.0.5, 10.0.0.6"}, "10.0.0.5,10.0.0.6"):
            with self.subTest(env=env), patch.object(cli.uvicorn, "run") as run:
                cli.main(["--transport", "http"], env, app_factory=lambda: self.app)
            kwargs = run.call_args.kwargs
            self.assertTrue(kwargs["proxy_headers"])
            self.assertEqual(expected, kwargs["forwarded_allow_ips"])

    def test_a_wildcard_proxy_list_is_refused(self) -> None:
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            cli.parse_args(["--transport", "http"], {"MCP_TRUSTED_PROXIES": "*"})


class ProxyTrustTestCase(unittest.IsolatedAsyncioTestCase):
    """The options we hand to uvicorn decide whose ``X-Forwarded-For`` is believed."""

    async def client_seen(self, peer: str, trusted: str) -> str:
        seen = []

        async def inner(scope, receive, send):
            seen.append(scope["client"][0])

        config = uvicorn.Config(inner, proxy_headers=True, forwarded_allow_ips=trusted)
        config.load()
        scope = {"type": "http", "client": (peer, 5000), "headers": [(b"x-forwarded-for", b"203.0.113.9")]}
        await config.loaded_app(scope, None, None)
        return seen[0]

    async def test_a_trusted_proxy_reveals_the_real_caller(self) -> None:
        self.assertEqual("203.0.113.9", await self.client_seen("127.0.0.1", "127.0.0.1"))

    async def test_an_untrusted_peer_cannot_forge_its_address(self) -> None:
        self.assertEqual("198.51.100.7", await self.client_seen("198.51.100.7", "127.0.0.1"))


class GracefulShutdownTestCase(unittest.IsolatedAsyncioTestCase):
    """systemd stops the unit with SIGTERM and kills it ``TimeoutStopSec`` seconds later.

    A streamable-HTTP client keeps a GET stream open for as long as it is
    connected, so without a grace limit uvicorn waits for it until systemd kills
    the process.
    """

    @staticmethod
    def options_main_passes_to_uvicorn() -> dict:
        with patch.object(cli.uvicorn, "run") as run, patch.object(cli, "create_http_app", return_value=object()):
            cli.main(["--transport", "http"], {}, app_factory=lambda: None)
        return run.call_args.kwargs

    @staticmethod
    def stop_timeout() -> float:
        return float(unit("iso9001-mcp.service")["Service"]["TimeoutStopSec"])

    def test_the_grace_period_ends_well_before_systemd_kills_the_server(self) -> None:
        grace = self.options_main_passes_to_uvicorn().get("timeout_graceful_shutdown")
        self.assertIsNotNone(grace)
        # Leave systemd 5 s more than the grace period for the lifespan shutdown and exit.
        self.assertLessEqual(grace + 5, self.stop_timeout())

    async def test_an_open_stream_does_not_hold_the_shutdown_past_the_grace_period(self) -> None:
        grace = self.options_main_passes_to_uvicorn().get("timeout_graceful_shutdown")

        async def endless_stream(scope, receive, send):
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"text/event-stream")]})
            await send({"type": "http.response.body", "body": b": open\n\n", "more_body": True})
            await asyncio.Event().wait()

        config = uvicorn.Config(endless_stream, host="127.0.0.1", port=0, lifespan="off",
                                log_config=None, timeout_graceful_shutdown=grace)
        server = uvicorn.Server(config)
        serving = asyncio.create_task(server.serve())
        writer = None
        try:
            while not server.started:
                await asyncio.sleep(0.01)
            port = server.servers[0].sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"GET /mcp HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            await writer.drain()
            self.assertIn(b"200", await reader.readline())

            loop = asyncio.get_running_loop()
            started = loop.time()
            server.should_exit = True  # what uvicorn's SIGTERM handler does
            with self.assertLogs("uvicorn.error", level="INFO") as logged:
                try:
                    await asyncio.wait_for(asyncio.shield(serving), timeout=self.stop_timeout())
                except TimeoutError:
                    self.fail("the server was still waiting for the open stream when systemd would kill it")
            # The grace period plus 2 s for uvicorn to cancel the stream and return.
            self.assertLessEqual(loop.time() - started, grace + 2)
            # The cancelled stream leaves an info line and no traceback (main installed the
            # filter); uvicorn's own one-line "Cancel N running task(s)" error stays.
            self.assertEqual([], [r.getMessage() for r in logged.records if r.exc_info])
            self.assertTrue(any("grace period" in r.getMessage() for r in logged.records))
        finally:
            server.force_exit = True
            if writer is not None:
                writer.close()
            if not serving.done():
                serving.cancel()
            await asyncio.gather(serving, return_exceptions=True)


class StdioEndToEndTestCase(McpDbCase):
    """The real stdio wiring (``run_stdio_async``) over in-memory pipes, no process-wide actor."""

    @asynccontextmanager
    async def stdio_session(self, token: str):
        to_server, server_in = anyio.create_memory_object_stream(32)
        server_out, from_server = anyio.create_memory_object_stream(32)

        @asynccontextmanager
        async def fake_stdio():  # same shape as ``mcp.server.stdio.stdio_server``
            yield server_in, server_out

        server = build_server(self.app)
        with patch.object(sdk_server, "stdio_server", fake_stdio), context.stdio_identity(self.app, token):
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(server.run_stdio_async)
                async with ClientSession(from_server, to_server) as session:
                    await session.initialize()
                    yield session
                tasks.cancel_scope.cancel()

    async def whoami(self, session) -> tuple[str, str]:
        result = await session.call_tool("qms_modules", {})
        text = result.content[0].text
        return ("error" if result.is_error else "ok"), text

    async def role_of(self, session) -> str:
        result = await session.call_tool("qms_modules", {})
        self.assertFalse(result.is_error, result.content)
        return result.structured_content["role"]

    async def test_a_tool_call_sees_the_token_owner(self) -> None:
        token, _, user = self.issue_token(OPERATIVO, ("read",))
        async with self.stdio_session(token) as session:
            result = await session.call_tool("qms_modules", {})
        self.assertEqual(("Operativo", ["read"]),
                         (result.structured_content["role"], result.structured_content["scopes"]))

    async def test_revoking_the_token_stops_the_running_server(self) -> None:
        from app.extensions import db
        from app.services import api_tokens

        token, row, _ = self.issue_token(ADMIN)
        async with self.stdio_session(token) as session:
            self.assertEqual("Administrador", await self.role_of(session))
            api_tokens.revoke(db.session, self.cli(), row.id)
            db.session.commit()
            state, text = await self.whoami(session)
        self.assertEqual("error", state)
        self.assertIn("Credenciales no válidas.", text)
        self.assertNotIn(token, text)

    async def test_an_expired_token_stops_the_running_server(self) -> None:
        from app.extensions import db

        token, row, _ = self.issue_token(ADMIN)
        async with self.stdio_session(token) as session:
            self.assertEqual("Administrador", await self.role_of(session))
            row.expires_at = datetime.utcnow() - timedelta(days=1)
            db.session.commit()
            state, text = await self.whoami(session)
        self.assertEqual("error", state)
        self.assertIn("Credenciales no válidas.", text)

    async def test_a_role_change_applies_to_the_next_call(self) -> None:
        from app.extensions import db

        token, _, user = self.issue_token(ADMIN)
        async with self.stdio_session(token) as session:
            self.assertEqual("Administrador", await self.role_of(session))
            user.role = RoleEnum.AUDITOR
            db.session.commit()
            self.assertEqual("Auditor", await self.role_of(session))

    async def test_a_database_failure_is_a_clean_tool_error(self) -> None:
        from sqlalchemy.exc import OperationalError

        token, _, _ = self.issue_token(ADMIN)
        async with self.stdio_session(token) as session:
            with patch.object(context.api_tokens, "authenticate",
                              side_effect=OperationalError("select", {}, Exception("db down"))):
                state, text = await self.whoami(session)
        self.assertEqual("error", state)
        self.assertIn("Servicio no disponible.", text)
        self.assertNotIn("db down", text)


class ShutdownLogTestCase(unittest.TestCase):
    """A stream still open when the grace period ends is closed with one info line, not
    uvicorn's error traceback (S10 of quality-hardening)."""

    CANCELLED = "Task cancelled, timeout graceful shutdown exceeded"

    def setUp(self) -> None:
        import logging

        self.logger = logging.getLogger("uvicorn.error")
        self.addCleanup(setattr, self.logger, "filters", list(self.logger.filters))

    def emit(self, exc: BaseException):
        with self.assertLogs("uvicorn.error", level="INFO") as captured:
            try:
                raise exc
            except BaseException as raised:
                self.logger.error("Exception in ASGI application\n", exc_info=raised)
        (record,) = captured.records
        return record

    def test_http_main_installs_the_filter_once_and_uvicorn_logging_keeps_it(self) -> None:
        self.options_main_passes_to_uvicorn()
        self.options_main_passes_to_uvicorn()
        installed = [f for f in self.logger.filters if isinstance(f, cli.ShutdownCancelFilter)]
        self.assertEqual(1, len(installed))
        uvicorn.Config(app=lambda *a: None).configure_logging()
        self.assertIn(installed[0], self.logger.filters)

    def test_the_cancelled_stream_becomes_one_info_line(self) -> None:
        self.options_main_passes_to_uvicorn()
        record = self.emit(asyncio.CancelledError(self.CANCELLED))
        self.assertEqual("INFO", record.levelname)
        self.assertIsNone(record.exc_info)
        self.assertIn("grace period", record.getMessage())

    def test_any_other_error_keeps_its_traceback(self) -> None:
        self.options_main_passes_to_uvicorn()
        for exc in (asyncio.CancelledError("cancelled by a client"), RuntimeError(self.CANCELLED)):
            with self.subTest(exc=repr(exc)):
                record = self.emit(exc)
                self.assertEqual("ERROR", record.levelname)
                self.assertIs(exc, record.exc_info[1])

    @staticmethod
    def options_main_passes_to_uvicorn() -> None:
        with patch.object(cli.uvicorn, "run"), patch.object(cli, "create_http_app", return_value=object()):
            cli.main(["--transport", "http"], {}, app_factory=lambda: None)


if __name__ == "__main__":
    unittest.main()
