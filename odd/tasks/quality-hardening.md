# Quality hardening: review advisories and the remaining gaps
Objective: close the open review advisories and every remaining gap in `docs/analisis-brechas-iso-9001.md` that the application can close, and record what still needs the official UNE text or a decision by the user.
Branch: `feat/quality-hardening` and one branch per slice after it, stacked PRs to main, published only when the user says so. Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repo root (SQLite; `tests/test_migrations.py` needs `TEST_POSTGRES_URI`).

## Specs

Each gap is quoted from the row of `docs/analisis-brechas-iso-9001.md` named in brackets. Decisions D# are defaults taken by the assistant (see Log L3) and are reported to the user.

### S1. Audit log screen advisories and a read-only MCP module
- R3-001: `actors()` (`app/services/audit_log.py`) labels each user with `max(actor_label)`, the alphabetically last label. It must show the label of that user's latest row.
- R3-002: a screen test follows a paging link while a filter is active and checks that the link keeps the filter.
- R3-003: the entry page never fails on a `None` value whatever the action.
- (D1) A read-only MCP module for the audit log, with the same filters, the same `api_tokens` rule (D2 of the previous feature) and the same display-time scrub. The MCP write tools refuse it, and `qms_modules` shows that it is read-only. Gap quoted [Brechas transversales]: «ni pantalla ni módulo MCP».

### S2. Nonconformity link permissions
- R1-001: the risk and opportunity cards of a nonconformity (`no_conformidades/_vinculos.html`, page and PDF) show only to viewers who may read `Resource.RISKS_OPPORTUNITIES`.
- R1-002 / R3-001: the form's pickers (`_link_choices`) read risks and opportunities only when the viewer may read them; otherwise the pickers are empty and the form still works.
- R3-002: the risk and opportunity pages hide the delete button when a nonconformity cites the record, even when the viewer cannot read nonconformities.

### S3. Legacy free text in nonconformities and audits, product identification
- [10.2] «el texto libre heredado `accion_correctiva` sigue siendo editable en el formulario (`forms.py:556`)». [9.2] «`accion_correctiva` es texto libre heredado».
- (D3) The legacy `accion_correctiva` text is no longer editable on the web or through MCP, for nonconformities and audits. Existing values are kept and shown read-only as legacy text on the page and the PDF; corrective actions are the structured `AccionCorrectiva` records.
- [8.7] «sin identificación estructurada del producto o lote; la descripción sigue siendo texto libre».
- (D4) A nonconformity records the product or service affected, the lot or batch, and the quantity, as optional structured fields on the form, page, PDF, MCP module and list filter.

### S4. Internal audit report, frequency and method per process
- [9.2] «el informe de auditoría es texto libre (`resultado`) [...] Sin frecuencia ni método de auditoría por proceso».
- (D5) The audit report records a conclusion from a closed list, the report date and the person it was reported to (9.2.2 e); `resultado` stays as the summary text.
- (D6) An audit programme lists the processes it covers, each with its audit frequency, method and the reason for its importance (9.2.2 a). An audit cites the processes it audits, and the programme page shows which planned processes have been audited.

### S5. Documented information: retention, disposition, external origin, no hard deletes
- [7.5.3] «Sin periodo de conservación ni registro de disposición. Sin marca de origen externo. Los administradores aún pueden borrar definitivamente las entradas de los registros antiguos (queda una instantánea en el registro de auditoría).»
- (D7) A document records whether it is of external origin and, if so, who issues it. It records a retention period for its obsolete revisions; once that period has passed, an obsolete revision can be disposed of (destroyed or archived) with date, person and method, and the disposition is kept as a record.
- (D8, decided by the user, Log L12) A permanent delete stays for administrators only, but it requires a reason, which the audit log keeps together with the deleted record's snapshot. One shared change: the common delete path and its form; MCP never deletes.

### S6. Context, scope and processes
- [4.1] «no se guarda la fecha en que una cuestión se supera (cuenta su última modificación) ni el historial de su pertinencia, salvo en el registro de auditoría». (D9) A context issue stores the date it was superseded and keeps a history of each change of its relevance, with date, person and justification.
- [4.3] «el alcance no está vinculado a los procesos ni a los documentos; los productos y servicios y los centros son texto libre». (D10) A scope version cites the processes and documents it covers, and lists its products and services and its sites as structured lines; approved versions stay immutable.
- [4.4] «las relaciones no registran la secuencia [...] queda pendiente que un proceso cite su información documentada». (D11) A process cites its documents, and a relation between two processes can record the sequence (one process feeds the other) besides the mutual interaction.

