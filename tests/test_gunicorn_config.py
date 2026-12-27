"""Gunicorn leaves proxy headers to the app's TRUSTED_PROXIES middleware."""

from __future__ import annotations

import json
import os
import runpy
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

CONFIG_PATH = Path(__file__).resolve().parents[1] / "gunicorn.conf.py"


class GunicornProxyTrustTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.config = runpy.run_path(str(CONFIG_PATH))

    def test_forwarded_headers_are_not_trusted_from_any_peer(self) -> None:
        # Gunicorn's default trusts only loopback; the app resolves the scheme
        # and the client address for the networks listed in TRUSTED_PROXIES.
        self.assertNotIn("*", str(self.config.get("forwarded_allow_ips", "")))

    def test_proxy_protocol_is_not_trusted_from_any_peer(self) -> None:
        self.assertNotIn("*", str(self.config.get("proxy_allow_ips", "")))


PATH_VARIABLES = ("GUNICORN_ACCESS_LOG", "GUNICORN_ERROR_LOG", "GUNICORN_PID_FILE")


def load_config(**overrides: str) -> dict:
    """Load the real configuration with only ``overrides`` among PATH_VARIABLES."""
    environ = {k: v for k, v in os.environ.items() if k not in PATH_VARIABLES}
    with patch.dict(os.environ, {**environ, **overrides}, clear=True):
        return runpy.run_path(str(CONFIG_PATH))


class GunicornPathTestCase(unittest.TestCase):
    """Log and PID paths follow the checkout and can be overridden."""

    def test_default_paths_resolve_next_to_the_configuration_file(self) -> None:
        config = load_config()
        root = CONFIG_PATH.parent
        self.assertEqual(config["accesslog"], str(root / "logs" / "gunicorn-access.log"))
        self.assertEqual(config["errorlog"], str(root / "logs" / "gunicorn-error.log"))
        self.assertEqual(config["pidfile"], str(root / "gunicorn.pid"))

    def test_each_variable_overrides_its_setting_only(self) -> None:
        defaults = load_config()
        settings = dict(zip(PATH_VARIABLES, ("accesslog", "errorlog", "pidfile")))
        for variable, setting in settings.items():
            with self.subTest(variable=variable):
                config = load_config(**{variable: "/tmp/override"})
                self.assertEqual(config[setting], "/tmp/override")
                for other in settings.values():
                    if other != setting:
                        self.assertEqual(config[other], defaults[other])

    def test_a_dash_sends_both_logs_to_the_process_output(self) -> None:
        config = load_config(GUNICORN_ACCESS_LOG="-", GUNICORN_ERROR_LOG="-")
        self.assertEqual(config["accesslog"], "-")
        self.assertEqual(config["errorlog"], "-")

class GunicornServiceLoadTestCase(unittest.TestCase):
    """The way iso9001.service loads the file: from its directory, by relative name."""

    def test_a_relative_path_and_empty_variables_give_absolute_defaults(self) -> None:
        root = CONFIG_PATH.parent
        code = (
            "import json, runpy; settings = runpy.run_path('gunicorn.conf.py'); "
            "print(json.dumps([settings[name] for name in "
            "('accesslog', 'errorlog', 'pidfile')]))"
        )
        environment = dict(
            os.environ, GUNICORN_ACCESS_LOG="", GUNICORN_ERROR_LOG="", GUNICORN_PID_FILE="")
        output = subprocess.run(
            [sys.executable, "-c", code], cwd=root, env=environment,
            capture_output=True, text=True, check=True).stdout
        self.assertEqual(
            [str(root / "logs" / "gunicorn-access.log"),
             str(root / "logs" / "gunicorn-error.log"),
             str(root / "gunicorn.pid")],
            json.loads(output))


if __name__ == "__main__":
    unittest.main()
