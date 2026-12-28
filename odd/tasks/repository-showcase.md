# Repository Showcase

Objective: make the public repository attractive and easy to try: documentation that matches the code, screenshots, community files, a GitHub description that says what the product does, and a quick install with Docker Compose and optional demo data.
Branch: `feat/repository-showcase` from `main` `e39af8f` (containers in the worktree branch `feat/quick-install-containers`). Delivery strategy: `ask-on-risk`; forecast about 3,000 authored lines, so the chain strategy is asked when the user asks to publish.
Test runner: `venv/bin/python -m unittest discover -s tests -p 'test_*.py'` (about 16 minutes); focused: `venv/bin/python -m unittest tests.<module> -v`. Repository locator: `odd/tasks/repository-showcase.md` · Engram mirror: `odd/repository-showcase/tasks`.

## Specs

Language: `README.md`, `docs/guia-de-usuario.md`, `docs/operaciones.md`, `docs/mcp.md`, the community files and all demo data are written in neutral professional Spanish from Spain (the reference). `README.en.md` and `docs/user-guide.md` are English translations. Code, comments, tests, commit messages, CLI messages and this tracker are English.

### S1. Documentation that matches the code

User: «analizar el repo con detenimiento y actualizar la documentación».

Acceptance:

- a. The module table of `README.md` lists every screen reachable from the navigation (`app/templates/_partials/nav.html`) and carries no stale status notes («parcial, PS1», «vínculos pendientes KN2»).
- b. `README.en.md` has a counterpart for every section of `README.md`.
- c. `docs/user-guide.md` has a counterpart for every first- and second-level section of `docs/guia-de-usuario.md`, translated from the Spanish text as it stands. The sections missing today: Pedidos y contratos, Producción y servicio (with its subsections), Liberación, Infraestructura, Ambiente de los procesos, Controles operacionales, Conocimientos y lecciones, Plan y registro de comunicación, Confirmaciones de lectura, Mejoras (the English guide still describes the old register), and Clientes, reclamaciones y satisfacción.
- d. The table of contents of `docs/guia-de-usuario.md` lists «Mejoras».
- e. `docs/operaciones.md` documents `AWARENESS_PERIOD_MONTHS`, and no tracked configuration file carries the owner's home directory as a value an installer must edit by hand (`gunicorn.conf.py` lines 42, 43 and 49).

### S2. Description and discovery

User: «y la descripción para que se popularice el repositorio».

Acceptance:

