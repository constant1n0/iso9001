# Company settings: company data and outgoing mail in Administración › Configuración
Objective: let the company that runs an installation enter its own company data and its outgoing mail server from the web, in a new admin-only «Configuración» screen, instead of code and `.env`.
Branch: `feat/company-settings`; delivery `ask-on-risk` (forecast about 1500 authored changed lines, so a chain strategy is asked when publishing); publishing not yet authorized. Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repo root.

## Specs

User request quoted verbatim (2026-12-26, Log L1) and the user's answer (Log L2). Decisions D# are defaults taken by the assistant and reported to the user; they are assumptions until the user reviews them.

### S1. A configuration area
- «incorporando al area de configuración la posibilidad de configurar los correos y datos de cada empresda que lo use»
- «Una por instalación (Recomendado)»: «Cada empresa instala su propia copia y en Administración › Configuración rellena sus datos (razón social, NIF, dirección, logotipo…) y su servidor de correo. Es un cambio acotado: una pantalla y una tabla nueva.»
- (D1) A new screen «Configuración» at `/configuracion/`, listed in the sidebar's «Administración» section. Only the administrador role reads and changes it (new policy resource `settings`, `Grant(_ADMIN, _ADMIN, _NOBODY)`); it stays out of MCP. One settings row per installation (table `configuracion_organizacion`, id fixed to 1), audited like every register.

### S2. Company data
- «datos de cada empresa» — «razón social, NIF, dirección, logotipo…»
- (D2) Fields: razón social, nombre comercial, NIF, dirección, código postal, localidad, provincia, país, teléfono, correo de contacto, web, logotipo (PNG or JPEG, at most 2 MB, stored under `DOCUMENT_STORAGE_DIR`). Every field is optional; with nothing saved the application looks as it does today.

### S3. Outgoing mail
- «configurar los correos» — «y su servidor de correo»
- (D3) Fields: servidor, puerto, seguridad (STARTTLS, SSL/TLS or none), usuario, contraseña, correo del remitente and nombre del remitente. The password is write-only: it is never shown again, a blank field keeps the saved one, and a checkbox removes it. It is stored encrypted (Fernet, key derived from `SECRET_KEY`); if `SECRET_KEY` changes, the screen asks for the password again. A «Enviar correo de prueba» button sends a test message to the signed-in administrator's own address.
- (D4) Assumption: with no server saved on the screen, mail keeps using the current settings (code and `.env`), so existing installations keep working untouched. The uptime check (`ops/uptime_check.py`) keeps using `.env`, so alerts still go out when the application or its database is down.

### S4. Where the company data shows
- (D5) Assumption: the company name and logo replace the generic «ISO 9001» mark in the sidebar, on the sign-in pages and in the PDF header and footer; the sender name of every e-mail defaults to the company name.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S1, S2 (no logo) | parent inline (no writer trigger: one sequential unit) | done: `239a60a`, review fixes `c099be6` | model `OrganizationSettings`, migration `d7f9b1c3e5a8`, policy resource `SETTINGS` (mcp refused), service, screen, navigation, docs; RED: `test_organization_settings.py` import error before the model; GREEN: 9 tests OK; policy 19 OK; access characterization OK; migrations on local Postgres 17: 61 OK; full suite 3306 tests, 1 failure (audited model count 80 → 81 in `test_attribution`), fixed and rerun OK |
| T2 | S2 (logo), S4 | parent inline | done: `faf1ea9`, review fixes `944a21e` | logo upload with the company data, public `/configuracion/logo`, brand and PDF identity (context processor `app/utils/organization.py`, footer as a WeasyPrint running element), `cleanup-document-files` covers `organization-logo/`; RED: `test_organization_identity.py` 7 failures; GREEN: 12 OK; real monthly report PDF checked (name in header, legal name in the footer of 3 pages, logo embedded); full suite 3321 tests, 2 failures from intended changes (public endpoint inventory gains `settings.logo`; minutes golden hash after the pdf_base change), updated and rerun OK |
| T3 | S3, S4 (sender) | parent inline | committed (see `git log`) | service `update_mail`/`mail_settings` (Fernet, HKDF of `SECRET_KEY`), `extensions.SettingsMail` + `utils/outgoing_mail.py` (connection per send, 30 s timeout, verified certificates), sender named after the company in reset links and notifications, screen and test message; RED: `test_organization_mail.py` import error; GREEN: settings tests 47 OK; full suite 3344 tests OK (183 skipped) |
| T4 | S1-S4 | independent verifier (Risk: items 1, 2, 5) and local preview | pending | |

## Log

- L1 (2026-12-26, user): «Estaria bien completar la aplicacion incorporando al area de configuración la posibilidad de configurar los correos y datos de cada empresda que lo use»
- L2 (2026-12-26, user, answer to «¿cuál de estos dos casos es?»): «Una por instalación (Recomendado)».
- L3 (2026-12-26, evidence): no configuration screen exists; «Administración» lists Usuarios and Registro de auditoría (`app/templates/_partials/nav.html`). No company data is stored. Flask-Mail with `MAIL_SERVER='smtp.gmail.com'`, port 587 and TLS hardcoded in `app/config.py:110-115`, credentials and sender from `.env`; senders in `app/audit_notifications.py` and `app/utils/password_reset_mail.py`. Flask-Mail reads its settings once at `init_app`, and `Mail.connect()` builds the connection from `app.extensions["mail"]`, so a subclass can build it from the saved settings per send while tests keep patching `mail.send`. New models are audited automatically; columns whose names contain `password` are left out of audit snapshots. Migration head `b3d5f7a9c1e6`. `cryptography`, Pillow and WeasyPrint are installed.
- L4 (2026-12-26, route): read-only explorer for the map (mapping trigger: policy, audit, migrations, mail, files, PDF, docs and tests). Writing stays inline: the three tasks share the model, the migration and the screen, so there is no parallel unit.
- L5 (2026-12-26, T1 evidence): see the T1 row. The local migration tests ran against a throwaway `postgres:17-alpine` container on 127.0.0.1:55439, the same image CI uses.
- L6 (2026-12-26, review): T1 `239a60a` native review granted by the user («Revisar este cambio»), lenses risk and reliability: approved with 4 informational warnings (audit log entries of the settings readable by auditors and over MCP; internationalized domains refused; untested first-save race). Fixed in `c099be6` (audit log visibility follows `SETTINGS`, IDNA check, race test); its review granted («Revisar este cambio»), lens risk: approved without findings, acknowledged. Reviewed boundary: `c099be6`.
- L7 (2026-12-26, review): T2 `faf1ea9` review granted by the user («Revisar este cambio»), lenses risk and resilience: approved with 1 warning (the context processor built the logo URL with `url_for` in app-context-only renders, so the monthly report job would fail once a logo is saved) and 2 suggestions (log a missing logo file; best-effort cleanup after commit). All three fixed in `944a21e` with tests; acknowledged. `944a21e` assessed medium, `under_budget`: pending, to be reviewed with the next high-risk slice.
- L8 (2026-12-26, decision): every SMTP connection now has a 30 s timeout and verifies the server certificate (Flask-Mail had neither); the test message refuses to run without a sender and reports failures by kind only.
