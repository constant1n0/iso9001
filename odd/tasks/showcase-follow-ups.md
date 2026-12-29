# Showcase Follow-ups

Objective: close the follow-ups that the repository showcase left open (`odd/tasks/repository-showcase.md`, Log L17 and L24): a Redis queue that survives a restart, the corrective actions table of the administrator, systemd units without a personal account, and the minor diagnostics of the quick install.
Branch: `feat/showcase-follow-ups` from `main` `a138086`, in the worktree `../iso9001-worktrees/showcase-follow-ups`. Delivery strategy: `ask-on-risk`; forecast about 350 authored lines, one pull request. Nothing is published or deployed without the owner's word.
Test runner: `venv/bin/python -m unittest discover -s tests -p 'test_*.py'` (about 16 minutes); focused: `venv/bin/python -m unittest discover -s tests -p '<test file>.py' -v`. Repository locator: `odd/tasks/showcase-follow-ups.md` · Engram mirror: `odd/showcase-follow-ups/tasks`.

## Specs

Language: `docs/operaciones.md` is written in neutral professional Spanish from Spain. Code, comments, tests, commit messages, CLI messages and this tracker are English. The account name of the owner is written `user` here, as the owner decided for the trackers (repository showcase, Log L26).

### S1. The Redis queue survives a restart

«**Redis:** guarda la cola solo en memoria, así que las tareas encoladas se pierden si se reinicia.»

- a. In the quick install, what Redis holds (the Celery queue and the rate limit counters) is still there after `docker compose restart redis` and after `docker compose down` followed by `docker compose up -d`.
- b. `docker compose down --volumes` removes it with the rest, and no unnamed volume is created.
- c. The operations guide says where the data lives and that it needs no backup.
- d. CI checks (a) on a running stack.

### S2. The corrective actions table fits at 1440 px for an administrator

«**Tabla de acciones correctivas:** se desborda a 1440 px en la vista de administrador.»

- a. On the nonconformity page, signed in as an administrator, the corrective actions table shows every column at 1440 px wide without a horizontal scroll bar, and the description column stays readable.
- b. The other roles see the table as before.

### S3. The systemd units carry no personal account

«**Rutas `/home/user`:** siguen en las cinco unidades de systemd y en dos pruebas.»

- a. The five unit files and the two tests name no personal account and no home directory.
- b. The operations guide gives one command that adapts the installed units to another checkout and another account, and a test runs that command.
- c. Assumption: the neutral values are the checkout `/opt/iso9001` and the account `iso9001`. Units already installed on a server are not touched by this change.

### S4. Minor diagnostics of the quick install (repository showcase, Log L24)

«El resto de pendientes menores está en `odd/tasks/repository-showcase.md`, entrada L24.»

- a. When the health check of `db` fails for a reason other than a refused password, the container health log shows that reason.
- b. The operations guide says how to change the passwords of the quick install, and that a password changed by hand in the database is replaced by the stored one.
- c. CI starts the stack once with a database password that holds reserved characters.
- d. When `seed-demo` fails on the database, the message names the kind of error and the constraint, table or column the driver reports, and never a value.

### Out of scope, left as they are

- «**Código de conducta:** aplazado, como elegiste.» It needs a contact address, which only the owner can choose.
- «**Revisión automática:** tres tramos de riesgo medio (guías, capturas y README) se fusionaron sin ella, y la PR de los marcadores tampoco pudo pasarla por tamaño.» A native review starts only with the owner's consent for each candidate.
- The owner's own items: the social preview image, line 17 of `.env.example`, the empty directory left by a verifier, the merged branches, the company name and logo in production.
- `sql/deployment.sql` and `flaskapp.wsgi`: the guide already says what they are.

## Tasks

| ID | Specs | Route | Status |
|---|---|---|---|
| T1 | S1 | parent inline; Risk item 5 (installer and CI), own commit | done: `ef2d86f` |
| T2 | S2 | parent inline | done: `5a80df4` |
| T3 | S3 | parent inline; Risk item 5 (deployment files), own commit | done: `7b460a0` |
| T4 | S4 a-c | parent inline; Risk item 5 (installer and CI), own commit | done: `bb0affa` |
| T5 | S4 d | parent inline | done: `2004d95` |
| T6 | S1, S3, S4 | one independent verifier at the end, for the item 5 changes | done: no blocker; one advisory corrected in `3a954f6` (Log L11) |

Route evidence: no writer is delegated. T1 and T4 share `compose.yaml`, `tests/test_container_files.py`, the CI workflow and the guide, so they are not parallel units; T2, T3 and T5 are each about 100 changed lines or less.

## Log