- a. The GitHub description and topics say what the product does. The text is shown to the user before it is applied; applying it is a publishing step.
- b. Assumption A1 (presented in the plan, not objected): the community files popular repositories carry: `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue templates and a pull request template. No contact address of the owner is published without asking.

### S3. Example images

User: «añadir imágenes de ejemplo para que sea mas vistoso (no vamos ainventar nada nuevo, tal y como se haga en otros repositorios populares)».

Acceptance:

- a. `README.md` shows screenshots of real screens rendered by the application with the demo data of S4: nothing mocked, composed or retouched.
- b. Eight screens: the dashboard, a nonconformity with its corrective actions, a document with its revisions, the risk heat map, the competence matrix, the audit log, the settings screen and the management review minutes in PDF.
- c. Images live in `docs/img/` as PNG, 1440 px wide, each under about 300 KB, with Spanish alternative text. No real company, person or address appears in them.
- d. The capture script is tracked (`tools/screenshots/`), uses headless Chrome through the DevTools protocol and needs no npm dependency, so the images can be regenerated after an interface change.

### S4. Quick install

User: «para acabar no se si habría que plantearnos algun método de instalación rapido, no lo se». Chosen option (Log L2): «Docker Compose con datos de ejemplo (Recomendado)»: «Una sola orden levanta la aplicación, PostgreSQL, Redis y las tareas programadas. Otra orden, aparte y opcional, carga una empresa ficticia para ver el sistema lleno en minutos. Esos mismos datos generan las capturas del README. A cambio hay más que mantener: Dockerfile, compose y datos de ejemplo, comprobados en la integración continua para que no se rompan.»

Containers:

- C1. `docker compose up -d --build` starts `db` (`postgres:17-alpine`), `redis`, `web` (Gunicorn), `worker` (Celery) and `beat` (Celery beat). The MCP server is an optional compose profile, `mcp`, published on `127.0.0.1:8765`.
- C2. No secret is committed and no credential has a default. When `SECRET_KEY` is not provided, the entrypoint generates one on the first start and keeps it in the data volume with mode 600, so sessions and the saved mail password survive restarts; every service reads the same key. The passwords of the database and of Redis are generated on the first start by a one-shot `secrets` service and kept in their own volume, which `db`, `redis` and the application services mount read-only; an operator may supply `POSTGRES_PASSWORD` before the first start instead, and it is fixed from then on. Redis requires its password. Neither port is published, but an unpublished port is not a boundary: on Linux the host, and so any local account, reaches container addresses on a bridge network directly (checked: a container with no published port answered from the host), which is why no credential may have a known default. The health check of `db` passes only when the database accepts the stored password and, when the database refuses it, gives it to the role, so a data volume created with another password does not lock the application out.
- C3. `web` is published on `127.0.0.1:8000` by default (host only); address and port can be overridden with compose variables whose names start with `ISO9001_`. Cookie security does not change: the session cookie stays `Secure` outside debug mode, and `FLASK_DEBUG` is never set by the compose file. `http://localhost:8000` is the supported trial address; anything else needs HTTPS in front (operations guide).
- C4. The image runs as a non-root user. Application data lives in a named volume mounted at `/data`: `DOCUMENT_STORAGE_DIR=/data/documents`, `SECURITY_LOG_FILE=/data/logs/security.log`, the Celery beat schedule and the generated secret key. PostgreSQL data lives in its own named volume.
- C5. `web` runs `flask --app run.py db upgrade` before Gunicorn. `worker` and `beat` start after `web` is healthy and never run migrations.
- C6. Health checks: `db` (`pg_isready`), `redis` (`redis-cli ping`), `web` (HTTP 200 from `/login`).
- C7. `gunicorn.conf.py` reads `GUNICORN_ACCESS_LOG`, `GUNICORN_ERROR_LOG` and `GUNICORN_PID_FILE`. Their defaults resolve next to the configuration file (`<dir>/logs/gunicorn-access.log`, `<dir>/logs/gunicorn-error.log`, `<dir>/gunicorn.pid`); in production (`iso9001.service`, `WorkingDirectory=/home/dcm/work/iso9001`, `gunicorn -c gunicorn.conf.py`) these are the same absolute paths as today, so production behavior does not change. The compose file sends both logs to the container output (`-`). Every other setting of `gunicorn.conf.py` keeps its value.
- C8. Continuous integration gains one job that builds the image, starts the stack, waits for `web` to be healthy and checks `/login`. The two required checks, `Python 3.11 tests` and `Python 3.14 tests`, keep their names and steps. (The demo-data step is added at the seam, task T7.)
- C9. `.dockerignore` keeps `.env` files, `.git`, `venv`, `instance`, `logs`, `odd`, `.atl` and `.codegraph` out of the build context.

Demo data:

