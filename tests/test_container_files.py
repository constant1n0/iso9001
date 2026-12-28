"""Safety properties of the Docker Compose quick install.

The files are checked as text: the project has no YAML parser among its
dependencies. The compose file uses two-space indentation throughout.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def code_lines(text: str) -> list[str]:
    """The lines that are not blank and not comments."""
    return [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def block(lines: list[str], key: str, indent: int) -> list[str]:
    """The lines nested under ``key:`` found at ``indent`` spaces."""
    header = re.compile(rf"^ {{{indent}}}{re.escape(key)}:")
    for start, line in enumerate(lines):
        if header.match(line):
            body = []
            for inner in lines[start + 1:]:
                if len(inner) - len(inner.lstrip()) <= indent:
                    break
                body.append(inner)
            return body
    return []


def with_defaults(value: str) -> str:
    """What Compose interpolates when the operator sets no variable."""
    return re.sub(r"\$\{[A-Z0-9_]+(?::-([^}]*))?\}", lambda m: m.group(1) or "", value)


class ComposeCase(unittest.TestCase):
    """Access to the services of compose.yaml; it holds no test of its own."""

    def setUp(self) -> None:
        self.text = read("compose.yaml")
        self.services = block(code_lines(self.text), "services", 0)

    def service(self, name: str) -> list[str]:
        body = block(self.services, name, 2)
        self.assertTrue(body, f"service {name} is missing")
        return body

    def published(self, name: str) -> list[str]:
        items = block(self.service(name), "ports", 4)
        return [with_defaults(item.strip().removeprefix("- ").strip("\"'")) for item in items]

class ComposeFileTestCase(ComposeCase):
    def test_database_and_redis_publish_no_port(self) -> None:
        for name in ("db", "redis"):
            with self.subTest(service=name):
                self.assertFalse([l for l in self.service(name) if re.match(r"\s+(ports|network_mode):", l)])

    def test_published_ports_stay_on_the_host_by_default(self) -> None:
        self.assertEqual(self.published("web"), ["127.0.0.1:8000:5000"])
        self.assertEqual(self.published("mcp"), ["127.0.0.1:8765:8765"])

    def test_dependents_start_only_after_web_is_healthy(self) -> None:
        # Only web may generate the secret key and run the migrations.
        for name in ("worker", "beat", "mcp"):
            with self.subTest(service=name):
                web = block(block(self.service(name), "depends_on", 4), "web", 6)
                self.assertIn("service_healthy", " ".join(web))

    def test_a_developer_env_file_cannot_leak_into_the_stack(self) -> None:
        names = set(re.findall(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)", "\n".join(code_lines(self.text))))
        allowed = {n for n in names if n.startswith("ISO9001_")} | {"POSTGRES_PASSWORD"}
        self.assertEqual(names - allowed, set())


class CredentialsTestCase(ComposeCase):
    """No credential of the quick install has a known default."""

    def lines_of(self, name: str, key: str) -> str:
        return "\n".join(block(self.service(name), key, 4))

    def mounts(self, name: str) -> list[str]:
        items = block(self.service(name), "volumes", 4)
        if not items and any(line.strip() == "<<: *app" for line in self.service(name)):
            items = block(block(code_lines(self.text), "x-app", 0), "volumes", 2)
        return [item.strip().removeprefix("- ") for item in items]

    def test_no_password_literal_or_default(self) -> None:
        code = "\n".join(code_lines(self.text))
        self.assertNotIn("iso9001-internal-only", self.text)
        for default in re.findall(r"\$\{POSTGRES_PASSWORD:?-([^}]*)\}", code):
            self.assertEqual(default, "")
        for value in re.findall(r"\bPOSTGRES_PASSWORD: *(\S+)", code):
            self.assertEqual(value, "${POSTGRES_PASSWORD:-}")

    def test_the_database_reads_its_password_from_a_file(self) -> None:
        environment = self.lines_of("db", "environment")
        self.assertIn("POSTGRES_PASSWORD_FILE: /run/iso9001/postgres_password", environment)
        self.assertNotRegex(environment, r"POSTGRES_PASSWORD:")

    def test_redis_requires_the_password(self) -> None:
        self.assertIn('command: ["redis-server", "/run/iso9001/redis.conf"]', "\n".join(self.service("redis")))
        self.assertIn("requirepass", self.lines_of("secrets", "command"))
        check = self.lines_of("redis", "healthcheck")
        self.assertIn('REDISCLI_AUTH="$$(cat /run/iso9001/redis_password)"', check)
        self.assertIn("= PONG", check)

    def test_database_and_redis_wait_for_the_secrets(self) -> None:
        for name in ("db", "redis"):
            with self.subTest(service=name):
                waited = block(block(self.service(name), "depends_on", 4), "secrets", 6)
                self.assertIn("service_completed_successfully", " ".join(waited))

    def test_only_the_secrets_service_can_write_the_passwords(self) -> None:
        for name in ("db", "redis", "web", "worker", "beat", "mcp"):
            with self.subTest(service=name):
                self.assertIn("secrets-data:/run/iso9001:ro", self.mounts(name))
        self.assertEqual(self.mounts("secrets"), ["secrets-data:/run/iso9001"])
        names = [line.strip().rstrip(":") for line in self.services if re.match(r"  \S", line)]
        self.assertEqual(sorted(names), ["beat", "db", "mcp", "redis", "secrets", "web", "worker"])

    def test_no_redis_url_without_credentials(self) -> None:
        self.assertNotRegex("\n".join(code_lines(self.text)), r"redis://(?![^/\s]*@)")

    def test_web_has_time_to_finish_its_requests(self) -> None:
        graceful = re.search(r"^graceful_timeout = (\d+)", read("gunicorn.conf.py"), re.MULTILINE)
        period = re.search(r"stop_grace_period: (\d+)s", "\n".join(self.service("web")))
        self.assertIsNotNone(period, "web sets no stop_grace_period")
        self.assertGreater(int(period.group(1)), int(graceful.group(1)))


class ImageTestCase(unittest.TestCase):
    FILES = ("compose.yaml", "Dockerfile", "docker/entrypoint.sh")

    def test_debug_mode_is_never_mentioned(self) -> None:
        for name in self.FILES:
            with self.subTest(file=name):
                self.assertNotIn("FLASK_DEBUG", read(name))

    def test_no_literal_secret_key(self) -> None:
        # An assignment (KEY=value, KEY: value, ENV KEY value), not ${KEY:-}.
        assignment = re.compile(r"(?:\bENV\s+SECRET_KEY\s+|(?<![{$])\bSECRET_KEY\s*[:=]\s*)(\S+)")
        for name in self.FILES:
            for line in code_lines(read(name)):
                found = assignment.search(line)
                if not found:
                    continue
                with self.subTest(file=name, line=line.strip()):
                    # Only a variable with an empty default, or a command substitution.
                    self.assertRegex(found.group(1).strip("\"'"), r"^(\$\{[A-Z0-9_]+(:-)?\}$|\$\()")

    def test_the_image_runs_as_a_non_root_user(self) -> None:
        users = re.findall(r"^USER\s+(\S+)", read("Dockerfile"), re.MULTILINE)
        self.assertTrue(users, "the Dockerfile sets no USER")
        self.assertNotIn(users[-1].split(":")[0], ("root", "0"))

    def test_flask_in_a_running_container_goes_through_the_entrypoint(self) -> None:
        # `docker compose exec` skips the entrypoint; without the link first on
        # PATH, create-admin would run with no SECRET_KEY or DATABASE_URI.
        dockerfile = read("Dockerfile")
        self.assertIn("ln -s /app/docker/entrypoint.sh /usr/local/sbin/flask", dockerfile)
        self.assertRegex(dockerfile, r"PATH=/usr/local/sbin:\$PATH")

    def test_env_files_stay_out_of_the_build_context(self) -> None:
        patterns = code_lines(read(".dockerignore"))
        for pattern in ("**/.env", "**/.env.*"):
            self.assertIn(pattern, patterns)
        self.assertFalse([p for p in patterns if p.startswith("!") and ".env" in p])

class IndependentProbesTestCase(unittest.TestCase):
    """Probes of the independent verification, kept as regression tests."""

    def test_runtime_and_tracking_directories_stay_out_of_the_build_context(self) -> None:
        patterns = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        for name in (".git", "venv", "instance", "logs", "odd", ".atl", ".codegraph"):
            self.assertIn(name, patterns)

    def test_compose_files_stay_out_of_the_build_context(self) -> None:
        """The guide tells operators to keep extra settings in a compose override."""
        patterns = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        for name in ("compose*.yaml", "compose*.yml"):
            self.assertIn(name, patterns)

    def test_the_web_health_check_waits_for_the_migrations(self) -> None:
        text = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("start_period: 300s", text)

    def test_compose_sends_the_gunicorn_logs_to_the_container_output(self) -> None:
        text = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        for name in ("GUNICORN_ACCESS_LOG", "GUNICORN_ERROR_LOG"):
            self.assertIn(f'{name}: "-"', text)


if __name__ == "__main__":
    unittest.main()
