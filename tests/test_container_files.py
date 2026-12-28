"""Safety properties of the Docker Compose quick install.

The files are checked as text: the project has no YAML parser among its
dependencies. The compose file uses two-space indentation throughout.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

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
        for name in ("db", "db-password", "redis", "web", "worker", "beat", "mcp"):
            with self.subTest(service=name):
                self.assertIn("secrets-data:/run/iso9001:ro", self.mounts(name))
        self.assertEqual(self.mounts("secrets"), ["secrets-data:/run/iso9001"])
        names = [line.strip().rstrip(":") for line in self.services if re.match(r"  \S", line)]
        expected = ["beat", "db", "db-password", "mcp", "redis", "secrets", "web", "worker"]
        self.assertEqual(sorted(names), expected)

    def test_no_redis_url_without_credentials(self) -> None:
        self.assertNotRegex("\n".join(code_lines(self.text)), r"redis://(?![^/\s]*@)")

    def test_web_has_time_to_finish_its_requests(self) -> None:
        graceful = re.search(r"^graceful_timeout = (\d+)", read("gunicorn.conf.py"), re.MULTILINE)
        period = re.search(r"stop_grace_period: (\d+)s", "\n".join(self.service("web")))
        self.assertIsNotNone(period, "web sets no stop_grace_period")
        self.assertGreater(int(period.group(1)), int(graceful.group(1)))


class SecretsGeneratorTestCase(ComposeCase):
    """Runs the generator embedded in compose.yaml on a temporary directory."""

    NAMES = ("postgres_password", "redis_password", "redis.conf")

    def setUp(self) -> None:
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def generate(self, **env: str) -> None:
        body = block(self.service("secrets"), "command", 4)[1:]
        source = textwrap.dedent("\n".join(body)).replace("/run/iso9001", str(self.directory))
        # The group of redis.conf cannot be assigned outside the container.
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("os.chown"), mock.patch("builtins.print"):
            exec(compile(source, "secrets", "exec"), {})

    def contents(self) -> dict[str, str]:
        paths = ((name, self.directory / name) for name in self.NAMES)
        return {name: path.read_text() for name, path in paths if path.exists()}

    def listing(self) -> list[str]:
        return sorted(path.name for path in self.directory.iterdir())

    def empty(self, name: str) -> None:
        (self.directory / name).chmod(0o600)
        (self.directory / name).write_text("")

    def test_generates_once_and_the_file_wins(self) -> None:
        self.generate()
        first = self.contents()
        self.generate(POSTGRES_PASSWORD="other")
        self.assertEqual(self.contents(), first)
        self.assertRegex(first["postgres_password"], r"^[0-9a-f]{64}$")
        self.assertEqual(first["redis.conf"], f"requirepass {first['redis_password']}\n")
        modes = [stat.S_IMODE((self.directory / name).stat().st_mode) for name in self.NAMES]
        self.assertEqual(modes, [0o400, 0o400, 0o440])

    def test_an_interrupted_run_leaves_each_file_complete_or_absent(self) -> None:
        real = os.replace
        for step in (1, 2, 3):
            with self.subTest(step=step):
                for path in self.directory.iterdir():
                    path.unlink()
                calls: list[int] = []

                def replace(*args):
                    calls.append(1)
                    if len(calls) == step:
                        raise KeyboardInterrupt
                    real(*args)

                with mock.patch("os.replace", replace), self.assertRaises(KeyboardInterrupt):
                    self.generate()
                self.assertEqual(list(self.contents()), list(self.NAMES[: step - 1]))
                self.generate()
                self.assertEqual(self.listing(), sorted(self.NAMES))

    def test_an_empty_file_counts_as_absent(self) -> None:
        # An empty redis.conf would start Redis with no password.
        self.generate()
        for name in self.NAMES:
            with self.subTest(file=name):
                self.empty(name)
                self.generate()
                files = self.contents()
                self.assertTrue(files[name])
                self.assertEqual(files["redis.conf"], f"requirepass {files['redis_password']}\n")

    def test_each_file_is_on_disk_before_it_gets_its_name(self) -> None:
        events: list[str] = []
        fsync, replace = os.fsync, os.replace
        with mock.patch("os.fsync", lambda fd: (events.append("fsync"), fsync(fd))), \
                mock.patch("os.replace", lambda *a: (events.append("replace"), replace(*a))):
            self.generate()
        self.assertEqual(events, ["fsync", "replace"] * len(self.NAMES))

    def test_temporary_files_of_an_interrupted_run_are_removed(self) -> None:
        (self.directory / "tmpleftover").write_text("half a password")
        self.generate()
        self.assertEqual(self.listing(), sorted(self.NAMES))


class DatabasePasswordTestCase(ComposeCase):
    """PostgreSQL reads its password file only when it creates the data volume.

    A data volume older than its password file would lock the application out,
    so db-password gives the role the stored password on every start.
    """

    def apply(self, password: str | None, psql_status: int = 0) -> tuple[int, Path]:
        """Runs the command of db-password against a stand-in psql."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        if password is not None:
            (directory / "postgres_password").write_text(password)
        psql = directory / "psql"
        psql.write_text(
            "#!/bin/sh\n"
            f'printf "%s\\n" "$@" > {directory}/arguments\n'
            f"cat > {directory}/input\n"
            f"exit {psql_status}\n"
        )
        psql.chmod(0o755)
        body = block(self.service("db-password"), "command", 4)[1:]
        script = textwrap.dedent("\n".join(body)).replace("/run/iso9001", str(directory))
        env = {"PATH": f"{directory}:{os.environ['PATH']}"}
        return subprocess.run(["sh", "-c", script], env=env, capture_output=True).returncode, directory

    def test_psql_reads_the_password_itself(self) -> None:
        # A command line is visible to every account of the host.
        status, directory = self.apply("stored secret")
        self.assertEqual(status, 0)
        self.assertNotIn("stored secret", (directory / "arguments").read_text())
        statements = (directory / "input").read_text()
        self.assertNotIn("stored secret", statements)
        self.assertIn(f"\\set password `cat {directory}/postgres_password`", statements)
        self.assertIn("ALTER ROLE iso9001 PASSWORD :'password';", statements)

    def test_an_empty_password_is_never_applied(self) -> None:
        # PostgreSQL would clear the password of the role.
        for password in ("", None):
            with self.subTest(password=password):
                status, directory = self.apply(password)
                self.assertNotEqual(status, 0)
                self.assertFalse((directory / "arguments").exists())

    def test_a_refused_change_stops_the_start(self) -> None:
        status, _ = self.apply("stored secret", psql_status=3)
        self.assertNotEqual(status, 0)

    def test_it_needs_no_earlier_password(self) -> None:
        # Inside the network of db, the image trusts connections from 127.0.0.1.
        self.assertIn("network_mode: service:db", [line.strip() for line in self.service("db-password")])
        _, directory = self.apply("stored secret")
        arguments = (directory / "arguments").read_text().splitlines()
        self.assertEqual(arguments[arguments.index("-h") + 1], "127.0.0.1")

    def test_it_runs_between_a_healthy_database_and_web(self) -> None:
        service = self.service("db-password")
        self.assertIn('restart: "no"', [line.strip() for line in service])
        database = block(block(service, "depends_on", 4), "db", 6)
        self.assertIn("service_healthy", " ".join(database))
        web = block(block(self.service("web"), "depends_on", 4), "db-password", 6)
        self.assertIn("service_completed_successfully", " ".join(web))


