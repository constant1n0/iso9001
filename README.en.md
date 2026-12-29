# ISO 9001 QMS

[![CI](https://github.com/constant1n0/iso9001/actions/workflows/ci.yml/badge.svg)](https://github.com/constant1n0/iso9001/actions/workflows/ci.yml)
[![Licence: GPL v3](https://img.shields.io/badge/licence-GPL%20v3-blue.svg)](LICENSE)
![Python 3.11 and 3.14](https://img.shields.io/badge/python-3.11%20%7C%203.14-blue.svg)

[Versión en español](README.md)

**A quality management system for ISO 9001:2026, auditable from end to end,
in which people and AI agents work on the same records.**

![Dashboard: audits, open nonconformities, average satisfaction and the notices that need attention](docs/img/dashboard.png)

This free web application holds the records of a quality management system
(QMS): nonconformities and corrective actions, document control, internal
audits, risks, quality objectives, management review, staff competence and the
other records the standard asks for. It is meant for companies and
organizations that set up or maintain a QMS in line with ISO 9001:2026 and
need to show an auditor who did what, when and with what result.

The interface is in Spanish, and you install the application on your own
server.

Spanish is the reference language of this project: changes are written in
Spanish first. This file and the [user guide](docs/user-guide.md) are
translations; the operations guide, the MCP guide and the gap analysis exist
in Spanish only.

## Try it in a few minutes

You only need Docker with the Compose plugin.

```bash
git clone https://github.com/constant1n0/iso9001.git
cd iso9001
docker compose up -d --build --wait
docker compose exec web flask --app run.py seed-demo
```

The last command loads a fictional company, «Talleres Ejemplo, S.L.», and
prints three users (`admin.demo`, `auditor.demo` and `operativo.demo`) with
their password. Open `http://localhost:8000` and sign in. The first time, the
image takes a few minutes to build.

| If you want to… | Do this |
|---|---|
| Start with your own data | On a new installation, replace the last command with `docker compose exec web flask --app run.py create-admin` |
| Learn the settings, where the data lives and how to update | Read [Instalación con Docker Compose](docs/operaciones.md#instalación-con-docker-compose) (in Spanish) |
| Install it without Docker, or run it in production behind HTTPS | Follow the [operations guide](docs/operaciones.md) (in Spanish) |

Use `http://localhost:8000` exactly: without HTTPS, the browser keeps the
session only on `localhost`.

## What it solves

- **Traceability ready for the audit.** Every change goes through a single
  service layer that checks permissions, validates the data and writes the
  audit log: who, when, through which channel, and the values before and after
  the change. Users are deactivated and documents are withdrawn; neither is
  deleted, and the superseded revisions of a document are kept as evidence.
- **The rules of the standard, applied by the system.** Three roles
  (Administrador, Auditor and Operativo) decide what each account can view,
  create, edit, delete or approve. Each record follows its states: a document
  is reviewed, approved and published; the effectiveness of a corrective
  action is verified; a management review is held and its inputs are frozen.
- **AI agents under control.** An administrator issues each agent a revocable
  API token that acts as one specific user and can only narrow the permissions
  of that user's role. What an agent records appears in the audit log under
  that user's name. An agent never deletes, never writes documents and never
  manages tokens; verifying corrective actions, closing nonconformities,
  approving audit programmes, holding management reviews, and answering,
  closing, cancelling or reopening complaints are done on the web only.
- **Evidence in PDF and notices by e-mail.** PDF reports of nonconformities,
  audits and their programmes, quality objectives, training, satisfaction
  surveys and the minutes of the management review; a monthly quality report
  that administrators receive on the 1st of each month, and scheduled notices
  of upcoming audits and of pending document reviews.
- **With your company's identity.** The name, the logo and the outgoing mail
  server are set from the web. The name and the logo appear in the menu and in
  the PDFs, and e-mails are sent in the company's name.
- **Free software, on your own server.** GPL v3 licence. It runs on
  PostgreSQL, Redis, Celery and Gunicorn behind a reverse proxy, and the
  interface loads no third-party resources.

## Screenshots

These are screens of the application with the demo data, not retouched. They
are regenerated with [`tools/screenshots/`](tools/screenshots/README.md).

| Nonconformities and corrective actions | Document control |
|---|---|
| ![Corrective actions of a nonconformity: one verified as effective and one waiting to be verified](docs/img/nonconformity.png) | ![Revision history of a document, with author, approver, dates and summary of changes](docs/img/document-revisions.png) |
| **Risks and opportunities** | **Competence matrix** |
| ![Heat map of the risks by probability and impact, with the list of risks below](docs/img/risk-heat-map.png) | ![Competence matrix by role: met, expired, pending evaluation and missing](docs/img/competence-matrix.png) |
| **Dashboard trends** | **Audit log** |
| ![Dashboard charts: open and closed nonconformities, and customer satisfaction by month](docs/img/dashboard-trends.png) | ![Audit log with the date, user, channel, action and record of each change](docs/img/audit-log.png) |
| **Your company's data** | **Management review minutes** |
| ![Settings screen with the company data and its logo](docs/img/settings.png) | <img src="docs/img/management-review-minutes.png" alt="First page of the PDF minutes of a management review" width="340"> |

## Modules

The menu follows the chapters of the standard, and each module shows the
clause it covers. The menu labels are in Spanish; the
[user guide](docs/user-guide.md) gives each one next to its English name.

| Chapter of ISO 9001:2026 | Screens |
|---|---|
| **4 Context** | Context issues (4.1), Interested parties (4.2), QMS scope (4.3), Processes (4.4) |
| **5 Leadership** | Leadership (5.1), Quality policy (5.2), Roles and responsibilities (5.3) |
| **6 Planning** | Risks and Opportunities (6.1), Quality objectives (6.2), Changes (6.3) |
| **7 Support** | Training resources (7.1), Infrastructure (7.1.3), Process environment (7.1.4), Measuring equipment and calibrations (7.1.5), Knowledge and lessons (7.1.6), People, Required competences, Competence matrix and Training (7.2), Awareness sessions and Read confirmations (7.3), Communication plan (7.4), Documents (7.5) |
| **8 Operation** | Operational controls (8.1), Customers and Orders and contracts (8.2), Design and development (8.3), External providers (8.4), Production and service (8.5), Release (8.6) |
| **9 Performance evaluation** | Audit indicators (9.1), Complaints, Satisfaction, Satisfaction targets and Satisfaction analysis (9.1.2), Audits (9.2), Audit programmes (9.2.2), Management review (9.3) |
| **10 Improvement** | Improvements (10.1), Nonconformities (10.2) |
| **Administration** | Users, Audit log and Settings (company data, logo and outgoing mail server) |
| **General** | Dashboard; the ISO 9001 guide, which explains chapters 0 to 3 and links each clause of chapters 4 to 10 to its screen; each user's profile and API tokens, and the public page of the quality policy |

The [user guide](docs/user-guide.md) explains every screen, the permissions of
each role and the rules of each module. The
[gap analysis](docs/analisis-brechas-iso-9001.md) (in Spanish) records how
each clause of the standard is covered.

## AI agents

The MCP server (`app/mcp_server/`) lets AI agents read and write in the QMS as
a user, under the same rules as the web. Its configuration is documented for
Claude Code, Codex, Pi, OpenCode, OpenClaw and Claude Desktop.

Administrators issue API tokens from a command line on the server with
`flask --app run.py create-api-token`, list them with `list-api-tokens` and
revoke them with `revoke-api-token` (see the
[operations guide](docs/operaciones.md#tokens-de-api), in Spanish). With
Docker Compose, the MCP server starts with the `mcp` profile. Its deployment
and the configuration of each client are in [`docs/mcp.md`](docs/mcp.md) (in
Spanish).

## Documentation

| Document | Contents |
|---|---|
| [User guide](docs/user-guide.md) | Every module, the roles, the workflows, the PDFs and the e-mails |
| [Guía de usuario](docs/guia-de-usuario.md) | The user guide in Spanish, the reference version |
| [Guía de operaciones](docs/operaciones.md) | Installation with and without Docker Compose, configuration, demo data, PostgreSQL, Redis and Celery, Gunicorn, the reverse proxy and systemd, deployment, backups, monitoring, security and continuous integration (in Spanish) |
| [Servidor MCP](docs/mcp.md) | Tokens, the MCP server and the configuration of AI agent clients (in Spanish) |
| [Análisis de brechas ISO 9001](docs/analisis-brechas-iso-9001.md) | How each clause of the standard is covered (in Spanish) |
| [Service layer](docs/architecture/services.md) | Architecture, permission matrix, state rules and how to write an adapter (for developers) |

## Contributing

Issues and pull requests are welcome. The
[contributing guide](CONTRIBUTING.md) (in Spanish) explains how to set up the
environment, how the code is organized and what a change must meet. To report
a vulnerability, follow the [security policy](SECURITY.md).

Everyone who takes part agrees to follow the
[code of conduct](CODE_OF_CONDUCT.md) (in Spanish).

## Licence

GNU General Public License v3.0; see [LICENSE](LICENSE).