- L1 (2026-12-28, user): «ve con los pendientes». It answers the closing message of the repository showcase, whose list of pending items is quoted in the specs above.
- L2 (2026-12-28, analysis): Redis holds two things in the quick install: the Celery queue (database 0) and the rate limit counters (database 2). The only tasks are the four scheduled notifications that `beat` queues; nothing calls `.delay()`. The queue is lost only when Redis restarts between `beat` queuing a notification and the worker taking it, so the gain is small, and so is the cost: a named volume and the append-only file.
- L3 (2026-12-28, decisions on L24, not done, with the reason). Lower `retries` of the `db` health check so a failed repair shows sooner: kept at 20, because the output of the failing check is in the health log at once, an unhealthy state triggers nothing by itself, and fewer retries would flag a database that is only busy. One secrets volume per service: not done, because the file modes already keep each server process from the other password (the files are mode 400 of the application user, PostgreSQL runs as `postgres` and Redis as `redis`, which reads only `redis.conf`); separate volumes would only add protection against root inside a container, and an upgrade would leave the old volume behind with the passwords in it.
- L4 (2026-12-28, T1, `ef2d86f`): RED 3 failures, then 38 tests of `tests/test_container_files.py` pass. On a real stack (Compose project `iso9001-fu`, loopback port): Redis mounts only the two named volumes and reports `appendonly yes`; with the worker stopped, a notification queued with `celery call` was still in the queue after `docker compose restart redis`, and after `down` and `up` the worker received it and ran it. CI leaves a value in Redis and reads it back after the stack went down and up and restarted.
- L5 (2026-12-28, T4, `bb0affa`): RED 4 failures, then 40 tests pass. On the real stack: with `ALTER DATABASE iso9001 ALLOW_CONNECTIONS false` the health log shows `FATAL:  database "iso9001" is not currently accepting connections`; with an emptied password file it shows `The password file /run/iso9001/postgres_password is missing or empty.`; the documented change of passwords gave a new Redis password, sign-in page 200 and `The role iso9001 was given the stored password.`; an operator password made of `@:/?#[]%&+=$`, a space, both quotes and a backslash was stored as given and the sign-in page answered 200; a password set by hand with `ALTER ROLE` was replaced within seven seconds and the database log held no password. The check keeps the answer of the database in the positional parameter: a named shell variable trips the test that lists what Compose interpolates.
- L6 (2026-12-28, T3, `7b460a0`): RED in the three test modules, then they pass, and `systemd-analyze verify` parses the five units. The guide's own install block of the availability unit copied the unit again, which would have overwritten an adapted one: it now points to the common block. For the owner: the units installed on the production server keep their values; to install a unit again, use the command of the guide with the checkout, account and group of that server.
- L7 (2026-12-28, T2, `5a80df4`): measured in headless Chrome at 1440 x 900 on the demo data, nonconformity 5. Before, as administrator: frame 1102 px, table 1153 px (51 px too wide), columns 108, 102, 106, 106, 136, 111 and 483 px, delete button cut off. After: no overflow, columns 163, 110, 106, 106, 136, 144 and 336 px. The auditor's columns are the same before and after (259, 125, 106, 106, 136, 202, 167), and so is the auditor's markup. A first attempt that let the cell wrap was dropped: it also wrapped the auditor's two buttons. Below 1440 px the administrator's table still scrolls inside its frame (64 px at 1280 px, where it was 211). No browser test exists in the suite, so two tests pin the markup and the style rule.
- L8 (2026-12-28, T5, `2004d95`): RED 2 failures, then 18 tests of `tests/test_demo_seed.py` pass. On the real stack, with the accounts table renamed: `Error: Existing accounts could not be checked: ProgrammingError (UndefinedTable, SQLSTATE 42P01).` `create-admin` keeps its message.
- L9 (2026-12-28, running count): 373 additions and 77 deletions in 17 files, five commits. Pending: the whole suite, the independent verifier (T6) and the owner's word on publishing.
- L10 (2026-12-29, whole suite on `0f14236`): 3424 tests, OK, 183 skipped, about 20 minutes.
- L11 (2026-12-29, T6, independent verifier on `a138086`..`0f14236`, its own Compose projects, all taken down): no blocker. Passed on real stacks: the upgrade in place from `a138086` (3 users and 9 nonconformities kept, Redis on the named volume, no unnamed volume); a queued task through `restart redis`, a restart of the whole stack, `down` and `up` and a killed Redis, then received and run by the worker; `down --volumes` leaves no volume; the health log gives the reason for refused connections, a role that cannot sign in, an emptied or removed password file and a change that fails, with neither password in the health log or the service logs; the documented change of passwords as written, also with a reserved-character operator password; the nine scripts of the CI job in order; the install commands of the units with the default values and with another checkout, account and group. S2 a was not measured by the verifier: the measurement is the parent's (L7). Advisories: (1) new, corrected in `3a954f6`: a checkout path holding `&` was written wrong by the install command, which ended without an error, and the guide only ruled out spaces; it now names the characters allowed. (2) A connection failure reads `OperationalError (OperationalError)`, which says little. (3) Already on `main`: the CI step that removes the secrets volume selects it by volume label only, which is safe on a CI runner and not on a shared host. (4) The headers of the unit files still show a plain copy command, below the note that points to the guide. (5) Already on `main`: with no mail server, a queued notification ends with a delivery error.
- L12 (2026-12-29, native review of `a138086`..`bf1ebd9`): assessed high (shell in the CI workflow), 18 files and 527 lines. The user answered «Revisar este cambio» to the consent prompt. Lenses risk and resilience, lineage `review-aa36e56d409ee8e2`: approved and acknowledged. Risk: no finding. Resilience, both non-blocking: R4-001 (warning) the unit headers still gave a plain copy command, which on a server with installed units would put the neutral values over working ones; R4-002 (suggestion) a database error without a code reads `OperationalError (OperationalError)` and does not say what to look at.
- L13 (2026-12-29, both observations taken): `feb49bc` the headers of the five units and of the timer send the installer to the guide (RED 6 failures, then 3 tests pass; `systemd-analyze verify` parses them); `674cbd2` an operational error without a code adds «Check that the database is running, that its address and credentials are right and that the migrations were applied» (RED 1 failure, then 18 tests pass; `create-admin` untouched, its 10 tests pass). Assessment of `bf1ebd9`..`674cbd2`: medium, under budget, so no review is due; it stays unreviewed. The whole suite ran on `0f14236`; the commits after it ran their own modules. Pending: the owner's word on publishing.
- L14 (2026-12-29, user, answer to «¿Cómo los publico?»): «Una PR (Recomendado)». One pull request from this branch to `main`, merged when every CI run is green; nothing is deployed. The merge commit is the one that brings this file to `main`.