class RedisServiceTestCase(ComposeCase):
    def health_check(self, server: str) -> int:
        """Exit status of the health check against a stand-in redis-cli."""
        line = block(self.service("redis"), "healthcheck", 4)
        script = next(item.strip() for item in line if item.strip().startswith("- test "))
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "redis_password").write_text("right")
            cli = Path(directory, "redis-cli")
            cli.write_text(
                "#!/bin/sh\n"
                f'if [ {server} = open ] || [ "${{REDISCLI_AUTH:-}}" = right ]; then echo PONG\n'
                "else echo 'NOAUTH Authentication required.'; fi\n"
            )
            cli.chmod(0o755)
            command = script.removeprefix("- ").replace("$$", "$").replace("/run/iso9001", directory)
            env = {"PATH": f"{directory}:{os.environ['PATH']}"}
            return subprocess.run(["sh", "-c", command], env=env, capture_output=True).returncode

    def test_the_health_check_accepts_a_protected_redis(self) -> None:
        self.assertEqual(self.health_check("protected"), 0)

    def test_the_health_check_rejects_an_open_redis(self) -> None:
        self.assertNotEqual(self.health_check("open"), 0)

    def test_redis_data_stays_in_memory(self) -> None:
        # The image declares a volume for /data: without this, every `down`
        # leaves an unnamed volume behind.
        items = block(self.service("redis"), "tmpfs", 4)
        self.assertIn("- /data", [item.strip() for item in items])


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