### S7. Roles, objectives and changes
- [5.3] «Las responsabilidades y las autoridades son texto libre. Los roles no están vinculados a procesos: el responsable de un proceso es una persona». (D12) A role cites the processes it is responsible for, and its responsibilities and authorities are kept as separate list items.
- [6.2] «"qué se va a hacer" (6.2.2 a) es texto libre (`descripcion`), no acciones con seguimiento. Sin vínculo con la política ni con los riesgos». (D13) An objective has planned actions with owner, due date, status and result, and cites the quality policy version and the risks or opportunities it addresses.
- [6.3] «los documentos afectados se vinculan al documento, no a la revisión que implanta el cambio, y la fecha prevista anterior solo queda en el registro de auditoría». (D14) An affected document of a change can cite the revision that implements it, and each change of the planned date is kept with its previous value, date, person and reason.

### S8. Resources, competence, suppliers and improvement
- [7.1] «`RecursoCapacitacion` sigue sin tipo, responsable ni estado». (D15) The register gains type, owner and status.
- [7.2] «la evidencia es un texto o una referencia (500 caracteres), sin carga de certificados. El campo `evaluacion_final` de la propia capacitación es texto libre». (D16) A competence record can attach certificate files, with checksum, as documents do; the training's final evaluation records a result from a closed list, the date and the evaluator, with the text as a comment.
- [8.4] «no se registra la verificación de lo que suministran (8.4.2 d). El historial de los estados solo queda en el registro de auditoría, y `ProcesoOperacion.control_proveedor` sigue siendo una marca». (D17) Verifications of supplied products are records (date, what was verified, method, result, person, optional nonconformity); each status decision of a supplier is kept as a history line; the process flag is derived from the suppliers that cite the process.
- [10.1] «el vínculo se elige manualmente; no se crean mejoras automáticamente desde los registros de origen. Sin análisis agregado de tendencias de la eficacia de las mejoras». (D18) The source records (nonconformity, finding, review action, opportunity, objective) offer a one-step «Proponer mejora» that creates the linked improvement; the improvements page and the management review input show the effectiveness trend by period.
- [9.1.1] «El registro heredado de indicadores de auditoría (`AuditoriaIndicador`) sigue siendo texto libre». (D19) The legacy register becomes read-only history; new indicators are quality objectives, as the list already says.

### S9. Domain model leftovers
- [Modelo de dominio objetivo] `User.last_login`, `NoConformidad.closed_by` and the generic `Action` entity are still open. (D20) Record the last login of each user and the person who closed each nonconformity (no backfill of past closures). (D21) The generic `Action` entity is not built: actions stay per domain (corrective actions, change tasks, objective actions), and the document says why.