- M1. `flask --app run.py seed-demo` loads the fictional company «Talleres Ejemplo, S.L.» (a metalworking workshop). It is a separate, optional command and never runs by itself.
- M2. It refuses, before writing anything, unless the database has no user account (the check `create-admin` uses, `app.commands._user_exists`): non-zero exit code, a message, no row written. The application never deletes records, so fictional data must not reach a system in use.
- M3. It creates three accounts, one per role: `admin.demo` (Administrador), `auditor.demo` (Auditor) and `operativo.demo` (Operativo). The password is the value of `ISO9001_DEMO_PASSWORD` when set, held to the rule `create-admin` applies (at least 8 characters) before any write; otherwise a random password is generated with `secrets` and printed once. There is no fixed default password, and a password taken from the environment is not printed.
- M4. Every record is created through the service layer (`app/services/`) as one of the demo users, so permissions, validation, state rules and the audit log apply. A direct model write is allowed only where no service can set a past date, and each one is listed in the module docstring.
- M5. No mail is sent and no Celery task is enqueued. The outgoing mail server is left unconfigured.
- M6. Content is deterministic (no randomness except the generated password), dates are relative to the day the command runs, texts are Spanish, people are fictional, addresses use `example.com`, and no real company, person, telephone number or tax number appears.
- M7. Must have, so that the eight screens of S3 look like a system in use: the company data and a logo drawn with Pillow at run time (no binary asset in the repository); about eight people with QMS roles, competence requirements and records (a matrix with some gaps); about six processes; nonconformities spread over the last six months in every state, one of them complete (containment, root cause, two corrective actions, one verified as effective); documents with several revisions (one with three, published; one in review; one with its periodic review overdue); about ten risks spread over the 5×5 grid, a few opportunities and actions; quality objectives with six months of measurements, one below target; satisfaction surveys over six months; one held management review with inputs, conclusions and actions (one overdue). Should have: at least one record in every other module reachable from the navigation, as long as the module stays readable.
- M8. The command prints the three user names and where to sign in; its messages are English, like the other commands.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S4 M1-M8 | delegated writer, main tree (Writer trigger a: runs with T2 and T3 on disjoint surfaces; b: context) | in progress | |
| T2 | S4 C1-C9, S1 e (Gunicorn paths) | delegated writer, worktree `feat/quick-install-containers` (its image build must not see T1 half written); Risk item 5, so an independent verifier | in progress | |
| T3 | S1 c | delegated writer, main tree (`docs/user-guide.md` only) | in progress | |
| T4 | S2 b | parent inline (passive documents) | pending | |
| T5 | S3 | parent inline, after T1 and T2 | pending | |
| T6 | S1 a, b, d, e; S3 a; S4 (README quick start) | parent inline, after T5 | pending | |
| T7 | S4 C8 | parent inline: rebase T2 onto T1, add the demo-data step to the CI job, full suite once | pending | |
| T8 | S2 a | parent inline; the user approves the text; publishing step | pending | |

## Log

- L1 (2026-12-27, user): «Bien pues yo creo que ha llegado el momento de analizar el repo con detenimiento y actualizar la documentación y la descripción para que se popularice el repositorio. Creo que además habria que añadir imágenes de ejemplo para que sea mas vistoso (no vamos ainventar nada nuevo, tal y como se haga en otros repositorios populares), para acabar no se si habría que plantearnos algun método de instalación rapido, no lo se.»
- L2 (2026-12-27, user, answer to «¿Añadimos un método de instalación rápida al repositorio?»): «Docker Compose con datos de ejemplo (Recomendado)».
- L3 (2026-12-27, evidence, read-only explorer plus parent spot check): README module table stale on two rows and missing eleven screens; `README.en.md` lacks five sections; `docs/user-guide.md` lacks eleven; `docs/analisis-brechas-iso-9001.md` is current; `docs/operaciones.md` lacks `AWARENESS_PERIOD_MONTHS`; `gunicorn.conf.py:42,43,49` hardcode `/home/dcm/work/iso9001` (spot check confirmed). No Dockerfile, compose file, demo seed or image besides the favicon. `SESSION_COOKIE_SECURE` is on unless `FLASK_DEBUG` (`app/config.py:35`). Migrations are PostgreSQL-only. GitHub: description «Sistema de Gestión de Calidad ISO9001 con Flask y Celery», no topics, no release, community profile 42 %, private vulnerability reporting off; traffic of the last 14 days: 11 views, 4 visitors.
- L4 (2026-12-27, decision): cookie security stays as it is. The quick install is published on `127.0.0.1` and documented for `http://localhost`; a variable that relaxes `SESSION_COOKIE_SECURE` was considered and left out, because it would weaken a guard for convenience. To verify in T5 with a real browser: Chrome keeps a `Secure` cookie on `http://localhost`.
- L5 (2026-12-27, decision): demo actions are attributed to the three demo users through the services. The company name says «Ejemplo» so nobody takes the data for real.
- L6 (2026-12-27, open, user decision before the repository is promoted): the trackers in `odd/tasks/`, linked from the README, show the production host name (68 lines in 42 files), the real public domain (5 hits), home paths and backup file names. No credential was seen; no secret scan was run.
- L7 (2026-12-27, tooling): the preview scripts of earlier sessions (`seed.py`, `settings_seed.py`, `shot.mjs`, `env.sh`) lived only in a session scratch directory; copied to this session's scratch as the base of T5.
