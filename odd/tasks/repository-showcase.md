# Repository Showcase

Objective: make the public repository attractive and easy to try: documentation that matches the code, screenshots, community files, a GitHub description that says what the product does, and a quick install with Docker Compose and optional demo data.
Branch: `feat/repository-showcase` from `main` `e39af8f` (containers in the worktree branch `feat/quick-install-containers`). Delivery strategy: `ask-on-risk`; forecast about 3,000 authored lines, so the chain strategy is asked when the user asks to publish.
Test runner: `venv/bin/python -m unittest discover -s tests -p 'test_*.py'` (about 16 minutes); focused: `venv/bin/python -m unittest discover -s tests -p '<test file>.py' -v` (the test modules import each other as top-level modules). Repository locator: `odd/tasks/repository-showcase.md` · Engram mirror: `odd/repository-showcase/tasks`.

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
- b. Eight screens: the dashboard (two images: the top and the trend charts), a nonconformity with its corrective actions, a document with its revisions, the risk heat map, the competence matrix, the audit log, the settings screen and the management review minutes in PDF.
- c. Images live in `docs/img/` as PNG, the screens 1440 px wide and the PDF page in portrait, each under about 300 KB, with Spanish alternative text. No real company, person or address appears in them.
- d. The capture script is tracked (`tools/screenshots/`), uses headless Chrome through the DevTools protocol and needs no npm dependency, so the images can be regenerated after an interface change.

### S4. Quick install

User: «para acabar no se si habría que plantearnos algun método de instalación rapido, no lo se». Chosen option (Log L2): «Docker Compose con datos de ejemplo (Recomendado)»: «Una sola orden levanta la aplicación, PostgreSQL, Redis y las tareas programadas. Otra orden, aparte y opcional, carga una empresa ficticia para ver el sistema lleno en minutos. Esos mismos datos generan las capturas del README. A cambio hay más que mantener: Dockerfile, compose y datos de ejemplo, comprobados en la integración continua para que no se rompan.»

Containers:

- C1. `docker compose up -d --build` starts `db` (`postgres:17-alpine`), `redis`, `web` (Gunicorn), `worker` (Celery) and `beat` (Celery beat). The MCP server is an optional compose profile, `mcp`, published on `127.0.0.1:8765`.
- C2. No secret is committed. When `SECRET_KEY` is not provided, the entrypoint generates one on the first start and keeps it in the data volume with mode 600, so sessions and the saved mail password survive restarts; every service reads the same key. The database port is never published; its password comes from `POSTGRES_PASSWORD`, with a default that is acceptable only because the database is reachable from the compose network alone, and the compose file says so in a comment.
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
| T1 | S4 M1-M8 | delegated writer, main tree (Writer trigger a: ran with T2 and T3 on disjoint surfaces; b: context); Risk item 2 (creates accounts and sets their password), so an independent verifier | done: `0085d35`, verifier and review fixes `88dd776`, `4585e6b` | `app/demo/` (dataset and seed), `seed-demo` in `app/commands.py`, section «Datos de ejemplo» in the operations guide; RED: 10 failures, `No such command 'seed-demo'`; GREEN: `test_demo_seed.py` 16 OK; real run on PostgreSQL 17 through the migrations: first run exit 0, second refuses; verifier and review in Log L9 |
| T2 | S4 C1-C9, S1 e (Gunicorn paths) | delegated writer, worktree `feat/quick-install-containers`; Risk item 5, so an independent verifier | written and verified: `ef0af90` in the worktree; seam pending (T7) | `Dockerfile`, `.dockerignore`, `compose.yaml`, `docker/entrypoint.sh`, CI job, operations guide section, `gunicorn.conf.py`; RED: 5 Gunicorn failures (hardcoded paths), 10 container-file errors (files missing); GREEN: 5 and 9 OK; cold start twice, `/login` 200; verifier in Log L10 |
| T3 | S1 c, d | delegated writer, main tree (`docs/user-guide.md`, then also `docs/guia-de-usuario.md`) | done: `ed5b454`, `43a2f54` | eleven sections translated, then the drifted sections brought level; Spanish guide: contents in body order with «Mejoras», roles table completed from the code (40 rows in both guides); headings 1/39/101/2 in both; links OK; `test_documentation_links.py` OK |
| T4 | S2 b | parent inline (passive documents) | done: `0a5306b`, review suggestion `211378b`; `CODE_OF_CONDUCT.md` pending a contact the owner chooses | `CONTRIBUTING.md`, `SECURITY.md`, two issue templates, `config.yml`, pull request template; links checked |
| T5 | S3 | parent inline | done: `6824051` | nine PNG in `docs/img/` (100 to 148 KB), `tools/screenshots/capture.mjs` and its README; contact sheet checked by eye (Log L11) |
| T6 | S1 a, b, e; S3 a; S4 (README quick start) | parent inline | pending | |
| T7 | S4 C8 | parent inline: bring T2 onto this branch, add the demo-data step to the CI job, verifier advisories, full suite once | pending | |
| T8 | S2 a | parent inline; the user approves the text; publishing step | pending | |

## Log

