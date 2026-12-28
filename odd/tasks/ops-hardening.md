# Operations hardening after the Python 3.12 outage

Objective: the four follow-ups proposed after the 2026-12-22 deploy of `c191f7a` (uptime monitoring, Python 3.14 CI, pinned transitive dependencies, MCP shutdown timeout).
Branch `chore/ops-hardening` from `c191f7a`; delivery `single-pr` (forecast about 350 authored changed lines). Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repository root; PostgreSQL tests need `TEST_POSTGRES_URI`.

## Specs

The user accepted the four proposals with «adelante con las mejoras» (L1); S1-S4 quote those proposals verbatim.

- **S1** «Monitorizar la disponibilidad. Producción estuvo 12 días caída sin que nadie lo notara, y es lo más importante.» Decision (L4): a systemd timer on prod-host runs, every 5 minutes, a script that uses only the system Python (not the venv, which is what broke), checks the four units, `/login` and `/mcp`, and sends an email over SMTP when something fails and when it recovers. No external service; it cannot detect the whole host going down. Installing the timer needs one `sudo` step by the user.
- **S2** «Añadir a la integración continua las pruebas con Python 3.14.» Acceptance: CI runs the full suite on Python 3.11 and 3.14; the check name `Python 3.11 tests`, which branch protection requires, does not change.
- **S3** «Fijar también las versiones de las dependencias indirectas.» Acceptance: every package pip installs from `requirements.txt` on Python 3.11 and 3.14 has a pin; CI fails when an installed package has no pin or differs from it.
- **S4** «Poner un límite de tiempo a la parada ordenada del servidor MCP.» Acceptance: on SIGTERM, the HTTP MCP server exits within its grace period even while a streaming request is open, well before the unit's `TimeoutStopSec=30`.
- **S5** Delivery (L5): «PR, fusión y despliegue» for T1-T3: push, open the PR, merge it once CI is green on Python 3.11 and 3.14, and deploy it to prod-host over SSH as `user` with the user's key, following `docs/operaciones.md`; the user runs the `sudo` restart.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S3 | inline | done | `515d73a`; RED: the CI-only check listed the ten unpinned packages; GREEN on clean Python 3.14 and 3.11 installs, `pip check` clean |
| T2 | S2 | inline | done; exercised by the CI run of PR #249 | workflow YAML parsed; matrix 3.11/3.14, job names `Python <v> tests`, `pip check` after install |
| T3 | S4 | inline | done | RED: with an open stream the server still waited at the 30 s `TimeoutStopSec` deadline, and `main` passed no grace option; GREEN: exits after the 5 s grace (2 tests, 5.2 s), also on Python 3.14 |
| T4 | S1 | inline | done (PR #250, stacked on #249) | `6e5c885` and the review follow-up; 30 tests OK on 3.13 and 3.14 locally, CI runs them on 3.11 and 3.14; script runs on system Python 3.11/3.14. No RED: the module was written before its tests, so five mutations were checked instead (alert after 1 failure, no recovery mail, alert marked sent when unsent, Bearer ignored, venv Python in the unit): each fails the suite |
| T5 | S5 | inline | in progress: PR #249 (T1-T3) waiting for CI | independent verifier on T1-T3: PASS S2, S3, S4, no blockers |

## Log

- **L1** (2026-12-22, user) «ok, adelante con las mejoras. En cuanto a la app dirias que esta ya al 100% en relacion a la iso 9001 del 2026?»
- **L2** Evidence for S4: the prod-host journal shows `State 'stop-sigterm' timed out. Killing.` for `iso9001-mcp` in 30 of 44 stops, the latest at the 2026-12-22 23:22 restart. `app/mcp_server/__main__.py` calls `uvicorn.run` without `timeout_graceful_shutdown`, so uvicorn waits for open streaming requests indefinitely.
- **L3** Evidence for S3: a dry-run resolution of `requirements.txt` installs ten unpinned packages. Python 3.11: Deprecated 1.3.1, dnspython 2.9.2, greenlet 3.5.6, limits 5.8.0, markdown-it-py 4.4.0, mdurl 0.1.2, ordered-set 4.1.0, Pygments 2.21.1, rich 13.9.4, wrapt 2.5.2. Python 3.14: the same without greenlet (SQLAlchemy requires it only below 3.13) and with Deprecated 3.0.1 (it requires Python 3.12 or later). Every resolved package is a wheel.
- **L4** (2026-12-23, user, monitoring) «Temporizador en prod-host (Recommended)»: the option read «Un script que usa solo el Python del sistema (no depende del venv, que fue lo que se rompió) comprueba cada 5 minutos los 4 servicios, /login y /mcp, y envía un correo por SMTP cuando algo falla y cuando se recupera. Sin servicios externos. No detecta que el servidor entero se caiga. Instalar el temporizador requiere un paso con sudo tuyo.»
- **L5** (2026-12-23, user, delivery) «PR, fusión y despliegue (Recommended)»: the option read «Subo la rama, abro la PR, la fusiono cuando la integración continua esté en verde (3.11 y 3.14) y la despliego en prod-host por SSH como user con tu clave, siguiendo docs/operaciones.md. Tú haces el reinicio con sudo.»
- **L6** `.env.example` is outside the agent's permitted paths, so the three `UPTIME_*` variables are documented only in the `docs/operaciones.md` table (which that file already defers to).
- **L7** Native review (lineage `review-dc78dfedf687f45b`, base `c191f7a`, both branches, four lenses): approved and acknowledged, seven non-blocking advisories. Fixed in PR #250: a malformed HTTP answer or a URL without a scheme escaped `check_http` and ended the run before the failure was counted (R3-001, R4-001; RED: 2 errors), `MCP_HOST` was not normalized like `GUNICORN_BIND` (R3-002; RED: 3 failures), the exit-code docstring (R2-001), a test name that overstated the system-Python coverage, now with a real `/usr/bin/python3 -I -S` run (R2-002), and the margins in the shutdown test (R2-004). R2-003 (stale task rows) is this update.
