# Audit log screen and 10.2 nonconformity links
Objective: close two gaps from `docs/analisis-brechas-iso-9001.md`: the audit log has no screen, and nonconformities cannot cite risks, opportunities, QMS changes or similar nonconformities (10.2).
Branches: `feat/audit-log-screen` (T1), then `feat/nc-10-2-links` stacked on it (T2). Delivery: stacked PRs to main, published only when the user says so. Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repo root (SQLite; `tests/test_migrations.py` needs `TEST_POSTGRES_URI`).

## Specs

### S1. Audit log screen
Gap, quoted from `docs/analisis-brechas-iso-9001.md` (Brechas transversales): «El registro de auditoría no puede consultarse en la aplicación. Todos los modelos se auditan (`services/audit.py:45`, `AUDITED_MODELS`) y las filas son de solo inserción (`:183-190`). Sin embargo, el registro solo tiene una entrada en la política de permisos (`policy.py:133`): ni pantalla ni módulo MCP. El historial debe mostrarse a un auditor desde la base de datos.» Row 7.5.3 also lists «Sin pantalla para consultar el registro de auditoría».

Acceptance:
- A web screen lists audit log rows, newest first, with pagination. It is reachable from the navigation for the roles that may read `Resource.AUDIT_LOG` (Administrador, Auditor) and refused for the others.
- Filters on indexed columns only: register (`entity_type`), record id (`entity_id`), user (`actor_user_id`), action (create/update/delete), and a date range on `occurred_at`. Invalid filter values never raise a server error.
- An entry page shows who, when, channel and action. For an update it shows each changed key with its value before and after; for a create or a delete it shows the full snapshot.
- (Decision D2) Rows of `api_tokens` are shown only to roles that may read `Resource.API_TOKENS` (today Administrador), in the list, the filters, the counts and the entry page.
- (Decision D3) Keys for which `audit.is_sensitive` is true are dropped again at display time, and every value is rendered escaped.
- The screen is read-only: it offers no create, edit or delete.
- Out of scope (D7): an MCP module for the audit log, and history cards on each record's own page.

### S2. Nonconformity links for 10.2
Gap, quoted from the 10.2 row: «Menor: sin vínculo con los riesgos ni con los cambios del SGC (acciones de 10.2; la letra de cada elemento de la lista `[VERIFICAR]` en el texto UNE de 2026), y sin registro de no conformidades similares.» Rows 6.1.1 and 6.1.2 also say «las no conformidades no citan riesgos (10.2)».

Acceptance:
- A nonconformity can cite the risks and (assumption D8) the opportunities that were updated because of it, and the other nonconformities that are similar to it. Each citation is a many-to-many link stored in its own association table, created by an Alembic migration.
- A nonconformity cannot cite itself as similar. Unknown ids are refused with a validation message, never a server error.
- (D9) Changes to the QMS are already recorded from the change side (`CambioSGC.no_conformidad_id`, origin `no_conformidad`); the nonconformity page and PDF list the changes that originate from it. No new column for this.
- (D10) The links are edited with the nonconformity's other fields, under the same rule: not once it is closed or cancelled.
- (D11) Deleting a risk or opportunity cited by a nonconformity is refused, and so is deleting a nonconformity that another one cites as similar; deleting a nonconformity removes its own citations.
- The web form, the detail page, the PDF and the MCP nonconformity module show and accept the links. On MCP they are new optional fields, so existing clients keep working.
- The risk and opportunity pages show which nonconformities cite them; the nonconformity page shows which nonconformities cite it as similar.
- Out of scope (D13): the legacy free-text `accion_correctiva` stays as it is.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S1 | delegated writer (parallel with T2, disjoint surfaces) | committed `c63a9a2` + fix `3fa5280` on `feat/audit-log-screen` | RED: service tests ImportError, screen tests 404; GREEN: test_audit_log_* 33 OK, test_public_policy* 18 OK, test_audit_service 28 OK |
| T2 | S2 | delegated writer (parallel with T1, disjoint surfaces) | committed `b251e5c` + regression tests `1687562` on `feat/nc-10-2-links` | RED: unknown-key and missing-text failures (17 errors, 2 failures of 21; 4 failures, 7 errors of 11); GREEN: test_nonconformity* 125 OK, test_risk* 93 OK, test_mcp_modules 21 OK, test_qms_change* 70 OK; migration `c2e4a6b8d0f1` |
| T3 | S1, S2 | parent: shared docs (`docs/analisis-brechas-iso-9001.md`, user guides, `docs/architecture/services.md`), seam check (full suite once), commits | done | seam: 2939 tests on PostgreSQL 17, 1 failure (citation invariant, fixed in the test), test_documentation* OK |
| T4 | S1, S2 | independent verifiers (T1 Risk item 2, T2 Risk item 1), then native review per slice | done: verifiers, then native review approved and acknowledged for both slices | T1: 1 blocker (DST day end) + 1 judgment (impossible ids ignored), fixed in `3fa5280` test-first; T2: no blockers, PG17 `test_migrations` 52 OK, 2 probes kept as tests |

