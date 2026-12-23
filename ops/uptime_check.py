"""Uptime check for the production host, run every 5 minutes by ``iso9001-uptime.timer``.

It uses only the standard library and the system Python, never the
application's virtual environment, so it keeps working when that environment
breaks (as when an OS upgrade removed its interpreter and every service
crash-looped unnoticed for 12 days).

Each run checks that the four units are active, that ``/login`` answers 200 and
that ``/mcp`` answers 401 with ``WWW-Authenticate: Bearer``. After
``FAILURES_BEFORE_ALERT`` failing runs in a row it emails one alert, and one
more when every check passes again; a mail that cannot be sent is retried on
the next run. Results go to standard output (the journal).

Environment (the unit loads the application's ``.env``):

- ``UPTIME_ALERT_TO``: comma-separated recipients; defaults to ``MAIL_DEFAULT_SENDER``.
- ``MAIL_USERNAME`` / ``MAIL_PASSWORD`` / ``MAIL_DEFAULT_SENDER``: the
  application's SMTP account (server and port as in ``app/config.py``).
- ``UPTIME_WEB_URL``: base URL of the web application; defaults to the address
  in ``GUNICORN_BIND`` (``0.0.0.0`` is checked on ``127.0.0.1``).
- ``UPTIME_MCP_URL``: URL of the MCP endpoint; defaults to
  ``http://<MCP_HOST>:<MCP_PORT>/mcp`` (``127.0.0.1:8765``).
- ``STATE_DIRECTORY``: set by systemd's ``StateDirectory=``; holds the state file.
"""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from email.message import EmailMessage
from itertools import zip_longest
from pathlib import Path

UNITS = ("iso9001", "iso9001-celery-worker", "iso9001-celery-beat", "iso9001-mcp")
# The application's mail server (app/config.py: MAIL_SERVER, MAIL_PORT, MAIL_USE_TLS).
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
# Two runs 5 minutes apart: a restart during a deploy does not raise an alert.
FAILURES_BEFORE_ALERT = 2
TIMEOUT_SECONDS = 10
STATE_FILE_NAME = "state.json"


class ConfigError(Exception):
    """The environment does not say where to look or whom to tell."""


@dataclass(frozen=True)
class Result:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class State:
    failures: int = 0
    alerted: bool = False
    failing_since: str | None = None


def probe_host(host: str) -> str:
    """The address to probe for a listening host: wildcards mean this machine; IPv6 gets brackets."""
    if host in ("", "0.0.0.0", "::", "[::]"):
        return "127.0.0.1"
    if ":" in host and not host.startswith("["):
        return f"[{host}]"
    return host


def web_url(environ: Mapping[str, str]) -> str:
    if environ.get("UPTIME_WEB_URL", "").strip():
        return environ["UPTIME_WEB_URL"].strip().rstrip("/")
    bind = environ.get("GUNICORN_BIND", "").strip() or "0.0.0.0:5000"
    if bind.startswith("unix:") or ":" not in bind:
        raise ConfigError(f"GUNICORN_BIND={bind} is not host:port; set UPTIME_WEB_URL.")
    host, port = bind.rsplit(":", 1)
    return f"http://{probe_host(host)}:{port}"


def mcp_url(environ: Mapping[str, str]) -> str:
    if environ.get("UPTIME_MCP_URL", "").strip():
        return environ["UPTIME_MCP_URL"].strip()
    host = probe_host(environ.get("MCP_HOST", "").strip())
    port = environ.get("MCP_PORT", "").strip() or "8765"
    return f"http://{host}:{port}/mcp"


def recipients(environ: Mapping[str, str]) -> list[str]:
    listed = environ.get("UPTIME_ALERT_TO", "") or environ.get("MAIL_DEFAULT_SENDER", "")
    return [address.strip() for address in listed.split(",") if address.strip()]


def check_units(units: Sequence[str], run: Callable = subprocess.run) -> list[Result]:
    try:
        completed = run(["systemctl", "is-active", *units], capture_output=True, text=True,
                        timeout=TIMEOUT_SECONDS)
        states = completed.stdout.split()
    except (OSError, subprocess.SubprocessError) as error:
        states = [f"unknown ({error})"] * len(units)
    return [Result(f"unidad {unit}", state == "active", state)
            for unit, state in zip_longest(units, states[:len(units)], fillvalue="unknown")]


def check_http(name: str, url: str, status: int, bearer: bool, open_url: Callable) -> Result:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "iso9001-uptime"})
        with open_url(request, timeout=TIMEOUT_SECONDS) as response:
            got, headers = response.status, response.headers
    except urllib.error.HTTPError as error:
        got, headers = error.code, error.headers
    except Exception as error:
        # Not only URLError/OSError: a malformed answer raises http.client.HTTPException
        # and a bad URL ValueError; letting them escape would end the run before the
        # failure is counted, and the monitor would stay silent.
        reason = getattr(error, "reason", None) or error
        return Result(name, False, f"sin respuesta ({type(error).__name__}: {reason})")
    if got != status:
        return Result(name, False, f"respondió {got}, se esperaba {status}")
    if bearer and not (headers.get("WWW-Authenticate") or "").startswith("Bearer"):
        return Result(name, False, f"respondió {got} sin WWW-Authenticate: Bearer")
    return Result(name, True, f"respondió {got}")


def run_checks(environ: Mapping[str, str], run: Callable, open_url: Callable) -> list[Result]:
    web, mcp = web_url(environ), mcp_url(environ)
    return [*check_units(UNITS, run),
            check_http(f"{web}/login", f"{web}/login", 200, False, open_url),
            check_http(mcp, mcp, 401, True, open_url)]


