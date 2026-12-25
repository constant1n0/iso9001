# Web interface refresh: navigation, dashboards and a calmer industrial look
Objective: evolve the industrial theme into a calmer, more minimal interface, regroup the overloaded sidebar, make every working module reachable from the web, and review the dashboards.
Branch: `feat/ui-refresh`; delivery `ask-on-risk`; publishing needs the user's go-ahead (the standing authorization of Log L9 in `odd/tasks/quality-hardening.md` covered that feature only). Runner: `venv/bin/python -m unittest discover -s tests -p '<pattern>'` from the repo root.

## Specs

User requests quoted verbatim (2026-12-25). Decisions D# are defaults taken by the assistant and reported to the user before publishing.

### S1. The striped band
- «la banda amarilla y negra parece de obra, preferiria algo mas elegante manteniendo los colores»
- (D1) The stripes go from the screens and the PDFs. The login panel and the PDF header keep a single solid canary rule; the sidebar keeps the canary brand mark, and the current link gets a thin canary marker.

### S2. The sidebar
- «el panel lateral ha quedado muy sobrecargado, hay que pensar coo mostrar cada apartado, englobandolo en categorias o no lo se»
- (D2) The sidebar shows the Panel, then one folding section per chapter of ISO 9001:2026 (4 Contexto, 5 Liderazgo, 6 Planificación, 7 Apoyo, 8 Operación, 9 Evaluación del desempeño, 10 Mejora), then Administración; links inside a section follow clause order. Only the section of the current page opens. «Mi perfil» leaves the sidebar: it stays in the top bar, also on small screens.
- (D3) The top bar names the chapter and the page of the current link («Planificación · Riesgos»), taken from the sidebar; pages outside the sections keep their own text (the Panel, the profile, corrective actions).

### S3. A more minimal, pleasant look
- «ademas habria que darle un aire mas minimalista, como base el aspecto industrial estaba bien pero hay que evolucionarlo para que sea mas agradable ytrabajar»
- (D4) Same black, bone and canary, used with more restraint: canary only for the brand mark, the main action, the current place and focus. The condensed face is kept for titles and figures; navigation, labels, buttons, table headers and badges use the text face in sentence case instead of condensed capitals; the monospaced face stays for dates, codes and figures. Softer corners (4 px controls, 6 px panels) and quieter borders.

### S4. Every working module reachable from the web
- «hay que revisar que via web se vean todos los puntos que ya funcionan en el programa»
- (D5) Every working module already opens from the web (Log L4). The quality policy (5.2), which only the document page linked, gets a sidebar link to the documents list narrowed to its category.

### S5. The dashboards
- «y revisar tambien los paneles»

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S2, S4, S5 | delegated read-only explorer (mapping trigger: about 60 blueprints, the MCP registry, the dashboard and the layout tests) | done | Log L4 |
| T2 | S1, S3 | parent inline | done, full suite pending | `app.css` tokens, type and components; `pdf.css` rule; RED on the base: no-stripes test 2 failures |
| T3 | S2 | parent inline | done, full suite pending | `base.html` chapter sections and derived breadcrumb (104 hand-written breadcrumbs removed); RED on the base: chapter test 3 failures, open-section test 6, breadcrumb test 3, register groups 6 errors |
| T4 | S4 | parent inline | done, full suite pending | policy link (D5); RED on the base within the navigation tests |
| T5 | S5 | parent inline after a second read-only mapping (the predicates of five lists) | mapping running | — |
| T6 | S1-S5 | parent inline: local preview, screenshots, the user's review | pending | — |

## Log

- L1 (2026-12-25) User: «En cuanto a la web, hay que cambiar un par de cosas, la banda amarilla y negra parece de obra, preferiria algo mas elegante manteniendo los colores, por otro lado el panel lateral ha quedado muy sobrecargado, hay que pensar coo mostrar cada apartado, englobandolo en categorias o no lo se, ademas habria que darle un aire mas minimalista, como base el aspecto industrial estaba bien pero hay que evolucionarlo para que sea mas agradable ytrabajar. Creo que tienes skills cargadas para diseño web que podrán ser utiles.»
- L2 (2026-12-25) User, while the mapping started: «Por cierto hay que revisar que via web se vean todos los puntos que ya funcionan en el programa y revisar tambien los paneles»
- L3 Starting point (`main` at `eda1e32`): the theme lives in `app/static/css/app.css` (491 lines; black `#0a0a0a`, bone `#ede8dc`, canary `#fff000`; Barlow Condensed in capitals for headings, navigation, buttons and labels; IBM Plex Sans body; IBM Plex Mono labels). The striped band is the `--hazard` gradient on top of the sidebar and of the login panel (`app.css:99`, `:205`, `:470`) and `.hazard` in `app/static/css/pdf.css:44`. The sidebar is the `nav_sections` list in `app/templates/base.html:18-85`: 45 links in 10 groups, with «Calidad» holding 17 and four groups holding one link each. The design skill `frontend-design` was loaded.
- L4 Mapping (T1): 52 blueprints; every working module opens from the web, from the sidebar or from its parent record (corrective actions from the nonconformity, supplier verifications and evaluations from the supplier, leadership coverage from leadership, review actions from the reviews). Four legacy blueprints are JSON only. No MCP module lacks a screen. Process indicators (9.1.1) and an internal policy screen do not exist as modules; the policy is a document plus the public page `/politica-calidad`, linked only from the document page. The dashboard summarises audits, nonconformities, training, document reviews, objectives, risks, changes, suppliers, context and review actions; it says nothing of complaints, improvements, calibrations, infrastructure maintenance, operational controls, orders, production, release or design. Layout tests pin `class="nav__group">…<`, `class="nav__link" href="…"` followed by `aria-current`, `<span class="nav__code">`, `class="user-chip"` and the footer «Cláusulas ISO 9001:2026».
- L5 T2 to T4 implemented inline. The tests that pinned the old group names (`test_ui_permissions`, `test_register_screens`) now pin the chapters; new tests: chapters and folding, the open section, the policy narrowing, the derived breadcrumb, no stripes in the stylesheets. All failed on a copy of `main` and pass on the branch. Local preview with a seeded SQLite database (scratchpad, no `.env`), screenshots before and after with headless Chrome: the sidebar went from 45 visible links to 9 headings; the dashboard shows seven «nothing pending» cards out of ten, which T5 addresses.
