# Equipment status identification and protection (ISO 9001 7.1.5)

Objective: record how each measuring equipment's calibration status is identified and how it is protected, on the equipment record and on every new check, so that 7.1.5 moves from Partial to Covered. First slice of the full ISO 9001:2026 coverage goal.
Branch: `feat/equipment-identification-protection` from `main` at `fd39a70`. Delivery strategy: `ask-on-risk`; one pull request expected (forecast about 400 authored changed lines, most of them tests).
Test runner: `~/workspace/iso9001-worktrees/user-management/venv/bin/python -m unittest discover -s tests -p '<pattern>'` (unittest; no pytest, no `.venv`).

## Specs

- **S1 — Equipment record.** «La ficha del equipo describe cómo se identifica su estado (etiqueta, dónde) y sus medidas de protección (almacenamiento, manipulación, precintos).»
  - Scope: two text fields on the existing equipment record (`EquipoMedicion`): how its status is identified, and its protection measures. Web form, equipment page and the existing equipment MCP module.
  - Acceptance: both values are shown on the equipment page and can be set and changed wherever the other equipment fields can; changes are attributed and audited like the rest of the record.
  - Assumption A1 (not stated by the user): both fields are optional, so existing callers and existing rows keep working; an empty value is displayed as «Sin registrar».
- **S2 — Every new check.** «Cada nueva calibración o verificación anota si se actualizó la etiqueta y si la protección estaba intacta, con observación obligatoria si no.»
  - Scope: the existing check record (`ComprobacionEquipo`) gains two yes/no answers (status label updated; protection intact) and one observation text. Web form and the existing checks MCP module, with the same validations.
  - Acceptance: a new check without either answer is rejected; when either answer is "no", a non-blank observation is required; the three values are stored with the check and are as immutable as its other fields; they are shown wherever a check is shown.
  - Assumption A2: checks recorded before this delivery keep the three values empty and display «No registrado»; nothing is backfilled. The database accepts empty answers only so those rows stay valid; the service never creates a new check without both answers.
  - Assumption A3: the answers do not change the check result (Apto / No apto), the next date, the impact evaluation, the cited standard or the certificate rules.
- **S3 — No new register.** «Sin registro nuevo.»
  - Scope: no new table for a register, no new screen and no new MCP module. Only the existing equipment and check records, screens and modules change.
- **S4 — 7.1.5 is covered.** «Para cerrar 7.1.5 falta registrar cómo se identifica el estado de calibración de cada equipo y cómo se protege frente a ajustes, daños o deterioro.»
  - Scope: `docs/analisis-brechas-iso-9001.md` marks 7.1.5 as covered with its evidence and the responsibility that stays with the organization, and updates the summary counts and every other mention of 7.1.5 as partial. `docs/guia-de-usuario.md`, `docs/user-guide.md` and `docs/mcp.md` describe the new fields.
  - Acceptance: the clause is cited as 7.1.5; the 2026 table of contents has no 7.1.5.2 number.

Applicable checks: one RED test per rule in S1 and S2 through the public interface (service, web and MCP); one preservation test per existing command the change touches; additive migration after `a4c6e8f0b2d5` with upgrade and downgrade; focused equipment, migration, MCP and production-record tests; full suite; PostgreSQL run in a disposable container.

## Tasks

- **T1** — S1, S2, S3, S4 — route: delegated writer (context backstop) — status: in progress — commit: pending

## Log

- **L1** (2026-12-09) User request, verbatim: «con 100% me referia a cubrir la iso9001 2026 al completo, vamos a por ello».
- **L2** (2026-12-09) Asked whether the UNE-EN ISO 9001:2026 text was available, the user answered: «Buscalo en internet». Public research (Engram topic `iso9001/iso-9001-2026-research`): sixth edition published 2026-09-16; the free official preview ends at clause 3.8, so the body of clauses 4 to 10 is not available; no public source reports a requirement change in 7.1.5; the table of contents drops the fourth-level numbers.
- **L3** (2026-12-09) Asked «Para cerrar 7.1.5 falta registrar cómo se identifica el estado de calibración de cada equipo y cómo se protege frente a ajustes, daños o deterioro. ¿Dónde quieres que quede ese registro?», the user chose «Ficha y cada comprobación (Recommended)»: «La ficha del equipo describe cómo se identifica su estado (etiqueta, dónde) y sus medidas de protección (almacenamiento, manipulación, precintos). Cada nueva calibración o verificación anota si se actualizó la etiqueta y si la protección estaba intacta, con observación obligatoria si no. Sin registro nuevo.»
- **L4** (2026-12-09) Analysis: `EquipoMedicion` holds code, name, serial number, location, intended use, owner and retirement; `ComprobacionEquipo` holds date, type, result, who, reference, certificate, next date, impact evaluation, actions and the cited standard. Nothing records status identification or protection, which is why 7.1.5 stayed Partial (`odd/tasks/measurement-traceability.md`, L13).
- **L5** (2026-12-09) Route: delegated writer. Trigger evidence: context backstop; the parent session already holds the gap analysis, the 2026 research and the planning (advisory estimate, not telemetry). Risk forecast: item 1 (migration adding columns and a CHECK constraint to a table that holds production data), so an independent verifier follows the writer's own checks. Requiring the two answers on check creation through MCP is a requested contract change.
- **L6** (2026-12-09) Writer returned `partial`, covering S1–S4. Columns: `identificacion_estado`, `medidas_proteccion` (equipment); `etiqueta_actualizada`, `proteccion_intacta`, `observacion_proteccion` (checks). Constraint `ck_comprobaciones_equipo_proteccion`; revision `b7d9f1a3c5e8` after `a4c6e8f0b2d5`, with downgrade. RED then GREEN: `tests/test_equipment_identification.py` 8 failures and 5 errors, then 13 passing. Its full suite on SQLite ran 2616 tests with 6 errors, all «Faltan campos obligatorios: etiqueta_actualizada, proteccion_intacta.» in four production test files outside its surface.
- **L7** (2026-12-09) Parent adjudication of the edit-surface request: the four fixtures create checks through the service, so S2 makes the two answers necessary; tests only, additive, no concurrent writer. Applied inline in `tests/test_production.py`, `tests/test_production_records_screens.py`, `tests/test_production_records_independent.py` and `tests/test_production_independent.py`. Also fixed the accent in the required-answer message («indica sí o no»). Design check: the three new fields stay out of the replayed-success comparison, so repeating recorded evidence with a different label answer cannot bypass that refusal.
- **L8** (2026-12-09) Parent checks: `test_production*.py` 109 OK (5 skipped) and `test_equipment_identification.py` 13 OK on SQLite; on a disposable PostgreSQL 16.13, `test_migrations.py -k equipment` 4 OK and `test_equipment*.py` 94 OK with none skipped.