- L1 (2026-12-27, user): «Bien pues yo creo que ha llegado el momento de analizar el repo con detenimiento y actualizar la documentación y la descripción para que se popularice el repositorio. Creo que además habria que añadir imágenes de ejemplo para que sea mas vistoso (no vamos ainventar nada nuevo, tal y como se haga en otros repositorios populares), para acabar no se si habría que plantearnos algun método de instalación rapido, no lo se.»
- L2 (2026-12-27, user, answer to «¿Añadimos un método de instalación rápida al repositorio?»): «Docker Compose con datos de ejemplo (Recomendado)».
- L3 (2026-12-27, evidence, read-only explorer plus parent spot check): README module table stale on two rows and missing eleven screens; `README.en.md` lacks five sections; `docs/user-guide.md` lacks eleven; `docs/analisis-brechas-iso-9001.md` is current; `docs/operaciones.md` lacks `AWARENESS_PERIOD_MONTHS`; `gunicorn.conf.py:42,43,49` hardcode `/home/dcm/work/iso9001` (spot check confirmed). No Dockerfile, compose file, demo seed or image besides the favicon. `SESSION_COOKIE_SECURE` is on unless `FLASK_DEBUG` (`app/config.py:35`). Migrations are PostgreSQL-only. GitHub: description «Sistema de Gestión de Calidad ISO9001 con Flask y Celery», no topics, no release, community profile 42 %, private vulnerability reporting off; traffic of the last 14 days: 11 views, 4 visitors.
- L4 (2026-12-27, decision): cookie security stays as it is. The quick install is published on `127.0.0.1` and documented for `http://localhost`; a variable that relaxes `SESSION_COOKIE_SECURE` was considered and left out, because it would weaken a guard for convenience. To verify in T5 with a real browser: Chrome keeps a `Secure` cookie on `http://localhost`.
- L5 (2026-12-27, decision): demo actions are attributed to the three demo users through the services. The company name says «Ejemplo» so nobody takes the data for real.
- L6 (2026-12-27, open, user decision before the repository is promoted): the trackers in `odd/tasks/`, linked from the README, show the production host name (68 lines in 42 files), the real public domain (5 hits), home paths and backup file names. No credential was seen; no secret scan was run.
- L7 (2026-12-27, tooling): the preview scripts of earlier sessions (`seed.py`, `settings_seed.py`, `shot.mjs`, `env.sh`) lived only in a session scratch directory; copied to this session's scratch as the base of T5.
- L8 (2026-12-27, reviews of the documentation commits): `0a5306b` assessed high (`SECURITY.md` is a security hot path); native review granted by the user («Revisar este cambio»), lens readability: approved with 1 suggestion (the pull request template did not say the translation is updated in the same pull request), fixed in `211378b`; acknowledged. `211378b`..`ed5b454` assessed medium, `under_budget`: pending. The assessment needed `--untracked-scope=exclude` because the parallel writers had untracked files in the tree.
- L9 (2026-12-27, T1 verification and review): independent verifier (read-only, scratch copy, baseline `ed5b454`): M1 to M8, existing behaviour and documentation PASS, no blocker. Probed: any account of any role, active or not, blocks the seed with every table unchanged; passwords unset, valid, empty, short, spaces, metacharacters; six services and the commit made to fail, each leaving no row and no logo; no mail and no task; two seeds identical; PostgreSQL through the migrations with `db check` clean. Advisory fixed: the complete nonconformity was dated before the order and the production of the lot it cites (`88dd776`, test RED then GREEN). Its four probes kept as tests. Slice `ed5b454`..`88dd776` assessed high through the escalation of item 2; native review granted by the user («Revisar este cambio»), lenses risk and reliability: approved, risk without findings, reliability with 1 warning (`unittest.main()` left in the middle of the test module) and 2 suggestions (year-boundary runs unproved; an audit finding dated before its audit); acknowledged, reviewed boundary `88dd776`. All three fixed in `4585e6b`: the seed now runs in tests on five calendar days, leap day and year ends included. Advisories kept: a password of eight spaces is accepted and cannot sign in (same as `create-admin` at the baseline); a failure that is not a domain error reports only its type name.
- L10 (2026-12-27, T2 verification): independent verifier (read-only, scratch copy, baseline `209403c`, change `ef0af90`): C1 to C9 PASS, no blocker. Production equivalence PASS with Gunicorn's own `--print-config` and a relative `-c` path, as `iso9001.service` runs it: only the three paths differ and they resolve to the directory of the configuration file. Secret key mode 600, same after restart and after `down`/`up`, same in the three processes, absent from logs, `docker compose config` and image history; a development `.env` does not reach the containers or the image; only `web` publishes a port, on 127.0.0.1; uid 10001; the MCP profile answers 401 without a token. Advisories for T7: the documented `seed-demo` step did not exist in that commit; say that `TRUSTED_PROXIES` takes the compose gateway address and that a wrong value stops `web`; `python -m flask` through `exec` gets no secret key (only the `flask` link does); widen `.dockerignore`; other settings reach the containers only through a compose override. Three probes to keep as tests.
- L11 (2026-12-27, T5): the capture tool signs in over `http://localhost` with the `Secure` cookie in Chrome 159 headless, which closes the check left open in L4 (the T2 verifier saw the same on `localhost` and `127.0.0.1`, and no session on another host name over plain HTTP). Images taken from a local server on a throwaway PostgreSQL 17 seeded through the migrations. Finding for the owner, outside this work: on the nonconformity page an administrator sees the corrective actions table overflow at 1440 px (the delete controls squeeze the description column), so that image is taken as `auditor.demo`, the role that verifies the actions. The audit log image shows every row at the same second, because the seed is one transaction.
- L12 (2026-12-27, assessments): `88dd776`..`6824051` (guides, `4585e6b`, screenshots and tool) assessed medium, `under_budget`: pending.
