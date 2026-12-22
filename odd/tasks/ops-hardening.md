# Operations hardening after the Python 3.12 outage

Objective: the four follow-ups proposed after the 2026-12-22 deploy of `c191f7a` (uptime monitoring, Python 3.14 CI, pinned transitive dependencies, MCP shutdown timeout).
Branch `chore/ops-hardening` from `c191f7a`; delivery `single-pr` (forecast about 350 authored changed lines). Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repository root; PostgreSQL tests need `TEST_POSTGRES_URI`.

## Specs

The user accepted the four proposals with «adelante con las mejoras» (L1); S1-S4 quote those proposals verbatim.

- **S1** «Monitorizar la disponibilidad. Producción estuvo 12 días caída sin que nadie lo notara, y es lo más importante.» Where the check runs, the alert channel and its recipients are the user's decision (pending).
- **S2** «Añadir a la integración continua las pruebas con Python 3.14.» Acceptance: CI runs the full suite on Python 3.11 and 3.14; the check name `Python 3.11 tests`, which branch protection requires, does not change.
- **S3** «Fijar también las versiones de las dependencias indirectas.» Acceptance: every package pip installs from `requirements.txt` on Python 3.11 and 3.14 has a pin; CI fails when an installed package has no pin or differs from it.
- **S4** «Poner un límite de tiempo a la parada ordenada del servidor MCP.» Acceptance: on SIGTERM, the HTTP MCP server exits within its grace period even while a streaming request is open, well before the unit's `TimeoutStopSec=30`.
- **S5** Delivery: push, pull request, merge and the deploy to vulcano each need the user's authorization (not given yet).

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S3 | inline | done | `515d73a`; RED: the CI-only check listed the ten unpinned packages; GREEN on clean Python 3.14 and 3.11 installs, `pip check` clean |
| T2 | S2 | inline | done locally; CI run pending push | workflow YAML parsed; matrix 3.11/3.14, job names `Python <v> tests`, `pip check` after install |
| T3 | S4 | inline | done | RED: with an open stream the server still waited at the 30 s `TimeoutStopSec` deadline, and `main` passed no grace option; GREEN: exits after the 5 s grace (2 tests, 5.2 s), also on Python 3.14 |
| T4 | S1 | inline | blocked: user decision | |
| T5 | S5 | inline | blocked: authorization | |

## Log

- **L1** (2026-12-22, user) «ok, adelante con las mejoras. En cuanto a la app dirias que esta ya al 100% en relacion a la iso 9001 del 2026?»
- **L2** Evidence for S4: the vulcano journal shows `State 'stop-sigterm' timed out. Killing.` for `iso9001-mcp` in 30 of 44 stops, the latest at the 2026-12-22 23:22 restart. `app/mcp_server/__main__.py` calls `uvicorn.run` without `timeout_graceful_shutdown`, so uvicorn waits for open streaming requests indefinitely.
- **L3** Evidence for S3: a dry-run resolution of `requirements.txt` installs ten unpinned packages. Python 3.11: Deprecated 1.3.1, dnspython 2.9.2, greenlet 3.5.6, limits 5.8.0, markdown-it-py 4.4.0, mdurl 0.1.2, ordered-set 4.1.0, Pygments 2.21.1, rich 13.9.4, wrapt 2.5.2. Python 3.14: the same without greenlet (SQLAlchemy requires it only below 3.13) and with Deprecated 3.0.1 (it requires Python 3.12 or later). Every resolved package is a wheel.