def next_state(previous: State, failing: bool, now: str) -> tuple[State, str | None]:
    """The state after this run and the mail it owes: "failure", "recovery" or None."""
    if not failing:
        return State(), ("recovery" if previous.alerted else None)
    failures = previous.failures + 1
    since = previous.failing_since or now
    if not previous.alerted and failures >= FAILURES_BEFORE_ALERT:
        return State(failures, True, since), "failure"
    return State(failures, previous.alerted, since), None


def load_state(path: Path) -> State:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return State(int(data["failures"]), bool(data["alerted"]), data.get("failing_since"))
    except (OSError, ValueError, KeyError, TypeError):
        return State()


def save_state(path: Path, state: State) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(asdict(state)), encoding="utf-8")
    os.replace(temporary, path)


def compose(kind: str, results: Sequence[Result], state: State, previous: State,
            host: str, now: str) -> tuple[str, str]:
    failing = [result for result in results if not result.ok]
    lines = [f"Comprobación de disponibilidad del SGC ISO 9001 en {host}, {now}.", ""]
    if kind == "failure":
        subject = f"[ISO9001] Fallo en producción ({host}): {len(failing)} comprobaciones fallan"
        lines += [f"Fallan desde {state.failing_since} ({state.failures} comprobaciones seguidas):"]
        lines += [f"- {result.name}: {result.detail}" for result in failing]
        lines += ["", "No se enviará otro aviso hasta que todas las comprobaciones vuelvan a pasar.",
                  "Diagnóstico: journalctl -u <unidad>; véase docs/operaciones.md, "
                  "«Monitorización y registros»."]
    elif kind == "recovery":
        subject = f"[ISO9001] Producción recuperada ({host})"
        lines += [f"Todas las comprobaciones vuelven a pasar; fallaban desde {previous.failing_since}."]
    else:
        subject = f"[ISO9001] Prueba del aviso de disponibilidad ({host})"
        lines += ["Mensaje de prueba: el aviso de disponibilidad puede enviar correo."]
    lines += ["", "Resultado de esta comprobación:"]
    lines += [f"- {result.name}: {'correcto' if result.ok else 'FALLA'} ({result.detail})"
              for result in results]
    return subject, "\n".join(lines) + "\n"


def send_mail(environ: Mapping[str, str], subject: str, body: str, smtp_factory: Callable) -> None:
    to = recipients(environ)
    username, password = environ.get("MAIL_USERNAME", ""), environ.get("MAIL_PASSWORD", "")
    if not to or not username or not password:
        raise ConfigError("set UPTIME_ALERT_TO (or MAIL_DEFAULT_SENDER), MAIL_USERNAME and MAIL_PASSWORD.")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = environ.get("MAIL_DEFAULT_SENDER", "") or username
    message["To"] = ", ".join(to)
    message.set_content(body)
    with smtp_factory(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(username, password)
        smtp.send_message(message)


def read_env_file(path: Path) -> dict[str, str]:
    """``KEY=VALUE`` lines as systemd's ``EnvironmentFile=`` reads them (comments, optional quotes)."""
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")) or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def state_path(argument: str | None, environ: Mapping[str, str]) -> Path:
    if argument:
        return Path(argument)
    directory = environ.get("STATE_DIRECTORY", "").split(":")[0]
    return Path(directory or ".") / STATE_FILE_NAME


def main(argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None, *,
         run: Callable = subprocess.run, smtp_factory: Callable = smtplib.SMTP,
         open_url: Callable | None = None, now: Callable[[], datetime] = datetime.now) -> int:
    """Exit 0 when every check passes and 1 when one fails.

    Exit 2 when the configuration is unusable (an unreadable ``--env-file``, a
    ``GUNICORN_BIND`` that is not host:port, missing mail settings) or when an
    owed or test mail could not be sent; the error line on standard error says which.
    """
    environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state-file", help="state file (default: $STATE_DIRECTORY/state.json)")
    parser.add_argument("--test-mail", action="store_true", help="run the checks and email the result")
    parser.add_argument("--env-file", help="also read KEY=VALUE settings from this file (such as .env)")
    args = parser.parse_args(argv)
    if args.env_file:
        try:
            environ = {**environ, **read_env_file(Path(args.env_file))}
        except OSError as error:
            print(f"error: cannot read {args.env_file}: {error}", file=sys.stderr)
            return 2
    open_url = open_url or urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    stamp = now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    host = socket.gethostname()
    try:
        results = run_checks(environ, run, open_url)
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for result in results:
        print(f"{'OK  ' if result.ok else 'FAIL'} {result.name}: {result.detail}")
    failing = any(not result.ok for result in results)
    if args.test_mail:
        try:
            send_mail(environ, *compose("test", results, State(), State(), host, stamp), smtp_factory)
        except (ConfigError, OSError, smtplib.SMTPException) as error:
            print(f"error: the test mail was not sent: {error}", file=sys.stderr)
            return 2
        print(f"test mail sent to {', '.join(recipients(environ))}")
        return 1 if failing else 0

    path = state_path(args.state_file, environ)
    previous = load_state(path)
    state, owed = next_state(previous, failing, stamp)
    if owed:
        try:
            send_mail(environ, *compose(owed, results, state, previous, host, stamp), smtp_factory)
            print(f"{owed} mail sent to {', '.join(recipients(environ))}")
        except (ConfigError, OSError, smtplib.SMTPException) as error:
            print(f"error: the {owed} mail was not sent, retrying next run: {error}", file=sys.stderr)
            # Keep the previous alert flag (and when the failure began) so the
            # next run owes the same mail again.
            save_state(path, State(state.failures, previous.alerted,
                                   state.failing_since or previous.failing_since))
            return 2
    save_state(path, state)
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
