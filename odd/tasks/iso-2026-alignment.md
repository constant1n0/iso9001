# ISO 9001:2026 alignment

Objective: move the coverage self-assessment from the ISO 9001:2015 structure to ISO 9001:2026, then close the 2026 gaps one slice at a time. Second feature of the full ISO 9001:2026 coverage goal.
Branch: `feat/iso-2026-alignment`, stacked on `feat/equipment-identification-protection` at `ba47b19` (PR #238, not merged yet; both change `docs/analisis-brechas-iso-9001.md`). Delivery strategy: `ask-on-risk`; open the pull request against `main` after PR #238 merges.
Test runner: `~/workspace/iso9001-worktrees/user-management/venv/bin/python -m unittest discover -s tests -p '<pattern>'` (unittest; no pytest, no `.venv`).

## Specs

- **S1 — The gap analysis follows the 2026 structure.** Derived from the user's goal «cubrir la iso9001 2026 al completo» (L1); no other user wording exists for this slice.
  - Scope: `docs/analisis-brechas-iso-9001.md` only. Rows, scope list, summary counts, «Norma de referencia», impact table and roadmap follow the 2026 table of contents: 6.1 split into 6.1.1, 6.1.2 and 6.1.3; 10.3 removed and absorbed into 10.1 «Mejora continua»; 9.2.2 «Programa de auditoría interna»; no fourth-level numbers (8.2.3.1, 10.2.1 and similar become 8.2.3, 10.2). The roadmap no longer lists 9.3.2 e as pending (row 6.1 already says it is delivered).
  - Acceptance: each row whose clause has a candidate 2026 change is rated against it, using the map in L3; a candidate the application lacks makes the row Partial, with the missing piece named and marked `[VERIFICAR]` because its wording comes from secondary sources. The summary counts match the rows. Clause titles and numbers match the 2026 table of contents.
  - Assumption A1: candidate changes are treated as requirements until the UNE-EN ISO 9001:2026 text is available, because the goal is full coverage and a missing requirement is worse than an unneeded field.
  - Assumption A2: no code, data or label changes in this task. The scope catalogue (`app/services/qms_scope.py`, persisted applicability rows that still list 10.3) and labels such as «8.2.3.1» and «Salidas de la revisión» are later tasks.
- **S2 — Each internal audit records its objectives (9.2.2).** Candidate 2026 change: «each internal audit has defined objectives besides criteria and scope» (secondary sources, L2).
  - Scope: `Auditoria` gains an `objetivos` free-text field next to `alcance` and `criterios`; web form and audit page, the audits MCP module, any audit report or export that shows scope and criteria, user guides (ES/EN), `docs/mcp.md` and row 9.2 of the gap analysis.
  - Acceptance: objectives can be set and changed wherever scope and criteria can, are stored, audited and shown next to them.
  - Assumption A3: `objetivos` is optional, like `alcance` and `criterios` (`app/services/audits.py:25-31`), so existing audits and MCP clients keep working; an empty value shows the same placeholder those fields use.

Applicable checks: S1 is passive documentation: structural readback (every row, count and cross-reference). S2: one RED test per rule through the public interface (service, web, MCP); one preservation test for the existing audit commands it touches; additive migration with upgrade and downgrade; focused audit and migration tests; full suite; PostgreSQL run in a disposable container.

## Tasks

- **T1** — S1 — route: delegated writer (context backstop: the parent holds the previous slice, the review and the 2026 map; advisory estimate, not telemetry) — status: done (passive documentation, structural readback) — commit: the `docs(gap-analysis)` commit that follows `ba47b19`
- **T2** — S2 — route: delegated writer, in parallel with T1 (disjoint surfaces; the parent edits row 9.2 of the gap analysis at the end) and context backstop — status: pending

## Log

- **L1** (2026-12-09) User request, verbatim: «con 100% me referia a cubrir la iso9001 2026 al completo, vamos a por ello». Previous slice: `odd/tasks/equipment-identification-protection.md` (7.1.5, PR #238).
- **L2** (2026-12-09) Public research (Engram topic `iso9001/iso-9001-2026-research`): sixth edition published 2026-09-16; the free preview ends at clause 3.8; structure changes and candidate requirement changes come from the table of contents and secondary sources.
- **L3** (2026-12-09) Read-only map of the 14 candidate changes against the code (parent spot check: `Auditoria` has `alcance` and `criterios` but no `objetivos`, `app/models.py:1009-1010`):
  - Covered: 6.3 (communication optional), 7.1.6, 8.2.3/8.2.4, 9.1.3/9.3.2 separate risk and opportunity effectiveness (`app/services/risk_effectiveness.py`), 9.3.2 c (`app/services/management_reviews.py`).
  - Wording only: 9.3.3 «resultados» instead of «salidas».
  - Partial: 4.2 c (no per-requirement decision on what the QMS addresses), 5.3 (integrity during changes; roles communicated and understood).
  - Gap: 5.1.1 quality culture and ethics (`LeadershipEvidence` codes fixed by a CHECK), 7.3 awareness of quality culture and ethics (`app/services/awareness.py:29-34`, topics a–d fixed by a CHECK), 8.2.1 e contingency communication, 8.3.2/8.3.5 interested-party involvement and information for intended purpose, 8.4.3 information communicated to providers, 9.2.2 per-audit objectives.
  - Document: the scope list, counts, «Norma de referencia», rows 6.1, 9.2, 10.1, 10.3, fourth-level numbers and the roadmap (row 1 still lists 9.3.2 e as pending) follow the 2015 structure.
  - Proposed order after T1 and T2: 7.3 with 5.1.1 (one wording decision), 8.4.3, then 8.2.1 e, 6.3, 4.2 c, 5.3 and 8.3, then the scope catalogue and labels.
- **L4** (2026-12-09) T1 writer: `done`, S1 with A1 and A2, only `docs/analisis-brechas-iso-9001.md` (69 insertions, 34 deletions). The 2026 re-evaluation has 35 rows: 27 covered, 8 partial (4.2, 5.1, 5.3, 7.3, 8.2, 8.3, 8.4, 9.2), each partial row marked «(2015: C)» and its missing piece `[VERIFICAR]`; 6.1 split into 6.1.1–6.1.3; 10.3 merged into 10.1 «Mejora continua»; roadmap row 1 now leaves only the 10.2 item about nonconformities citing risks pending; a new table lists the 8 pending 2026 items. Checks: `git diff --check` clean; the only fourth-level number left is the sentence listing the removed numbers; every `10.3` mention explains the absorption or the pending scope catalogue. Parent readback: the summary lists 27 + 8 codes for 35 rows. Writer questions settled by the parent: 6.3 stays covered (communication is optional, not a gap; it leaves the proposed order); a row with one missing candidate is rated P, not N. Row 9.2 changes when T2 lands.
