"""ops/uptime_check.py: the production uptime check and its systemd units."""

from __future__ import annotations

import ast
import http.client
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from test_mcp_deployment import ROOT, unit

from app.config import Config
from ops import uptime_check as uptime

NOW = datetime(2026, 12, 23, 9, 30, tzinfo=timezone.utc)
ENV = {"MAIL_USERNAME": "qms@example.com", "MAIL_PASSWORD": "app-password",
       "MAIL_DEFAULT_SENDER": "qms@example.com", "UPTIME_ALERT_TO": "ops@example.com, boss@example.com",
       "UPTIME_WEB_URL": "http://web.test", "UPTIME_MCP_URL": "http://mcp.test/mcp"}


class FakeSMTP:
    """Records what a run sends instead of talking to a mail server."""

    sent: list = []
    fail = False

    def __init__(self, host, port, timeout):
        self.address = (host, port)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context):
        self.tls = True

    def login(self, username, password):
        self.credentials = (username, password)

    def send_message(self, message):
        if FakeSMTP.fail:
            raise OSError("connection refused")
        FakeSMTP.sent.append((self.address, self.tls, self.credentials, message))


class FakeResponse:
    def __init__(self, status, headers=None):
        self.status, self.headers = status, headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def systemctl(states):
    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 3, stdout="\n".join(states) + "\n", stderr="")
    return run


def open_url(login=200, mcp=(401, "Bearer")):
    def opener(request, timeout):
        if request.full_url.endswith("/login"):
            return FakeResponse(login)
        status, scheme = mcp
        if status >= 400:
            raise uptime.urllib.error.HTTPError(request.full_url, status, "x", {"WWW-Authenticate": scheme}, None)
        return FakeResponse(status)
    return opener


ACTIVE = ["active"] * 4
DOWN = ["activating"] * 4