### S10. Documentation and operations
- Stale lines of `docs/analisis-brechas-iso-9001.md` (rows 6, 9 and 10 of the top ten, phase 3, the communications log, 10.2 risk citations, the commit reference) and of `odd/tasks/ops-hardening.md` (advisory R2-003) are brought up to date, and every gap closed by S1-S9 is moved to delivered.
- Ops advisories from the previous review: R2-001 (exit code 2 docstring in `ops/uptime_check.py`), R2-002 (system Python test name), R2-004 (unexplained `grace + 5`).
- The MCP unit's shutdown traceback (a 68-line `CancelledError` at info level) no longer appears on a normal stop.
- Needs the user: an external heartbeat (an off-host check), making `Python 3.14 tests` a required check, and the official UNE text for the rows marked `[VERIFICAR]`.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T0 | — | parent inline | done | `b23f07c`: delivery entry L8 in `odd/tasks/audit-log-and-nc-links.md` |
| T1 | S1 | delegated writer (parallel with T2; context backstop) | committed `03570cd`; verifier and seam check running | RED: actors() 2 failures, detail.html 500 on None, MCP module 14 failures 6 errors; R3-002 already held (test only); GREEN: test_audit_log_* 40 OK, test_mcp_* 114 OK, test_public_policy* 18 OK |
| T2 | S2 | parent inline (under 100 lines) | committed `879768b` | RED: 4 grant tests (5 failures) + hidden-links test; GREEN: test_nonconformity_links* 39 OK, test_risk* 93 OK, test_nonconformit* 132 OK, test_change* 79 OK |
| T3 | S3 | delegated writer, migration | committed `d05757d`, fixes `dfee01e` (verifier) and `7122416` (review); PR #254 | RED: 27 tests, 18 failures 19 errors; GREEN: test_nonconformit* 167 OK, test_audit* 217 OK, test_mcp_* 122 OK; PostgreSQL 17: test_migrations 53 OK (migration `d4f6a8c0e2b5`) |
| T4 | S4 | delegated writer, migration | committed `e07e05a` on `feat/audit-report-processes`, parent follow-up in the same commit (informed person protected, cancelled audits excluded from coverage, MCP read test seed), fix `785550a` (verifier) | writer did not observe RED step by step (37 new tests fail on HEAD at import); parent RED/GREEN for its two follow-ups; test_audit* 257 OK, test_process* 94 OK, test_mcp_* 122 OK; PostgreSQL 17 test_migrations 54 OK (writer and verifier) |
| T5 | S5 (D7) | delegated writer, migration | in progress on `feat/document-retention` | |
| T5b | S5 (D8) | to route after T5 | pending | |
| T6 | S6 | delegated writer, migration | pending | |
| T7 | S7 | delegated writer, migration | pending | |
| T8 | S8 | delegated writer, migration | pending | |
| T9 | S9 | delegated writer, migration | pending | |
| T10 | S10 | parent inline (docs, ops advisories) | partial: MCP shutdown traceback `36e18e2`; ops R2-001, R2-002, R2-004 already fixed on main (PR #250) | RED: 2 filter tests + end-to-end shutdown test fails without the filter; GREEN: test_mcp_entrypoints 20 OK |
| T11 | S1, S2 | delegated writer: verifier probes as regression tests, plus the pre-existing `qms_get` overflow on ids above 2^63 | committed `fcfc104`; review follow-up `efdcc3f` | probes A-F pass on first run (behaviour already held); overflow RED 4 failures, GREEN test_mcp_read_tools 16 OK; seam on `03570cd`: 2962 tests, only the git-dependent static-files test errors in the archive copy (passes in the repo) |

Migrations run one task at a time so the Alembic chain stays linear. Shared documents (user guides, `docs/architecture/services.md`, the gap analysis) are edited by the parent at the end of each slice from the writers' notes.

## Log

- L1 (2026-12-24) User: «Pues sin prisa pero sin pausa, es decir, vamos a dejar el programa lo mejor posible, mejoras opcionales y resto de brechas de analisis hay que hacerlo ademas de actualizar el registro del documento que me estas diciendo.»
- L2 Mapping (read-only explorer): open gaps by class. CODE rows 4.1, 4.3, 4.4, 5.3, 6.2, 6.3, 7.1, 7.2, 7.5.3, 8.4, 8.7, 9.1.1, 9.2, 10.1, 10.2 and the domain model leftovers. UNE rows marked `[VERIFICAR]` at lines 141, 146, 149, 151, 156, 161, 167, 168, 169 and 179 of the gap analysis. OPS: external heartbeat, required 3.14 check, MCP shutdown traceback. DOC: stale lines 202, 206, 258, 331, 339, 347 and 365. Review advisories: audit log R3-001 to R3-003; 10.2 links R1-001, R1-002 / R3-001 and R3-002; ops R2-001, R2-002 and R2-004 still to recheck. The MCP registry has no read-only module concept (`Module`, `registry.py:75`; the write tools call the service directly, `operations.py:105-111`).
- L3 Decisions taken by the assistant as defaults, to report to the user: D1 to D21 as written in the specs. D3 reverses D13 of the previous feature, because the user now asks to close every gap. D21 declines the generic `Action` entity in favour of per-domain actions, which the application already uses.
- L4 Forecast: about 6,000 authored changed lines over ten tasks; eight migrations. Delivery: one PR per task, stacked to main.
- L5 T2: implementing the picker guard showed a data loss: without the risk read grant the form posted empty pickers and cleared links the viewer could not see. `_form_data` now leaves those keys out, so the service keeps them (pinned by a test). The delete button of risks and opportunities follows `risks.deletion_blocked`, which also covers a citation by a QMS change.
- L6 T1: the writer also bumped the module count in `tests/test_mcp_http.py` (66 to 67), outside its surface; accepted as necessary. Over MCP the policy never grants `API_TOKENS`, so token rows are hidden from every MCP reader, administrators included; the guides say so. MCP date filters of the audit log are in UTC, the screen's in the application time zone.
- L7 Verifier for T1 and T2 (range b3f72d8..03570cd, scratch copies): no blockers; every S1 and S2 bullet passes; `qms_modules` of the 66 other modules is byte-identical to the baseline for every role. Advisories: `qms_get` with an id above 2^63 fails with a bare error on every module (pre-existing; fixed in T11); `actors()` orders by id, the list by `occurred_at` (only differs for backdated rows); a cited risk gives no reason for the missing delete button (design). Probes A to F kept as tests in T11. The MCP shutdown fix also showed uvicorn's own one-line «Cancel N running task(s)» error, which stays.
- L8 Native review of the slice `b3f72d8..fcfc104` (granted by the user; lenses risk, resilience and reliability; T3's untracked files excluded): approved, lineage `review-7922e210754176c9`, acknowledged, authority burned. Advisories: R1-001 the delete button reveals that an unreadable record cites the risk (not reachable with today's matrix; design); R3-001 `actors()` used the greatest id rather than the latest moment, and R3-002 the update branch with a missing value had no test, both fixed in `efdcc3f` (test first: the latest-moment test failed, the update test already passed).
- L9 (2026-12-24) Assistant asked whether to publish the first slice (push, PR, merge on green CI, deploy to vulcano with backups, the user restarting with sudo). User chose «Esta y las siguientes (Recomendado)»: «Publico cada tanda verificada y revisada de esta mejora sin volver a preguntar: PR, fusión en verde, copias de seguridad, migraciones y despliegue; solo te aviso para el reinicio con sudo.»
- L10 T3: the writer chose `Numeric(12,3)` for the quantity (kilograms and litres are common). On PostgreSQL eight older migration tests failed because they compared whole rows of `no_conformidades` at the head; they now compare the columns each row had when read (`_named_rows`, `_assert_rows_kept`), so later columns do not break them. A `logs/` directory left by an offline `flask db` command broke `test_auth_bootstrap`; removed. Slice 1 published as PR #253 (merge pending on green CI).
- L11 (2026-12-24) PR #253 merged as `771d476` (both checks green); its deploy waits to go out with T3, so the user restarts once. Stale lines of the gap analysis fixed (`9aa6962`). Assistant asked whether to make «Python 3.14 tests» a required check on main; user chose «Sí, hazla obligatoria (Recomendado)». Done with `gh api` (required contexts now `Python 3.11 tests`, `Python 3.14 tests`, strict) and documented in `docs/operaciones.md` (`f684083`).
- L12 (2026-12-24) Mapping for D8 showed about 30 services with an administrator hard delete, not a few legacy registers. Assistant asked how to close the 7.5.3 hard-delete gap, with three options. User chose «Borrar con motivo (Recomendado)»: «El borrado sigue siendo solo de administradores, pero exige escribir el motivo, que queda en el registro de auditoría junto con la instantánea del registro borrado. Un cambio en un solo punto (el borrado común y su formulario); por MCP ya no se puede borrar.» S5's D8 bullet rewritten; task T5b added.
- L13 Verifier for T3 (e7959c3..d05757d, PostgreSQL 17): no blockers; every S3 bullet passes; `qms_modules` differs only in `no_conformidades` and `auditorias` as intended. Advisory 1 is a real defect: `999999999.9995` passes the limit before rounding and overflows `Numeric(12,3)` (a 500 on PostgreSQL); fixed on the T3 branch with its probes kept as tests. Advisory 3: the list's legacy-text column was replaced by «Producto o lote» (the text stays on the page and PDF); reported to the user.
- L14 Native review of T3 (`e7959c3..dfee01e`, granted): approved, lineage `review-469ce35251fba42b`, acknowledged, authority burned. Its finding (a huge negative quantity failing the rounding: a 500) is fixed in `7122416`; advisory R4-001 (a form opened before the deploy and saved after it drops a change to the legacy text) accepted and stated in the PR. T3 published as PR #254. Verifier for T4 (`d05757d..e07e05a`, PostgreSQL 17): no blockers; advisory 1 (MCP `lineas` keys «1» and «01» collide and one is lost) fixed in `785550a`; advisories 2 and 3 accepted (partial report on a legacy completed audit refused; the date message when moving the audit date). Native review of T4: the whole branch slice exceeded the reviewer context budget, so the candidate is the two code commits `56348fa..785550a` (granted; lineage `review-1cd57154d29f4b55`). The fixes for T3 and T4 were made in worktrees under `../iso9001-worktrees/` because T5's writer works in the main tree.