## Log

- L1 (2026-12-23) User: «Que le queda al programa para estar completo?» Assistant recommendation: «Mi recomendación es empezar por la pantalla del registro de auditoría y los vínculos de 10.2, porque es lo primero que pide un auditor. ¿Empiezo por ahí?» User: «si».
- L2 Mapping (read-only explorer): `AuditLog` at `app/models.py:4617` with indexes `(entity_type, entity_id, id)`, `occurred_at`, `actor_user_id`; update rows keep only changed keys; redaction is by column name (`password`, `token`, `secret`); `User` and `ApiToken` rows are written by their services despite the exclusion from `AUDITED_MODELS`; policy grants audit log read to Administrador and Auditor, `API_TOKENS` read to Administrador only. Nothing links nonconformities to risks or opportunities; `CambioSGC` already cites a nonconformity as its origin. Copy patterns: `routes/satisfaction_target_routes.py` list screen; many-to-many from commits `1a7bedd` (role citations) and `38d4a0e` (design stakeholders). Alembic head `f4b6d8a0c2e3`.
- L3 Decisions taken by the assistant as defaults, to report to the user: D2 (api token rows for administrators only), D3 (scrub again and escape at display), D7 (no MCP module or per-record history now), D8 (opportunities included, since 10.2 asks to update «riesgos y oportunidades»; assumption), D9 (changes listed from the existing origin link), D10 (links follow the edit rule of the nonconformity), D11 (cited records cannot be deleted), D13 (`accion_correctiva` unchanged).
- L4 Forecast: T1 about 500 changed lines, T2 about 800, T3 about 100. Two PRs.
- L5 Seam check (full suite with `TEST_POSTGRES_URI` on a throwaway PostgreSQL 17): 2939 tests, 1 failure, `test_review_advisories_independent` A8. Its invariant lists every RESTRICT foreign key to `no_conformidades`; the new link tables were missing. Fixed in the test: own citations (`nc_id`) go with the nonconformity, and `nc_similares.similar_id` refuses through `CITED_AS_SIMILAR`, with a new `similar` subtest. The file then passes. T1 committed as `c63a9a2`.
- L6 Verifiers. T1 (`c63a9a2`): every S1 bullet passes except one blocker: the inclusive «Hasta» day ended 24 hours after local midnight, wrong on the 23-hour and 25-hour daylight saving days. A second finding: an impossible id (`-1`, `0`, beyond the column) was ignored, so the list showed everything while the filter showed the id. Both were fixed test-first in `3fa5280` (5 new tests RED, then 36 OK). The id now matches nothing; unknown actions are still ignored. T2 (`cf49adf`, now `b251e5c` after restacking on the fix): every S2 bullet passes, no blockers, and `tests/test_migrations.py` gives 52 OK on PostgreSQL 17. Advisories, accepted: a web post without the pickers clears the links (browsers always send them); a risk cited by a closed nonconformity stays undeletable until an administrator reopens it; the pickers load every record. Two probes were kept as tests: delete refusals with SQLite foreign keys off, and two nonconformities citing each other.
- L7 Native review (granted by the user for each slice, lenses risk and reliability). Slice 1, `8856777..3fa5280`, lineage `review-0950a0493f7a2b11`: approved, authority burned. Advisories (non-blocking, later work): R3-001, `actors()` labels a user with `max(actor_label)`, the alphabetically last label, not the latest; R3-002 and R3-003, suggestions on the pagination links and the snapshot table. Slice 2, `3fa5280..1687562`, lineage `review-e9965897f02bfaf7`: approved, authority burned. Advisories: R1-001 on the link cards in `_vinculos.html`; R1-002 and R3-001, `_link_choices` loads every risk, opportunity and nonconformity into the pickers; R3-002 on the delete guard in `riesgos/detail.html`. Not published yet: push, PRs, merge and deploy await the user's decision.