class Base(unittest.TestCase):
    def setUp(self) -> None:
        FakeSMTP.sent, FakeSMTP.fail = [], False
        self.directory = tempfile.TemporaryDirectory()
        self.state = Path(self.directory.name) / "state.json"

    def tearDown(self) -> None:
        self.directory.cleanup()

    def run_once(self, states=ACTIVE, opener=None, env=ENV, argv=()):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = uptime.main(["--state-file", str(self.state), *argv], dict(env), run=systemctl(states),
                               smtp_factory=FakeSMTP, open_url=opener or open_url(), now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def saved(self) -> dict:
        return json.loads(self.state.read_text(encoding="utf-8"))


class AlertTestCase(Base):
    def test_passing_checks_exit_0_and_send_nothing(self) -> None:
        code, out, _ = self.run_once()
        self.assertEqual((0, []), (code, FakeSMTP.sent))
        self.assertEqual(6, out.count("OK  "))
        self.assertEqual({"failures": 0, "alerted": False, "failing_since": None}, self.saved())

    def test_one_failing_run_is_not_alerted_yet(self) -> None:
        code, out, _ = self.run_once(DOWN)
        self.assertEqual((1, []), (code, FakeSMTP.sent))
        self.assertIn("FAIL unidad iso9001: activating", out)
        self.assertEqual((1, False), (self.saved()["failures"], self.saved()["alerted"]))

    def test_the_second_failing_run_in_a_row_sends_one_alert_listing_the_failures(self) -> None:
        self.run_once(DOWN)
        code, out, _ = self.run_once(DOWN, open_url(login=502))
        self.assertEqual(1, code)
        (address, tls, credentials, message), = FakeSMTP.sent
        self.assertEqual(((Config.MAIL_SERVER, Config.MAIL_PORT), True), (address, tls))
        self.assertEqual(("qms@example.com", "app-password"), credentials)
        self.assertEqual("ops@example.com, boss@example.com", message["To"])
        self.assertIn("Fallo en producción", message["Subject"])
        body = message.get_content()
        for expected in ("- unidad iso9001-mcp: activating", "- http://web.test/login: respondió 502, se esperaba 200"):
            self.assertIn(expected, body)
        self.assertIn("failure mail sent to ops@example.com, boss@example.com", out)
        saved = self.saved()
        self.assertEqual((2, True), (saved["failures"], saved["alerted"]))
        self.assertTrue(saved["failing_since"].startswith("2026-12-23 "))

    def test_further_failing_runs_send_no_more_alerts(self) -> None:
        for _ in range(4):
            self.run_once(DOWN)
        self.assertEqual(1, len(FakeSMTP.sent))
        self.assertEqual(4, self.saved()["failures"])

    def test_recovery_after_an_alert_sends_one_recovery_mail_and_resets(self) -> None:
        self.run_once(DOWN)
        self.run_once(DOWN)
        code, out, _ = self.run_once()
        self.assertEqual(0, code)
        self.assertEqual(2, len(FakeSMTP.sent))
        message = FakeSMTP.sent[-1][3]
        self.assertIn("Producción recuperada", message["Subject"])
        self.assertIn("fallaban desde", message.get_content())
        self.assertEqual({"failures": 0, "alerted": False, "failing_since": None}, self.saved())
        self.run_once()
        self.assertEqual(2, len(FakeSMTP.sent))

    def test_a_single_failing_run_that_recovers_sends_nothing(self) -> None:
        self.run_once(DOWN)
        self.run_once()
        self.assertEqual([], FakeSMTP.sent)

    def test_an_alert_that_cannot_be_sent_is_retried_on_the_next_run(self) -> None:
        self.run_once(DOWN)
        FakeSMTP.fail = True
        code, _, err = self.run_once(DOWN)
        self.assertEqual(2, code)
        self.assertIn("the failure mail was not sent, retrying next run", err)
        self.assertEqual((2, False), (self.saved()["failures"], self.saved()["alerted"]))
        FakeSMTP.fail = False
        self.run_once(DOWN)
        self.assertEqual(1, len(FakeSMTP.sent))
        self.assertTrue(self.saved()["alerted"])

    def test_a_recovery_mail_that_cannot_be_sent_is_retried(self) -> None:
        self.run_once(DOWN)
        self.run_once(DOWN)
        FakeSMTP.fail = True
        self.assertEqual(2, self.run_once()[0])
        self.assertTrue(self.saved()["alerted"])
        self.assertIsNotNone(self.saved()["failing_since"])
        FakeSMTP.fail = False
        self.run_once()
        self.assertIn("Producción recuperada", FakeSMTP.sent[-1][3]["Subject"])

    def test_without_recipients_or_credentials_an_owed_alert_exits_2(self) -> None:
        for missing in ("MAIL_PASSWORD", "MAIL_USERNAME"):
            with self.subTest(missing=missing):
                self.state.unlink(missing_ok=True)
                env = {key: value for key, value in ENV.items() if key != missing}
                self.run_once(DOWN, env=env)
                code, _, err = self.run_once(DOWN, env=env)
                self.assertEqual(2, code)
                self.assertIn("MAIL_USERNAME and MAIL_PASSWORD", err)

    def test_recipients_default_to_the_application_sender(self) -> None:
        env = {key: value for key, value in ENV.items() if key != "UPTIME_ALERT_TO"}
        self.run_once(DOWN, env=env)
        self.run_once(DOWN, env=env)
        self.assertEqual("qms@example.com", FakeSMTP.sent[0][3]["To"])

    def test_test_mail_sends_the_current_result_without_touching_the_state(self) -> None:
        code, out, _ = self.run_once(argv=["--test-mail"])
        self.assertEqual(0, code)
        self.assertIn("Prueba del aviso", FakeSMTP.sent[0][3]["Subject"])
        self.assertIn("test mail sent to ops@example.com", out)
        self.assertFalse(self.state.exists())

    def test_an_env_file_supplies_the_settings_like_systemd_reads_it(self) -> None:
        env_file = Path(self.directory.name) / ".env"
        env_file.write_text("# comment\n\nMAIL_USERNAME=qms@example.com\nMAIL_PASSWORD='app password'\n"
                            'UPTIME_ALERT_TO = "ops@example.com"\nUPTIME_WEB_URL=http://web.test\n'
                            "UPTIME_MCP_URL=http://mcp.test/mcp\n", encoding="utf-8")
        code, out, _ = self.run_once(env={}, argv=["--env-file", str(env_file), "--test-mail"])
        self.assertEqual(0, code)
        (_, _, credentials, message), = FakeSMTP.sent
        self.assertEqual(("qms@example.com", "app password"), credentials)
        self.assertEqual("ops@example.com", message["To"])
        self.assertEqual(2, self.run_once(env={}, argv=["--env-file", str(env_file) + ".missing"])[0])

    def test_a_malformed_answer_counts_as_a_failure_instead_of_crashing(self) -> None:
        def broken(request, timeout):
            raise http.client.BadStatusLine("garbage")
        self.run_once(opener=broken)
        code, out, _ = self.run_once(opener=broken)
        self.assertEqual(1, code)
        self.assertIn("FAIL http://web.test/login: sin respuesta (BadStatusLine", out)
        self.assertEqual(1, len(FakeSMTP.sent))

    def test_a_url_without_a_scheme_counts_as_a_failure_instead_of_crashing(self) -> None:
        code, out, _ = self.run_once(env=ENV | {"UPTIME_WEB_URL": "web.test"}, opener=None)
        self.assertEqual(1, code)
        self.assertIn("FAIL web.test/login: sin respuesta (ValueError", out)
        self.assertEqual(1, self.saved()["failures"])

    def test_an_unreadable_state_file_starts_from_scratch(self) -> None:
        self.state.write_text("{not json", encoding="utf-8")
        self.assertEqual(1, self.run_once(DOWN)[0])
        self.assertEqual(1, self.saved()["failures"])


class ChecksTestCase(unittest.TestCase):
    def test_each_unit_that_is_not_active_fails(self) -> None:
        results = uptime.check_units(uptime.UNITS, systemctl(["active", "failed", "active", "inactive"]))
        self.assertEqual([True, False, True, False], [result.ok for result in results])
        self.assertEqual("unidad iso9001-celery-worker", results[1].name)

    def test_missing_systemctl_output_fails_every_unit(self) -> None:
        def broken(argv, **kwargs):
            raise FileNotFoundError("systemctl")
        self.assertFalse(any(result.ok for result in uptime.check_units(uptime.UNITS, broken)))
        self.assertFalse(any(result.ok for result in uptime.check_units(uptime.UNITS, systemctl([]))))

    def test_mcp_must_answer_401_with_a_bearer_challenge(self) -> None:
        cases = {(401, "Bearer"): True, (401, "Basic"): False, (200, ""): False, (503, ""): False}
        for (status, scheme), ok in cases.items():
            with self.subTest(status=status, scheme=scheme):
                result = uptime.check_http("mcp", "http://mcp.test/mcp", 401, True, open_url(mcp=(status, scheme)))
                self.assertEqual(ok, result.ok, result.detail)

    def test_real_http_answers_and_an_unreachable_port(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/login":
                    self.send_response(200)
                else:
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Bearer realm="mcp"')
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        opener = uptime.urllib.request.build_opener(uptime.urllib.request.ProxyHandler({})).open
        self.assertTrue(uptime.check_http("web", f"http://127.0.0.1:{port}/login", 200, False, opener).ok)
        self.assertTrue(uptime.check_http("mcp", f"http://127.0.0.1:{port}/mcp", 401, True, opener).ok)
        server.shutdown()
        server.server_close()
        down = uptime.check_http("web", f"http://127.0.0.1:{port}/login", 200, False, opener)
        self.assertFalse(down.ok)
        self.assertIn("sin respuesta", down.detail)


class ConfigurationTestCase(unittest.TestCase):
    def test_the_web_url_follows_gunicorn_bind_unless_set(self) -> None:
        cases = {"": "http://127.0.0.1:5000", "0.0.0.0:5000": "http://127.0.0.1:5000",
                 "172.18.0.1:5000": "http://172.18.0.1:5000", "[::]:8000": "http://127.0.0.1:8000"}
        for bind, expected in cases.items():
            with self.subTest(bind=bind):
                self.assertEqual(expected, uptime.web_url({"GUNICORN_BIND": bind}))
        self.assertEqual("http://qms.test", uptime.web_url({"GUNICORN_BIND": "unix:/s", "UPTIME_WEB_URL": "http://qms.test/"}))
        with self.assertRaises(uptime.ConfigError):
            uptime.web_url({"GUNICORN_BIND": "unix:/run/gunicorn.sock"})

    def test_the_mcp_url_follows_mcp_host_and_port_unless_set(self) -> None:
        self.assertEqual("http://127.0.0.1:8765/mcp", uptime.mcp_url({}))
        self.assertEqual("http://172.18.0.1:9000/mcp", uptime.mcp_url({"MCP_HOST": "172.18.0.1", "MCP_PORT": "9000"}))
        self.assertEqual("http://x.test/mcp", uptime.mcp_url({"UPTIME_MCP_URL": "http://x.test/mcp", "MCP_PORT": "1"}))
        for host, expected in {"0.0.0.0": "127.0.0.1", "::": "127.0.0.1", "fd00::1": "[fd00::1]",
                               "[fd00::1]": "[fd00::1]"}.items():
            with self.subTest(host=host):
                self.assertEqual(f"http://{expected}:8765/mcp", uptime.mcp_url({"MCP_HOST": host}))

    def test_an_unusable_bind_exits_2(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = uptime.main(["--state-file", "/nonexistent/state.json"], {"GUNICORN_BIND": "unix:/s"},
                               run=systemctl(ACTIVE), smtp_factory=FakeSMTP, open_url=open_url(), now=lambda: NOW)
        self.assertEqual(2, code)
        self.assertIn("set UPTIME_WEB_URL", err.getvalue())

    def test_the_mail_server_is_the_applications(self) -> None:
        self.assertEqual((Config.MAIL_SERVER, Config.MAIL_PORT, True),
                         (uptime.SMTP_HOST, uptime.SMTP_PORT, Config.MAIL_USE_TLS))

    def test_the_state_file_lives_in_the_systemd_state_directory(self) -> None:
        self.assertEqual(Path("/var/lib/iso9001-uptime/state.json"),
                         uptime.state_path(None, {"STATE_DIRECTORY": "/var/lib/iso9001-uptime"}))


class DeploymentTestCase(unittest.TestCase):
    def test_the_script_imports_only_the_standard_library(self) -> None:
        tree = ast.parse((ROOT / "ops" / "uptime_check.py").read_text(encoding="utf-8"))
        modules = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                   for alias in node.names}
        modules |= {node.module.split(".")[0] for node in ast.walk(tree)
                    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0}
        self.assertEqual(set(), modules - set(sys.stdlib_module_names) - {"__future__"})

    def test_the_service_runs_the_script_with_the_system_python(self) -> None:
        service = unit("iso9001-uptime.service")["Service"]
        self.assertEqual("oneshot", service["Type"])
        self.assertEqual("/usr/bin/python3 /home/dcm/work/iso9001/ops/uptime_check.py", service["ExecStart"])
        self.assertNotIn("venv", service["ExecStart"])
        web = unit("iso9001.service")["Service"]
        for key in ("User", "WorkingDirectory", "EnvironmentFile"):
            self.assertEqual(web[key], service[key])
        self.assertEqual("iso9001-uptime", service["StateDirectory"])

    def test_the_timer_runs_the_check_every_5_minutes(self) -> None:
        timer = unit("iso9001-uptime.timer")
        self.assertEqual("5min", timer["Timer"]["OnUnitActiveSec"])
        self.assertEqual("timers.target", timer["Install"]["WantedBy"])

    def test_the_checked_units_are_the_four_application_units(self) -> None:
        names = {path.stem for path in ROOT.glob("iso9001*.service")} - {"iso9001-uptime"}
        self.assertEqual(names, set(uptime.UNITS))

    def test_the_script_runs_as_an_isolated_file_outside_the_package(self) -> None:
        completed = subprocess.run([sys.executable, "-I", str(ROOT / "ops" / "uptime_check.py"), "--help"],
                                   capture_output=True, text=True, timeout=30)
        self.assertEqual(0, completed.returncode, completed.stderr)
        self.assertIn("--test-mail", completed.stdout)

    @unittest.skipUnless(Path("/usr/bin/python3").exists(), "no system Python at /usr/bin/python3")
    def test_the_system_python_the_unit_uses_runs_the_script_without_the_venv(self) -> None:
        completed = subprocess.run(["/usr/bin/python3", "-I", "-S", str(ROOT / "ops" / "uptime_check.py"), "--help"],
                                   capture_output=True, text=True, timeout=30)
        self.assertEqual(0, completed.returncode, completed.stderr)
        self.assertIn("--test-mail", completed.stdout)


if __name__ == "__main__":
    unittest.main()
