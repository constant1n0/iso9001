# User guide

> **Translation.** This guide is the English translation of the
> [Guía de usuario](guia-de-usuario.md), which is the reference: changes are
> written in the Spanish guide first, and if the two differ, the Spanish guide
> applies.

This guide is for the people who use the ISO 9001 QMS in a web browser:
quality staff, managers and auditors. It explains each screen, what you can
do there with your role, and which rules the system enforces. It covers the
quality management system requirements of ISO 9001:2026 that the application
records.

The interface is in Spanish. This guide quotes its labels exactly, in bold,
with an English gloss the first time they appear: for example **No
conformidades** (nonconformities). A [glossary](#glossary) at the end lists the
most frequent terms.

Installation and server administration are in the
[operations guide](operaciones.md) (in Spanish).

## Contents

- [Signing in and your account](#signing-in-and-your-account)
- [Working with the screens](#working-with-the-screens)
- [Roles and access](#roles-and-access)
- [Dashboard](#dashboard)
- [Users](#users)
- [Audit log](#audit-log)
- [Settings](#settings)
- [People and competence](#people-and-competence)
- [Nonconformities and corrective actions](#nonconformities-and-corrective-actions)
- [Document control](#document-control)
- [Audit programme, audits and findings](#audit-programme-audits-and-findings)
- [Organization context](#organization-context)
- [Interested parties](#interested-parties)
- [QMS scope](#qms-scope)
- [Processes](#processes)
- [Risks and opportunities](#risks-and-opportunities)
- [Quality objectives](#quality-objectives)
- [Changes to the QMS](#changes-to-the-qms)
- [External providers](#external-providers)
- [Management review](#management-review)
- [Measuring equipment and calibrations](#measuring-equipment-and-calibrations)
- [Leadership evidence and awareness sessions](#leadership-evidence-and-awareness-sessions)
- [Design and development](#design-and-development)
- [Other registers](#other-registers)
- [Reports and e-mail notifications](#reports-and-e-mail-notifications)
- [Glossary](#glossary)

## Signing in and your account

### Signing in

1. Open the application's address. You see the **Acceso** (sign-in) page.
2. Type your **Usuario** (user name) and **Contraseña** (password) and press
   **Entrar** (sign in).
3. You land on the **Panel de control** (dashboard).

Wrong credentials, and accounts that an administrator has deactivated, get the
same message: **Credenciales inválidas**. After five attempts in one minute
from the same place, further attempts are refused for a while.

There is no public registration: an administrator creates your account (see
[Users](#users)). To leave, press **Salir** (sign out) in the top bar. The
session also ends by itself when you close the browser, after eight hours
without activity and, even while you keep working, twelve hours after you
signed in; the sign-in page says so with a message, and you just sign in
again. On a shared computer, press **Salir** or close the browser when you
finish.

### Forgotten password

1. On the sign-in page, follow **¿Has olvidado tu contraseña?** (forgotten
   your password?).
2. On **Recuperar contraseña** (recover password), type the e-mail address of
   your account and press **Enviar enlace** (send link).
3. The page always answers that an e-mail has been sent, whether or not the
   address belongs to an active account, so nobody can use it to discover
   accounts.
4. Open the link in the e-mail. It expires after one hour and stops working
   once the password changes.
5. On **Nueva contraseña** (new password), type the new password twice (at
   least 8 characters) and press **Guardar contraseña** (save password). Then
   sign in with it.

An administrator can also send you the link from the user list (see
[Users](#users)).

### Your profile

**Mi perfil** (my profile, `/perfil/`) is open to every user. Reach it by
clicking your user name in the top bar.

- **Datos de la cuenta** (account data): your user name, e-mail address, role
  and account state. Only an administrator changes your role.
- **Cambiar correo electrónico** (change e-mail): type the **Nuevo correo
  electrónico** and your **Contraseña actual** (current password), then press
  **Cambiar correo**. An address already used by another account is refused.
- **Cambiar contraseña** (change password): type the **Contraseña actual**,
  the **Nueva contraseña** (at least 8 characters, different from the current
  one) and **Confirmar nueva contraseña**, then press **Cambiar contraseña**.
- The two forms share a limit of ten attempts per hour for your account. A
  wrong current password shows **La contraseña actual no es correcta.**
- **Mis tokens de API** (my API tokens): the tokens issued to you for AI
  agents, with their **Nombre**, **Prefijo**, **Permisos** (scopes),
  **Estado** (**Activo**, **Caducado** expired, **Revocado** revoked),
  **Caduca** (expiry) and **Último uso** (last use). **Revocar** stops a token
  at once. The secret is never shown again after it is issued; tokens are
  issued from the server's command line (see
  [Agents and API tokens](#agents-and-api-tokens)).

## Working with the screens

### Navigation

The menu on the left groups the modules by chapter of ISO 9001:2026. A chapter
unfolds when you click it; when you open a page, its chapter stays unfolded and
the others fold. Each entry shows the clause it supports. You only see the
entries your role can read.

| Chapter | Entries |
|---|---|
| (top) | **Panel** (dashboard), **Guía ISO 9001** (ISO 9001 guide) |
| **4 Contexto** (context) | **Cuestiones del contexto** 4.1, **Partes interesadas** 4.2, **Alcance del SGC** 4.3, **Procesos** 4.4 |
| **5 Liderazgo** (leadership) | **Liderazgo** 5.1, **Política de la calidad** 5.2, **Roles y responsabilidades** 5.3 |
| **6 Planificación** (planning) | **Riesgos** 6.1, **Oportunidades** 6.1, **Objetivos de calidad** 6.2, **Cambios** 6.3 |
| **7 Apoyo** (support) | **Recursos de capacitación** 7.1, **Infraestructura** 7.1.3, **Ambiente de los procesos** 7.1.4, **Equipos y calibraciones** 7.1.5, **Conocimientos y lecciones** 7.1.6, **Personas** 7.2, **Competencias requeridas** 7.2, **Matriz de competencias** 7.2, **Capacitaciones** 7.2, **Sensibilización** 7.3, **Confirmaciones de lectura** 7.3, **Plan de comunicación** 7.4, **Documentos** 7.5 |
| **8 Operación** (operation) | **Controles operacionales** 8.1, **Clientes** 8.2, **Pedidos y contratos** 8.2, **Diseño y desarrollo** 8.3, **Proveedores** 8.4, **Producción y servicio** 8.5, **Liberación** 8.6 |
| **9 Evaluación del desempeño** (performance evaluation) | **Indicadores de auditoría** 9.1, **Reclamaciones** 9.1.2, **Satisfacción** 9.1.2, **Metas de satisfacción** 9.1.2, **Análisis de satisfacción** 9.1.2, **Auditorías** 9.2, **Programas de auditoría** 9.2.2, **Revisión por la dirección** 9.3 |
| **10 Mejora** (improvement) | **Mejoras** 10.1, **No conformidades** 10.2 |
| **Administración** | **Usuarios** 5.3, **Registro de auditoría** 7.5.3, **Configuración** (administrators only) |

**Guía ISO 9001** (`/guia-iso-9001/`) explains in the application's own words
chapters 0 to 3 of the standard, which hold no requirements (introduction,
principles and the PDCA cycle; scope; normative references; a glossary of
terms), and maps chapters 4 to 10 with a link to the screen of each clause;
the ones your role cannot open appear without a link. The sidebar footer
**Cláusulas ISO 9001:2026** also leads there. It does not reproduce the text of
the standard, which is sold by UNE.

**Política de la calidad** opens the documents list filtered to the category
«Política de Calidad». The top bar names the chapter and the page you are on,
and your user name leads to **Mi perfil**.

On a narrow screen, the menu opens from the button at the left of the top bar.

### Conventions

- **Lists** have a **Filtros** (filters) panel: set the values and press
  **Buscar** (search); **Limpiar** (clear) removes them. A filter value that
  does not exist is ignored.
- **Buttons appear only when you may use them.** Your role and the record's
  state decide which buttons a page shows.
- **Confirmations.** Deleting, and most state changes, ask for confirmation
  first.
- **Messages.** After a save, a green message confirms it. When the system
  refuses an action, a red message explains why (the texts are quoted in this
  guide), and the form comes back with what you typed. Opening a page your role
  cannot use shows **No tienes permiso para acceder a esta página.** and
  returns you to the dashboard.
- **Dates** are shown as day/month/year. "Today" is the date in the
  organization's time zone, set on the server.
- **People pickers.** Many forms choose a person from **Personas** (see
  [People and competence](#people-and-competence)). Only active people are
  offered; a record keeps a person who is deactivated later.
- **Your own person.** When your user account is linked to a person, some
  forms start on that person (the author of a new document, the recorder of a
  measurement, the approver of an audit programme), and the system records it
  when you hold a management review, approve the QMS scope or withdraw a
  document. Ask an
  administrator or auditor to link your account to your person.
- **Legacy names.** Older records of training, nonconformities and audits
  hold a free-text name (**Personal**, **Responsable**, **Auditor**) next to
  the person picker. Existing texts are kept and never matched to a person. If
  you leave the text blank and pick a person, the text takes that person's
  name. The text is required only when no person is picked.
- **PDFs** open in a new browser tab.

## Roles and access

Every account has one of three roles: **Administrador** (administrator),
**Auditor** or **Operativo** (operational staff). The role decides what you
can read, create, edit, delete and approve in each module.

| Module | Administrador | Auditor | Operativo |
|---|---|---|---|
| Users | Read, create, edit, deactivate, reactivate, send reset links | Read | No access |
| Your own profile | Everything | Everything | Everything |
| People | Read, create, edit, delete | Read, create, edit | Read |
| Competence (requirements, records, matrix) | Read, create, edit, delete | Read, create, edit | Read |
| Training | Read, create, edit, delete | Read, create, edit | Read, create, edit |
| Nonconformities | Read, create, edit, delete; cancel, close, reopen | Read, create, edit; cancel, close | Read, create, edit |
| Corrective actions | Read, create, edit, delete; verify | Read, create, edit; verify | Read, create, edit |
| Documents | Read every revision, create, edit, submit, reject, publish, attach files; approve, withdraw | Read every revision, create, edit, submit, reject, publish, attach files | Read the revision in force |
| Context issues | Read, create, edit, delete | Read, create, edit | Read |
| QMS scope | Read; create, edit and delete drafts; approve | Read; create, edit and delete drafts | Read |
| Audit programmes, audits and findings | Read, create, edit, delete; approve programmes | Read, create, edit | No access |
| Risks, opportunities and their actions | Read, create, edit, delete; evaluate the actions' effectiveness | Read, create, edit; evaluate the actions' effectiveness | Read |
| Quality objectives and measurements | Read, create, edit, change state, delete | Read, create, edit, change state | Read |
| Changes to the QMS and their tasks | Read, create, edit, delete; approve, cancel, record the implementation, review the effectiveness | Read, create, edit; record the implementation, review the effectiveness | Read |
| External providers and their evaluations | Read, create, edit, delete; approve, condition, block | Read, create, edit | Read |
| Management reviews and their actions | Read, create, edit, delete; hold, close | Read, create, edit | No access |
| Improvements, customer satisfaction, interested parties | Read, create, edit, delete | Read, create, edit | Read, create, edit |
| Processes, roles, training resources, audit indicators | Read, create, edit, delete | Read, create, edit | Read |

- Nobody deletes users or documents: users are deactivated and documents are
  withdrawn, so the history stays complete.
- Other rules depend on the record's state; each module section below lists
  them.
- Every change is written to the audit log with the user who made it.

### Agents and API tokens

AI agents (for example Claude Code or Codex) work with the QMS through its MCP
server. An administrator issues each agent an API token from the server's
command line (see [API tokens](operaciones.md#tokens-de-api) in the operations
guide, in Spanish).

- A token acts as the user it was issued to, with that user's role. Its
  scopes can only reduce the role's rights: a `read` token only reads, and a
  `write` token never reaches a module the user's role cannot write.
- An agent never deletes, never writes documents and never manages tokens.
  Verifying corrective actions, closing, cancelling and reopening
  nonconformities, approving audit programmes, holding and closing management
  reviews, approving, conditioning and blocking providers, approving the QMS
  scope, approving, implementing, reviewing the effectiveness of and
  cancelling changes to the QMS, and the PDFs are done in the web interface
  only.
- What an agent saves carries its user's name in the audit log, like a change
  made on the web.
- You see and revoke your own tokens on **Mi perfil**; deactivating a user
  revokes their active tokens.

The modules, fields and client set-up are in the [MCP server guide](mcp.md)
(in Spanish).

## Dashboard

The **Panel de control** (`/dashboard/`) opens after you sign in. It shows the
state of the QMS for every role. The **Auditorías** figure and the **Auditorías
próximas** card are shown only to the roles that may read audits
(administrators and auditors); an operativo sees no audit figure, area or
date.

**Shortcut buttons** at the top create records: **+ Auditoría** (administrators
and auditors), **+ No conformidad**, **+ Capacitación** (training) and
**+ Encuesta** (customer survey).

**Figures:**

| Figure | What it counts |
|---|---|
| **Auditorías** | Every audit recorded, in any state; below, how many are still to be held in the next 7 days |
| **No conformidades abiertas** | Open nonconformities (not closed or cancelled) out of the total; below, the closed ones |
| **Satisfacción media** | The average score of every customer survey, out of 10 |
| **Capacitaciones** | Every training session recorded; below, how many are dated in the next 30 days |

**Alert cards.** The cards with something pending come first, under
**Requiere atención** (needs attention); the others gather, more compact,
under **Al día** (up to date), with the text saying nothing is pending. Inside
each block they follow the clause order of the standard. Each role only sees
the cards of what it can read.

- **Auditorías próximas** (upcoming audits), for administrators and auditors:
  audits still to be held (neither completed nor cancelled) dated today or in
  the next 7 days, soonest first, with their area and date.
- **No conformidades abiertas**: the open nonconformities, oldest detection
  first, with their responsible person or **Sin asignar** (unassigned).
- **Capacitaciones próximas**: training sessions dated in the next 30 days.
- **Revisión de documentos** (document review): documents in use whose
  periodic review is overdue or due within 30 days, with a **Vencida**
  (overdue) badge on the overdue ones. An operativo sees only documents in
  force. When some are overdue, a link opens the document list filtered on
  them.
- **Objetivos de calidad**: active quality objectives that miss their target
  (**No cumple la meta**) or have an overdue measurement (**Medición
  vencida**). When there are some, a link lists the active objectives.
- **Riesgos y oportunidades** (risks and opportunities): how many open
  records need attention, each count linking to the list filtered on them:
  **Riesgos altos o críticos sin acción abierta** (high or critical risks
  without a pending or in-progress action), **Riesgos con la revisión
  vencida**, **Oportunidades con la revisión vencida** (overdue reviews),
  **Riesgos sin valorar** and **Oportunidades sin valorar** (not assessed).
  Only non-zero counts appear; without any, the card shows **Ningún riesgo ni
  oportunidad requiere atención.**
- **Contexto** (context): how many context issues in force and how many
  interested parties are overdue for review, each count linking to the list
  filtered on them: **Cuestiones del contexto con la revisión vencida** and
  **Partes interesadas con la revisión vencida**. Only non-zero counts appear;
  without any, the card shows **Ninguna cuestión ni parte interesada tiene la
  revisión vencida.**
- **Acciones de la revisión por la dirección** (management review actions),
  for administrators and auditors: the overdue actions with their owner and
  deadline. When there are some, a link opens the action register filtered on
  them.
- **Proveedores** (providers): how many providers need attention, each count
  linking to the list filtered on them: **Proveedores con la evaluación
  vencida** (evaluation overdue), **Proveedores bloqueados con procesos**
  (blocked but still linked to a process) and **Proveedores aprobados con
  resultado «No apto»** (approved, with a not suitable latest evaluation). Only
  non-zero counts appear; without any, the card shows **Ningún proveedor
  requiere atención.**
- **Cambios en el SGC** (changes to the QMS): how many changes need
  attention, each count linking to the change list filtered on them:
  **Cambios pendientes de aprobación** (proposed, awaiting approval),
  **Cambios aprobados con la implantación vencida** (approved and late),
  **Cambios con tareas vencidas** (with overdue tasks; each change counts once,
  however many overdue tasks it has) and **Cambios implantados sin revisar su
  eficacia** (implemented, effectiveness not reviewed yet). Only non-zero
  counts appear; without any, the card shows **Ningún cambio requiere
  atención.**
- **Infraestructura** (infrastructure): how many elements in use have their
  maintenance overdue, linking to the list filtered on them (**Elementos con el
  mantenimiento vencido**); without any, the card shows **Ningún elemento tiene
  el mantenimiento vencido.**
- **Equipos de seguimiento y medición** (measuring equipment): **Equipos con la
  comprobación vencida** (overdue), **Equipos no aptos** (unfit) and **Equipos
  sin comprobar** (never checked), all in use, each count linking to the
  equipment list filtered on that state; without any, the card shows **Todos
  los equipos en uso están comprobados y aptos.**
- **Controles operacionales** (operational controls): how many controls have
  their next run overdue, linking to the list filtered on them (**Controles
  operacionales vencidos**); without any, the card shows **Ningún control
  operacional está vencido.**
- **Reclamaciones** (complaints): **Reclamaciones sin responder** (received,
  not answered) and **Reclamaciones respondidas sin cerrar** (answered, not
  closed), each count linking to the list filtered on that state; without any,
  the card shows **Ninguna reclamación está pendiente de respuesta ni de
  cierre.**
- **Mejoras** (improvements): **Mejoras propuestas pendientes de aprobación**
  (proposed, awaiting approval) and **Mejoras implantadas sin revisar su
  eficacia** (implemented, effectiveness not reviewed yet), each count linking
  to the list filtered on that state; without any, the card shows **Ninguna
  mejora está pendiente de aprobación ni de revisar su eficacia.**

**Charts**, under **Tendencias** (trends):

- **No conformidades**: open against closed nonconformities.
- **Satisfacción del cliente**: the average survey score of each month, over
  the last 12 months.

## Users

**Usuarios** (`/usuarios/`, menu **Administración**) manages the accounts
that sign in (ISO 9001:2026 clause 5.3). Administrators manage them; auditors
see the list read-only; operativo users cannot open it.

**Último acceso** (last access): the list and the edit page show each
account's last successful login, in the application time zone, or **Nunca**
(never). Failed attempts and API token use do not change it.

The list shows each account's **Usuario**, **Correo electrónico** (e-mail),
**Rol** and **Estado** (**Activo** or **Inactivo**).

**To create a user**, press **+ Nuevo usuario** and fill in:

- **Nombre de usuario**: 4 to 150 characters, unique, and it never changes
  afterwards;
- **Correo electrónico**: unique, compared without regard to case;
- **Rol**: **Administrador**, **Auditor** or **Operativo** (the default);
- **Contraseña** and **Confirmar contraseña**: at least 8 characters.

Press **Crear usuario**.

**To change an e-mail or a role**, press **Editar** on the list.

**Account actions** (on the list and on the edit page):

- **Enviar enlace de contraseña** (send password link) e-mails the user a
  one-hour reset link. It needs an active account with an e-mail address. Each
  administrator sends at most ten links an hour, from any network address.
- **Desactivar** (deactivate): the user can no longer sign in, loses any open
  session and has their active API tokens revoked. The audit trail keeps their
  name.
- **Reactivar** (reactivate) gives access back.

**Refusals:**

- **No puedes cambiar tu propio rol.** and **No puedes desactivar tu propia
  cuenta.**
- **No se puede desactivar ni retirar el rol al último administrador activo.**
  At least one active administrator always remains.
- **Ya existe un usuario con ese nombre de usuario.** and **Ya existe un
  usuario con ese correo electrónico.**

Account changes are also written to the security log.

## Audit log

**Administración › Registro de auditoría** (7.5.3) is available to the
Administrator and Auditor roles. It lists, newest first, who created, updated or
deleted each record, when, and through which channel. The screen is read-only:
nobody can change or delete an entry.

- **Filters**: **Registro** (register), **Id del registro** (record id),
  **Usuario** (user), **Acción** (action) and the dates **Desde** (from) and
  **Hasta** (to), both inclusive. A value that cannot be read is ignored.
- **Entry**: an update shows each changed field with its previous and new
  value; a create or a delete shows the whole record as it was at that moment.
- Passwords and tokens are never shown, and the entries of API tokens and of
  the [Settings](#settings) are visible to the Administrator only, on the web.
- **Reason for a delete**: permanent deletion is still for administrators
  only, but the **Eliminar** button always asks for the **Motivo del borrado**
  (required, up to 500 characters); nothing is deleted without it. The reason
  is kept in the audit log with the snapshot of the deleted record and shown
  on the entry page and in the list. Deletes recorded before this change have
  no reason. MCP cannot delete.
- **MCP agents**: the `registro_auditoria` module lets an agent with a read
  token and the Administrator or Auditor role list and filter entries (with
  the same filters as the screen, dates in UTC) but never create, change or
  delete them. API token entries are not returned over MCP, not even to the
  Administrator (see the [MCP server guide](mcp.md)).

## Settings

**Administración › Configuración** (`/configuracion/`) stores the details of the
company that runs this installation. Only the Administrador role sees the link
and opens the screen; no MCP agent can read or change it. Each installation
serves one company.

**Datos de la empresa** (company data): legal name (**Razón social**), trade
name (**Nombre comercial**), tax id (**NIF**), address (**Dirección**,
**Código postal**, **Localidad**, **Provincia**, **País**), **Teléfono**,
contact e-mail (**Correo electrónico de contacto**) and **Web**. Every field is
optional; saving a field blank clears the stored value.

- The **NIF** is stored in upper case without spaces, dots or hyphens
  ("b-1234 5678" becomes "B12345678"); only letters and digits are accepted.
- The **Teléfono** accepts digits, spaces and the signs + - ( ) .
- The **Web** must be an `http` or `https` address; `https://` is added when it
  is typed without it. Domains with ñ or accented letters are accepted.
- Every change is written to the **Audit log** with its old and new value;
  only administrators see those entries, neither auditors nor MCP agents.
  Saving without changes writes nothing.

**Logotipo** (logo): a PNG or JPEG of up to 2 MB, uploaded with the other
details and saved with **Guardar datos de la empresa**. The screen shows the
current one; uploading another replaces it and **Quitar el logotipo** removes
it.

**Where they show**: the trade name (or, when missing, the legal name) and the
logo show at the foot of the sidebar, the logo in a circle (without a logo,
the circle shows the initials of the name); the top of the sidebar keeps
"ISO 9001" and the "Q" mark. On the sign-in page and in the header of the PDF
reports, the name and logo replace "ISO 9001" and the "Q" mark; the footer of
every PDF page shows the legal name (or, when missing, the trade name). With
nothing saved, everything looks as before. The logo is public, because the
sign-in page shows it before anyone signs in.

**Servidor de correo** (mail server): the server that sends the notifications,
the reports and the password reset links. It is saved with **Guardar servidor
de correo**.

- **Servidor de correo (SMTP)**: a name such as `smtp.example.com` or an IP
  address. Saving it blank clears every server detail (the password too) and
  mail goes back to the application server's settings; the screen says so.
- **Puerto** (port), **Seguridad** (security) and **Correo del remitente**
  (sender address) are required when there is a server. Security is
  **STARTTLS** (usually port 587), **SSL/TLS** (usually 465) or **Sin cifrado**
  (no encryption), only for a server on the internal network. The application
  checks the server's certificate.
- **Usuario** and **Contraseña** are the mail account's user and password. The
  password is never shown again: leave it blank to keep the saved one, or tick
  **Borrar la contraseña guardada** to remove it. It is stored encrypted and
  never appears in the audit log, which only records when it changed. A new
  server, or a switch to **Sin cifrado**, needs the password typed again: the
  saved password is never sent to any server but its own.
- **Nombre del remitente** (sender name): left blank, mail goes out under the
  company name (trade name or legal name).
- If the screen warns that the saved password cannot be read, the installation
  key (`SECRET_KEY`) has changed: type the password again and save. Until then
  no mail goes out through that server.

**Enviar correo de prueba** sends a message to your own address (the one in
**Mi perfil**) with the saved settings and says whether it went out. When it
fails, it says whether the server refused the user or password or could not be
reached (it waits about 10 seconds at most for each step of the connection); the details go to the application
log. Each administrator can send up to 10 tests per hour.

## People and competence

These modules record who works under the QMS, which roles they hold, the
competence each role requires and the competence each person has demonstrated
(ISO 9001:2026 clauses 5.3 and 7.2). **Roles y responsabilidades** is in the
menu chapter **5 Liderazgo**; **Personas**, **Competencias requeridas** and
**Matriz de competencias** are in **7 Apoyo**. Every role reads people and
competence; administrators and auditors create and edit; only administrators
delete. **Capacitaciones** (training) and **Recursos de capacitación**
(training resources), also in **7 Apoyo**, are described under
[Other registers](#other-registers).

### Roles and responsibilities

**Roles y responsabilidades** (`/roles/`) are the QMS roles, with their
responsibilities and authorities (clause 5.3). People pick their roles in
**Personas**, and every requirement in **Competencias requeridas** cites a
role. To add a role, click **+ Nuevo rol** and fill in:

- **Nombre** (name; required and unique: **Ya existe un rol con ese
  nombre.**);
- **Reporta a** (reports to): the role it reports to, or **— No reporta a
  ningún rol —** (reports to no role);
- **Responsabilidades** and **Autoridades** (responsibilities and
  authorities), as items, one per line (up to 500 characters each);
- **Procesos** (processes): the processes the role is responsible for;
- **Compromiso con la calidad** (commitment to quality) and **Política de
  calidad** (quality policy).

Each role cites the processes it is responsible for (the process page lists
its responsible roles; a process cited by a role, or a role with processes, is
not deleted). Responsibilities and authorities are written as items, one per
line (up to 500 characters each). Free text written earlier is shown as
**Texto anterior** (previous text) and is no longer edited.

**Rules:**

- A role cannot report to itself, and the picker does not offer it. Nor can
  it report to a role that already reports to it, directly or not: **La línea
  de reporte no puede formar un ciclo: ese rol ya reporta, directa o
  indirectamente, a este.**
- A role cited by competence requirements cannot be deleted: **No se puede
  eliminar un rol que citan requisitos de competencia; elimínalos o asígnalos
  a otro rol antes.**
- A role cited by awareness sessions or QMS changes cannot be deleted: **No se
  puede eliminar un rol que citan sesiones de sensibilización o cambios del
  SGC: quita la cita de las sesiones en borrador y de los cambios que aún se
  pueden editar; las sesiones cerradas y los demás cambios la conservan como
  evidencia.** The citations of a closed session, or of an implemented,
  effectiveness-reviewed or cancelled change, can no longer be removed: that
  role is kept.
- A role that other roles report to cannot be deleted: **No se puede eliminar
  un rol al que reportan otros roles; cambia antes a quién reportan.** The
  people holding a deleted role simply lose it.

**Screens:**

- **The list**, by name, shows whom each role reports to, how many people
  hold it (inactive ones included) and its commitment to quality.
- **A role's page** shows its texts; its **Línea de reporte** (reporting
  line), from the role it reports to directly up to the top; the **Roles que
  le reportan** (roles reporting to it) directly; the **Personas que lo
  desempeñan** (people holding it); and its **Competencia requerida**
  (required competence), with the **Ver en competencias** link.
- Next to each person holding the role, whoever may read awareness sessions
  sees their **latest closed session** that cites the role and that they
  attended (date with a link, and the result: **Comprende** or **Requiere
  refuerzo**), or **Pendiente** (pending) when there is none. The latest is
  the one with the most recent date; on a tie, the highest identifier. Drafts,
  sessions citing other roles and sessions given without attending do not
  count. Each attendee's result is what shows that they understood the
  responsibilities and authorities that were communicated.
- Whoever may read QMS changes also sees the card **Cambios del SGC que lo
  citan** (QMS changes citing it), with the state of each change that lists
  the role among its **Roles afectados**; with none, **Ningún cambio del SGC
  cita este rol.**
- When competence requirements, roles reporting to it, awareness sessions or
  QMS changes cite a role, its page shows no **Eliminar** button.

### People

**Personas** (`/personas/`) are the people who do work under the QMS. They
are separate from user accounts: a person may have no account.

- **Fields**: **Nombre completo** (full name), **Correo electrónico**
  (optional, unique among people), **Roles** (any number of QMS roles),
  **Usuario vinculado** (linked user account, at most one person per user),
  **Activa** (active) and **Notas**.
- **List filters**: **Nombre**, **Estado** (**Todas**, **Activas**,
  **Inactivas**) and **Rol**.
- **A person's page** shows the data, the roles and the **Competencias
  acreditadas** (demonstrated competence).
- **Deleting**: a person that other records cite (a nonconformity, an action,
  an audit, a document, a review, a process they own and so on) cannot be
  deleted: **No se puede eliminar una persona citada en otros registros;
  desactívala en su lugar.** Untick **Activa** instead.

### Required competence

**Competencias requeridas** (`/competencias/requisitos/`) lists what each role
requires. To add one, press **+ Nuevo requisito** and fill in:

- **Rol**;
- **Tipo**: **Educación** (education), **Formación** (training),
  **Habilidad** (skill) or **Experiencia** (experience);
- **Descripción**;
- **Criterio para evidenciarla** (how it is evidenced).

The list filters by role. A requirement cited by demonstrated competence
cannot be deleted.

### Demonstrated competence

On a person's page, **+ Añadir competencia** records evidence:

- **Requisito de competencia** (optional; only records tied to a requirement
  count in the matrix);
- **Evidencia** (text or a reference);
- **Capacitación** (optional training session as evidence);
- **Fecha de obtención** (date obtained) and **Fecha de caducidad** (expiry,
  optional);
- **Evaluación de la eficacia** (effectiveness evaluation): **Pendiente**,
  **Eficaz** or **No eficaz**;
- **Fecha de evaluación** and **Evaluador** (evaluating person).

**Rules:**

- The expiry date cannot be before the date obtained.
- An evaluation other than pending needs the evaluation date and the
  evaluator: **Una evaluación de eficacia distinta de «pendiente» necesita la
  fecha de evaluación y el evaluador.**
- The evaluation date cannot be before the date obtained.

On a demonstrated competence's page (**Editar**) you can **attach
certificates** (PDF, PNG or JPEG, up to 10 MB). Administrators and auditors
upload them; every role downloads them from the record or from the person's
page; only administrators delete them, giving the reason. A competence with
certificates cannot be deleted until they are removed. Through MCP they are
read only (name, size, type and SHA-256).

### Competence matrix

**Matriz de competencias** (`/competencias/matriz`) shows, for every role with
requirements, its active people (rows) against each requirement (columns),
judged on today's date. You can filter by **Rol**. A record without an expiry
date never expires, and one expiring today is still valid. Each cell links to
the person's page and shows one status:

| Status | Meaning |
|---|---|
| **Cumplida** (met) | An unexpired record evaluated effective, even if a newer attempt was not |
| **Pendiente de evaluación** | Otherwise, the newest unexpired record is still pending |
| **No eficaz** | Otherwise, the newest unexpired record was not effective |
| **Caducada** (expired) | Every record has expired |
| **Falta** (missing) | There is no record |

## Nonconformities and corrective actions

**No conformidades** (`/no_conformidades/`, ISO 9001:2026 clause 10.2) records
what went wrong, how it was contained, its root cause, the corrective actions
taken and whether they worked. Every role records nonconformities and
corrective actions.

### Screens

- **The list** filters by **Descripción**, **Estado**, **Origen**, **Gravedad**,
  **Detectada el** (detection date) and **Producto o lote** (product or lot),
  which matches the text in the product or service or the lot, ignoring case.
  Each row has **Ver** (view),
  **Editar** (while open), **PDF** and, for administrators, **Eliminar**.
- **+ Nueva no conformidad** opens the form; **Registrar no conformidad**
  saves it.
- **A nonconformity's page** (**No conformidad n.º** *N*) shows its
  **Estado** (state) with the closing button, its **Datos** (data), the
  **Acciones correctivas** table and, at the bottom, the cancellation form.

### Fields

- **Descripción** and **Fecha Detectada** (detection date), both required;
- **Origen** (origin): **Auditoría**, **Cliente**, **Proceso**, **Proveedor**
  (supplier) or **Otro**;
- **Proveedor (solo con el origen «Proveedor»)**: the external provider that
  caused it, only with the **Proveedor** origin (see
  [External providers](#external-providers));
- **Gravedad** (severity): **Mayor** (major), **Menor** (minor) or
  **Observación**;
- **Responsable** (legacy free text) and **Responsable (persona)**;
- **Contención** (containment) and **Causa raíz** (root cause);
- **Producto o servicio afectado** (product or service affected, up to 200
  characters) and **Lote o partida** (lot or batch, up to 100): optional;
- **Cantidad afectada** (quantity affected): optional; a number greater than
  zero with up to three decimals (comma or point).

The old free-text **Acción Correctiva** field can no longer be written or
edited: corrective actions are recorded as actions, below. When a
nonconformity keeps text from earlier versions, its page and PDF show it
read-only as **Acción correctiva (texto heredado)**. The page and PDF also
show the product or service, the lot and the quantity affected.

### Nonconformity links (10.2)

While the nonconformity is open, the form can cite:

- the risks and opportunities that were updated because of it (see
  [Risks and opportunities](#risks-and-opportunities));
- other similar nonconformities. A nonconformity cannot cite itself.

Its page and PDF show these links, the nonconformities that cite it
(**Citada como similar por**, cited as similar by) and the QMS changes that
originate from it. Each risk or opportunity page shows **No conformidades que lo
citan** (the nonconformities citing it).

- A cited risk, opportunity or nonconformity cannot be deleted until the
  citation is removed; deleting a nonconformity removes its own citations.
- A closed or cancelled nonconformity takes no link changes.

### States

A nonconformity moves through **Abierta** (open) → **Acción planificada**
(action planned) → **En verificación** (under verification) → **Cerrada**
(closed), or ends **Cancelada** (cancelled). Nobody chooses the state in the
form:

- while open, it follows its corrective actions:
  - without actions it is **Abierta**;
  - the first action moves it to **Acción planificada**, where it stays while
    an action is not done;
  - once every action is done, it moves to **En verificación**;
  - when the latest action is verified not effective, it returns to **Acción
    planificada**: register a new action;
- closing, cancelling and reopening are buttons, described below.

### Corrective actions

On the nonconformity's page, **+ Añadir acción** registers an action:

- **Descripción**;
- **Responsable** (owner, a person);
- **Fecha prevista** (planned date);
- **Fecha de realización** (done date), once it is done.

The action's status is derived: **Planificada** (planned), **Realizada**
(done), **Verificada eficaz** (verified effective) or **Verificada no eficaz**
(verified not effective).

- The done date cannot be before the detection date, and the detection date
  cannot be moved after the done date of an action.
- A verified action can no longer be edited: **Una acción correctiva
  verificada no se puede modificar.** An administrator can still delete it
  while the nonconformity is open.

### Verifying effectiveness

Administrators and auditors press **Verificar** (verify) on a done action and
record:

- **Resultado**: **Eficaz** or **No eficaz**;
- **Fecha de verificación**: not before the done date;
- **Verificada por** (verifier): never the action's owner, who is left out of
  the picker;
- **Evidencia**.

Press **Registrar verificación**. Only a done action can be verified: **Solo se
puede verificar una acción correctiva realizada; indica antes su fecha de
realización.**

### Closing, cancelling and reopening

Closing a nonconformity records who closed it and when (**Cierre registrado por**
and the moment on the page and the PDF); reopening clears both. Closings made
before this version, and cancelled records, have no closer.

- **To close**, an administrator or auditor presses **Cerrar no conformidad**.
  It needs at least one action, every action done and verified, and the latest
  action verified effective. An earlier ineffective action stays as evidence
  and does not block closing once a later action proved effective. While
  something is missing, the page lists it under **No se puede cerrar
  todavía:** (for example *1 acción pendiente de verificar*, or *la última
  acción correctiva no fue eficaz; registra una nueva acción correctiva*).
- **To cancel**, an administrator or auditor types the **Motivo de la
  cancelación** (reason) at the bottom of the page and presses **Cancelar no
  conformidad**. The reason is required.
- A closed or cancelled nonconformity, and its actions, are read-only: **Esta
  no conformidad está cerrada o cancelada y no se puede modificar; un
  administrador puede reabrirla.**
- **To reopen**, an administrator presses **Reabrir**. The nonconformity
  returns to the state its actions call for, and loses the closing date and
  the cancellation reason.
- **Deleting** a nonconformity (administrators) also deletes its corrective
  actions. An audit finding that opened it keeps existing, without the link.

### PDF

**PDF** produces the **Informe de no conformidad**: its fields, its state and
the closing or cancellation date (with the reason), and a table of its
corrective actions with their dates, status and verification (result, date,
verifier and evidence).

## Document control

**Documentos** (`/documents/`, ISO 9001:2026 clause 7.5) controls the
documented information of the QMS. A document keeps its identity and owner;
its text lives in numbered revisions (1, 2, 3…) that are reviewed and approved
before they come into force.

### Who sees what

- Every role reads the revision in force (**Vigente**) of each document.
- Drafts, revisions in review and approved revisions not yet published are
  visible only to administrators and auditors. An operativo does not see
  documents that have no revision in force.
- Administrators and auditors create documents, write drafts, submit, reject,
  publish and attach files. Only administrators approve and withdraw.

### Screens

- **The list** filters by **Categoría**, **Propietario** (owner), **Estado**
  (**Vigente** in force, **Sin publicar** never published, **De baja**
  withdrawn) and **Solo con la revisión periódica vencida** (overdue review
  only). It shows the **Código**, **Título**, **Categoría**, **Propietario**,
  **Revisión vigente**, **Próxima revisión** with a **Vencida** badge, and
  **Estado**.
- **A document's page** shows its **Datos**, the revision in force with its
  text and file, the revision in preparation (for administrators and
  auditors) and the **Historial de revisiones** (revision history): number,
  state, author, approver, approval date, in force from, obsolete from, change
  summary, last rejection and file.

### Creating a document

Press **+ Nuevo documento** and fill in:

- **Título** and **Código de Identificación** (code, unique);
- **Categoría**: **Manual de Calidad**, **Procedimiento Operativo**,
  **Instrucción de Trabajo**, **Plan de Acción Correctiva**, **Plan de Acción
  Preventiva**, **Registro de Calidad**, **Informe de Revisión por la
  Dirección**, **Política de Seguridad y Salud Ocupacional**, **Indicador de
  Desempeño**, **Plan de Capacitación** or **Otro**;
- **Propietario** (owner, a person, required);
- **Próxima revisión** (next periodic review date, optional);
- **Autor de la revisión 1** and **Contenido** (the text of revision 1).

The document starts with revision 1 in **Borrador** (draft).

**Editar datos** changes the document's own fields later. The code can change
only until a revision has been published; after that it is shown read-only
and a change is refused.

### Revision workflow

| State | Meaning | Next step |
|---|---|---|
| **Borrador** | Draft being written | **Enviar a revisión** (submit for review) |
| **En revisión** | Waiting for approval | **Aprobar** (approve) or **Rechazar** (reject, back to draft) |
| **Aprobado** | Approved, not yet in force | **Publicar** (publish) |
| **Vigente** | In force | Replaced by the next published revision |
| **Obsoleto** | Replaced or withdrawn; kept as evidence | None |

1. **Write.** **Editar borrador** (edit draft) changes the **Contenido**, the
   **Resumen de cambios** (change summary) and the **Autor de la revisión**.
2. **Submit.** **Enviar a revisión** needs the change summary: **El resumen de
   cambios es obligatorio para enviar la revisión a revisión.**
3. **Approve or reject.**
   - An administrator presses **Aprobar** and picks the person who approves in
     **Aprobada por**. The approver can never be the revision's author: the
     author may be neither the person named nor the person linked to the
     approving user (**El autor de una revisión no puede aprobarla.**).
   - **Rechazar** returns the revision to draft with a **Motivo del rechazo**
     (reason), shown as **Último rechazo** in the history.
4. **Publish.** **Publicar** puts an approved revision in force from today;
   the revision it replaces becomes **Obsoleto** the same day. Revisions in
   force or obsolete never change again.
5. **Next revision.** On a document in force with nothing in preparation,
   **+ Nueva revisión** starts a draft from the text in force; give its
   **Autor de la revisión** and, optionally, a change summary. A document has
   at most one revision in preparation (**El documento ya tiene una revisión
   en preparación.**) and at most one in force.
6. **Discard.** **Descartar borrador** deletes a later draft and its file.
   Revision 1 of a document that has never been in force cannot be discarded:
   withdraw the document instead.

### Attachments

Each revision may carry one file: PDF, DOCX, XLSX or ODT.

- **To attach** while the revision is a draft, choose the file under the
  revision in preparation and press **Adjuntar** (attach). A new file replaces
  the previous one; **Quitar fichero** (remove file) removes it.
- The page shows the size limit (20 MB unless the server sets another).
- The file type is checked by its content as well as its extension:
  - **Solo se admiten ficheros PDF, DOCX, XLSX u ODT.**;
  - **La extensión del fichero no corresponde a su contenido.**;
  - **El fichero está vacío.**
- Once a revision is in force, it and its file never change.
- **Downloading:** every role downloads the file of the revision in force;
  only administrators and auditors download the files of other revisions. The
  file always downloads; the browser does not open it.

How the server stores and backs up the files is in the
[operations guide](operaciones.md#ficheros-adjuntos-de-los-documentos) (in Spanish).

### Origin, retention and disposition (7.5.3)

- **Origen externo** (external origin): a document can be marked as such, with
  its **Emisor** (issuer), required for external origin and empty otherwise.
  The list filters by **Origen** (internal or external).
- **Conservación (meses)** (retention in months): how long obsolete revisions
  are kept after they stop being in force; empty means for ever.
- When retention ends, the revision is listed under **Revisiones con la
  conservación cumplida**, seen by administrators and auditors.
- An administrator records its **disposition**: **Destruida** (destroyed) or
  **Archivada fuera del sistema** (archived outside the system), with a date
  (not in the future nor before retention ends), a person and a note. A
  disposition can never be changed or deleted. The file of a destroyed
  revision can no longer be downloaded, but its name and SHA-256 stay as
  evidence.

### Withdrawal

Documents are never deleted. An administrator presses **Dar de baja**
(withdraw) and types the **Motivo de la baja** (reason):

- the revision in force becomes obsolete;
- the date, the reason and the administrator's person are recorded;
- the document becomes read-only (**El documento está dado de baja y no se
  puede modificar.**) and shows **De baja**.

### Periodic review

A document in use whose **Próxima revisión** date has passed is flagged
**Vencida** on the list and on its page. The dashboard card **Revisión de
documentos** lists the reviews overdue or due within 30 days, and a weekly
e-mail reminds owners and administrators (see
[E-mail notifications](#e-mail-notifications)). Updating the next review date
with **Editar datos** clears the flag.

## Audit programme, audits and findings

Internal audits (ISO 9001:2026 clause 9.2) are planned in a yearly programme,
carried out by an independent team and documented with classified findings.
Nonconformity findings feed the corrective-action loop. Administrators and
auditors use these screens; operativo users have no access.

### Audit programme

**Programas de auditoría** (`/programas-auditoria/`, clause 9.2.2) holds one
programme per year.

- **To create one**, press **+ Nuevo programa** and fill in **Año** (year,
  2000 to 2100, one programme per year), **Objetivos** and **Alcance**
  (scope). It starts as **Borrador**.
- **To approve it**, an administrator presses **Aprobar** on its page and
  picks **Aprobado por** (approver). The picker starts on the administrator's
  own person, and the approval date is today. The programme becomes
  **Aprobado**.
- The year of an approved programme never changes, nor does a draft's once it
  has audits.
- **The programme's page** shows its state and approval, its objectives and
  scope, and **Auditorías del programa**: each audit with its date, area, lead
  auditor, state and its findings counted by type (up to the first 100 audits).
  **+ Nueva auditoría** there creates an audit already in the programme.
- **Planned processes** (clause 9.2.2 a): on the programme page,
  **+ Añadir proceso** asks for the process, the **Frecuencia de auditoría**
  (audit frequency: monthly, quarterly, half-yearly, yearly or every two
  years), the **Método de auditoría** (audit method: on site, remote, document
  review or mixed) and the **Importancia del proceso** (why it matters:
  results of earlier audits or risks; up to 1000 characters). Each process
  appears once and can be edited or removed even in an approved programme.
  Next to each process the page lists the programme's audits that cite it,
  cancelled ones excluded, and **Sin auditar** (not audited) when there is
  none. The programme PDF repeats that table.
- A programme with audits cannot be deleted: **No se puede eliminar un
  programa que tiene auditorías; quítalas antes.** Deleting a programme
  without audits also deletes its planned processes.
- **PDF** produces the programme: year, state, approver and approval date,
  objectives and scope, and every audit by date with its area, lead auditor,
  state and findings by type.

### Audits

**Auditorías** (`/auditorias/`) lists the audits ten per page and filters by
**Área auditada**, **Auditor**, **Estado**, **Desde** and **Hasta** (date
range). Click an audit's area to open its page.

**To plan an audit**, press **+ Nueva auditoría** and fill in:

- **Área Auditada** and **Fecha**;
- **Programa de auditoría** (optional): the audit's date must fall in the
  programme's year;
- **Auditor** (legacy text) and **Auditor (persona)**: the lead auditor;
- **Equipo auditor** (audit team, several people);
- **Responsable del área auditada** (audited-area owner, a person);
- **Objetivos de la auditoría** (audit objectives, optional; clause 9.2.2),
  **Alcance** and **Criterios de auditoría** (for example *ISO 9001:2026,
  procedimientos internos*). Earlier audits have no objectives and show **—**
  until they are filled in;
- **Resultado** (required): the report summary;
- **Conclusión del informe** (report conclusion: **Conforme**, **Conforme con
  observaciones** or **No conforme**), **Fecha del informe** (report date) and
  **Informado a** (the person the results were reported to; clause 9.2.2 e).
  All three are required to complete an audit; otherwise the form comes back
  with **Para completar la auditoría indica la conclusión, la fecha del
  informe y la persona a quien se informó.** The report date cannot be after
  today or before the audit date. Audits completed before this change keep
  saving without a report;
- **Procesos auditados** (audited processes, several): a cited process cannot
  be deleted;
- **Estado**: **Pendiente**, **En Proceso**, **Completada** or **Cancelada**.

The audit page and PDF show the **Informe · 9.2.2 e** and the **Procesos
auditados**.

The audit's old **Acción Correctiva** text can no longer be edited: actions
come from the findings. Text from earlier versions shows on the page and PDF
as **Acción correctiva (texto heredado)**.

**Independence.** Neither the lead auditor nor any team member may own the
audited area. The form comes back with the reason: **El auditor jefe no puede
ser el responsable del área auditada.** or **Ningún miembro del equipo auditor
puede ser el responsable del área auditada.**

**The audit's page** (**Auditoría n.º** *N*) shows the planning, objectives,
scope and criteria, the result and the **Hallazgos** (findings).

**Deleting** an audit (administrators) is refused while it has findings:
**No se puede eliminar una auditoría que tiene hallazgos; elimina antes sus
hallazgos.**

**PDF** produces the **Informe de auditoría**: programme, area, area owner,
lead auditor, team, date, state, objectives, scope, criteria, result and
corrective action, and a table of findings (type, clause, description, evidence and
nonconformity number).

### Findings

On the audit's page, **+ Añadir hallazgo** records a finding:

- **Tipo**: **No conformidad mayor**, **No conformidad menor**,
  **Observación** or **Oportunidad de mejora**;
- **Cláusula de la norma** (optional): dotted numbers from 4 to 10, such as
  `8.5.1`;
- **Descripción** (required) and **Evidencia**.

**Rules:**

- A finding never moves to another audit.
- A completed audit still takes findings. A cancelled audit's findings are
  read-only: **No se pueden añadir ni modificar hallazgos de una auditoría
  cancelada.**

### Nonconformities opened by findings

A **No conformidad mayor** or **No conformidad menor** finding opens its
nonconformity in the same save, and the confirmation names it (**Se ha abierto
la no conformidad n.º** *N*). The nonconformity takes:

- origin **Auditoría** and severity **Mayor** or **Menor**;
- the audit's date as its detection date;
- the description *Hallazgo de auditoría (area, date): finding description*;
- the audited-area owner as responsible, when that person is active.

The finding links to the nonconformity, which then follows the
[corrective-action loop](#nonconformities-and-corrective-actions).
Afterwards:

- changing the finding between *mayor* and *menor* changes the
  nonconformity's severity only while it is **Abierta**; otherwise the change
  is refused;
- changing the finding to another type keeps the nonconformity and the link;
  changing it back reuses that link, or opens a new nonconformity if the
  earlier one was deleted;
- other edits never touch the nonconformity, which is a record of its own;
- deleting a finding (administrators) never deletes its nonconformity, and
  deleting the nonconformity clears the finding's link.

## Organization context

**Contexto** (context, `/contexto/`), in the **Contexto** menu, is the register
of external and internal issues of ISO 9001:2026 clause 4.1: the factors that
can affect the organization's ability to achieve the intended results of its
QMS. It also records what the standard asks to decide about climate change:
whether it is a relevant issue. Every role reads the register; administrators
and auditors create and edit issues; only administrators delete them.

### The issue

Press **+ Nueva cuestión** (new issue) and fill in:

- **Tipo**: **Externa** (external) or **Interna** (internal);
- **Categoría (según el tipo)** (category, by type): for an external issue,
  **Política**, **Económica**, **Social**, **Tecnológica**, **Legal** or
  **Ambiental** (political, economic, social, technological, legal,
  environmental); for an internal one, **Cultura**, **Recursos**,
  **Conocimiento**, **Desempeño** or **Estructura** (culture, resources,
  knowledge, performance, structure). The picker offers both groups, but the
  system refuses a category of the other type: **La categoría no corresponde
  al tipo: una cuestión externa es política, económica, social, tecnológica,
  legal o ambiental, y una interna, de cultura, recursos, conocimiento,
  desempeño o estructura.**;
- **Título** and **Descripción**;
- **Efecto** (effect on the QMS results): **Positivo**, **Negativo** or
  **Neutro**;
- **Pertinente para el SGC** (relevant to the QMS: **Sí** or **No**) and
  **Justificación de la pertinencia (obligatoria si no es pertinente)** (the
  justification, required when not relevant);
- **Relacionada con el cambio climático** (related to climate change);
- **Responsable** (owner, a person, optional);
- **Fecha de identificación** (identification date): never in the future
  (**La fecha de identificación no puede ser futura.**);
- **Próxima revisión** (next review, optional): never before the
  identification date;
- **Estado**: **Vigente** (in force) or **Superada** (superseded);
- **Notas**.

An issue's page also shows **Superada el** (superseded on), the date it became
**Superada**. The system sets it, it is not typed: it is filled in when the
issue is marked **Superada** and cleared when it is in force again.

### Relevance and climate change

- An issue that is not relevant says why: **Indica por qué la cuestión no es
  pertinente («justificacion_pertinencia»).**
- Tick **Relacionada con el cambio climático** on the issues that concern it,
  relevant or not. The register then shows that the organization has
  determined whether climate change is a relevant issue: a ticked relevant
  issue says it is; a ticked issue that is not relevant rules it out, with its
  justification.
- An issue that no longer applies becomes **Superada**: it is not deleted and
  stays as evidence.
- **Historial de la pertinencia** (relevance history). Each time **Pertinente
  para el SGC** or its justification changes, the system records in the
  history the date, who did it and the previous and new values
  (**Pertinente**, **Justificación anterior** and **Justificación nueva**).
  The entries cannot be edited or deleted.
- **Overdue rule.** An issue in force whose **Próxima revisión** is before
  today shows **Revisión vencida**, and the dashboard flags it.

### Screens

- **The list**, by type, category and title, filters by **Tipo**,
  **Categoría**, **Pertinente**, **Cambio climático**, **Estado**,
  **Responsable** and **Revisión vencida**. It shows each issue's effect,
  relevance, whether it concerns climate change (**Clima**), owner, next
  review (with an overdue badge), state, and how many risks and opportunities
  arise from it.
- **An issue's page** shows every field, the **Historial de la pertinencia**,
  links its risks and opportunities,
  and opens the risk and opportunity lists filtered by it.
- **Deleting**: only an issue that no risk or opportunity cites can be
  deleted. Otherwise its page shows no **Eliminar** and the system refuses it:
  **No se puede eliminar una cuestión del contexto a la que se refieren
  riesgos u oportunidades; quítala antes de esos registros.**

### Risks and opportunities of an issue

A risk or an opportunity can name the **Cuestión del contexto** (context
issue) it arises from (see [Risks and opportunities](#risks-and-opportunities)).
The picker offers the issues in force only, and the system refuses a
superseded one: **La cuestión del contexto está superada; elige una
vigente.** A record that already cited an issue superseded later keeps it when
edited: the picker shows it with **(superada)**.

## Interested parties

**Partes interesadas** (interested parties, `/partes_interesadas/`), in the
**Contexto** menu, is the register of clause 4.2: the interested parties
relevant to the QMS and their needs and expectations. Every role reads,
creates and edits interested parties; only administrators delete them.

Press **+ Nueva parte interesada** and fill in:

- **Nombre** (name, required and unique: **Ya existe una parte interesada con
  ese nombre.**);
- **Tipo**: **Externa** or **Interna**, or **— Sin indicar —** (not given);
- **Pertinente para el SGC**: **Sí**, **No** or **Sin evaluar** (not
  evaluated);
- **Responsable** (owner, a person, optional);
- **Próxima revisión** (next review, optional): when set or changed, never
  before today (**La fecha de la próxima revisión («fecha_revision») no puede
  ser anterior a hoy.**);
- **Tiene requisitos relacionados con el cambio climático** (has
  climate-related requirements);
- **Necesidades y Expectativas**, **Requisitos Identificados** and **Objetivo
  Estratégico** (needs and expectations, identified requirements, strategic
  objective).

Parties recorded before these fields show **Sin evaluar** and no type until
they are edited.

- **The list**, by name, shows the type, relevance, climate-related
  requirements (**Clima**), owner, next review (with **Revisión vencida** once
  it has passed, whether the party is relevant or not) and the needs and
  expectations. The dashboard links the list filtered to the parties overdue
  for review.
- **A party's page** shows its identification and its texts. Users who may
  read design and development also see the section **Proyectos de diseño que
  la citan** (design projects citing it, 8.3.2), with a link and the state of
  each project, or **Ningún proyecto de diseño cita esta parte.**; other users
  do not see it.
- A risk or an opportunity can cite its **Parte interesada**, and so can a
  design project (see [Design and development](#design-and-development)). A
  party that a design project cites cannot be deleted: **No se puede eliminar
  una parte interesada que citan proyectos de diseño: quita la cita de los
  proyectos que aún se pueden editar; los proyectos completados o cancelados la
  conservan como evidencia.**

### Requirements of the interested party (4.2 c)

Each party's page has the section **Requisitos de la parte interesada**
(requirements of the interested party): what that party requires and whether
the QMS addresses it. The free text **Requisitos Identificados** above is kept
as it is; the requirements in this section are a separate register, one row
per requirement.

Press **+ Nuevo requisito** (new requirement) and fill in:

- **Requisito** (required): what the interested party requires;
- **¿Lo aborda el SGC?** (does the QMS address it?, required): **Sí** or
  **No**; there is no "undecided" value (**Indica si el SGC aborda el
  requisito.**);
- **Cómo lo aborda el SGC o por qué no** (how the QMS addresses it, or why it
  does not; required): the process or objective that addresses it or, when the
  answer is **No**, the reason.

The list shows each requirement's text, **Sí** or **No**, and the
explanation. **Editar** (edit) changes any of the three fields and
**Eliminar** (delete, administrators only) removes the requirement. Whoever
may edit interested parties may add and edit their requirements. An incomplete
form stores nothing and is shown again with what was typed and the reason.

- A party that has requirements cannot be deleted: **No se puede eliminar una
  parte interesada que tiene requisitos; elimina antes sus requisitos.**
- MCP agents can read, create and update requirements with the
  `stakeholder_requirements` module, and list them by interested party and by
  whether the QMS addresses them (see [`mcp.md`](mcp.md)); MCP does not delete
  them.
- The application records the organization's decision; it does not determine
  which requirements are relevant nor check that the QMS meets them.

## QMS scope

**Alcance del SGC** (QMS scope, `/alcance/`), in the **Contexto** menu, holds
the scope of clause 4.3: the scope statement, the products and services, the
sites and, for each requirement of clauses 4 to 10, whether it applies and,
when it does not, why. The scope is kept as numbered versions. Every role
reads every version and its PDF; administrators and auditors prepare drafts;
only administrators approve them.

### Versions and approval

| State | Meaning |
|---|---|
| **Borrador** (draft) | The version being prepared, the only one that changes; there is one draft at most |
| **Vigente** (in force) | The approved version in force; there is only one |
| **Obsoleto** (obsolete) | A version replaced by another; kept as evidence |

- **+ Nuevo borrador** (new draft) starts the next version with the texts and
  applicability of the version in force, to be changed afterwards. In the
  first draft every requirement applies and the statement is required: **La
  primera versión del alcance necesita su declaración («declaracion»).**
- While there is a draft, the scope page links it and offers no other: **Ya
  hay un borrador del alcance; modifícalo o elimínalo antes de empezar
  otro.**
- **Editar** changes the draft's texts (**Declaración del alcance**,
  **Productos y servicios**, **Centros** and **Notas**), the processes and
  documents it cites and its applicability. **Eliminar** deletes the draft, and its version number is
  free again.
- **Aprobar** (approve), for administrators only, puts the draft in force
  today and makes the version in force obsolete from today. The approver
  recorded is the person linked to your user account (**Tu usuario no está
  vinculado a ninguna persona; vincúlalo para aprobar el alcance.**); you may
  approve a draft you prepared.
- Versions in force and obsolete versions never change: **Una versión vigente
  u obsoleta del alcance no se puede modificar.**

### Processes, documents and lines

A draft cites the processes it covers and the documents it cites:

- **Procesos que cubre** (processes covered) and **Documentos que cita**
  (documents cited); to pick several, hold down Ctrl, or ⌘ on a Mac. Only the
  documents you may read are offered.
- **Productos y servicios (uno por línea: nombre | descripción)** and
  **Centros (uno por línea: nombre | descripción)**: each line is one product,
  service or site, with its description after the vertical bar, which is
  optional. The earlier free texts (**Productos y servicios** and **Centros**)
  are kept as they were.
- A new draft copies the processes, documents and lines of the version in
  force, to be changed afterwards. Versions in force and obsolete ones never
  change, nor do their citations and lines.
- A process cited by a scope version cannot be deleted.

### Applicability

The draft form has one row for each of the 39 requirements of the catalogue,
4.1 to 10.2, with the **Aplica** (applies) box and a justification. The
catalogue follows the ISO 9001:2026 numbering: 6.1 is split into 6.1.1
**Determinación de riesgos y oportunidades**, 6.1.2 **Acciones para abordar los
riesgos** and 6.1.3 **Acciones para abordar las oportunidades**, and 10.3 is part
of 10.1 **Mejora continua**. Untick
**Aplica** on the requirements that do not apply and justify each one;
without a justification the error shows on its row and nothing is saved: for
example, **Justifica por qué no aplica el apartado 8.3 (Diseño y desarrollo de
los productos y servicios).**

Versions approved before the 2026 numbering are never rewritten: the page and
the PDF of a version show exactly the rows it stored, with its own codes (6.1,
10.3), and never a 2026 row it did not store. A new draft started from such a
version inherits by this rule: each of 6.1.1, 6.1.2 and 6.1.3 takes what 6.1
said, and 10.1 applies when both 10.1 and 10.3 applied, keeping any
justification either stored; otherwise it does not apply and keeps the
justification of each one that did not. Justifications are joined in code order. A
draft that still stores 2015 codes shows them until its applicability is
written: its form already shows the 2026 rows, and saving it converts the draft
by the same rule. Approving it without saving approves what it stores, and the
next draft converts. **Apartados desconocidos en «aplicabilidad»: 6.1. Se
admiten los del catálogo, de 4.1 a 10.2.** is shown if 6.1 or 10.3 is sent.

### Scope screens

- **Alcance del SGC** shows the version in force: its number, state,
  approval, statement, products and services, sites (with their lines),
  notes, the **Procesos que cubre**, the **Documentos que cita** and the
  **Aplicabilidad de los requisitos** table. Without a version in force it
  shows **Todavía no hay un alcance aprobado.** and links the draft, if any.
- **Historial** (history) lists every version, newest first, with its state,
  how many processes, documents, products and services and sites it holds,
  who approved it and when, and since when it is obsolete.
- **A version's page** shows the same as the version in force and, on a
  draft, **Editar**, **Eliminar** and **Aprobar** by role.

### Scope PDF

**PDF**, on the page of the version in force and on each version's page,
renders that version of the scope (`alcance_sgc_v<N>.pdf`):

- the version, its state, who approved it and when, since when it is
  obsolete, and how many requirements apply and how many do not;
- the scope statement, the products and services, the sites and the notes;
- the applicability table: clause, requirement, **Aplica** or **No aplica**,
  and justification;
- at the end, the requirements that do not apply with their justification,
  or **Todos los requisitos aplican.** (every requirement applies).

Any version can be exported, a draft too, which the PDF identifies by its
state. Without a version in force, the PDF of the version in force is not
rendered: **No hay ninguna versión vigente del alcance.**

## Processes

**Procesos** (processes, `/procesos/`), in the **Contexto** menu, is the QMS
process map (ISO 9001:2026 clauses 4.4 and 8.1): the processes, their owner,
what they take in and deliver, the resources and criteria they run on and the
processes they interact with. Quality objectives and risks and opportunities
pick their process from this register. Every role reads processes;
administrators and auditors create and edit them; only administrators delete.

### The process

To add a process, click **+ Nuevo proceso** and fill in:

- **Nombre** (name; required and unique: **Ya existe un proceso con ese
  nombre.**);
- **Tipo** (type): **Estratégico**, **Operativo** or **Soporte** (strategic,
  operational or support; optional);
- **Responsable**: the person who owns the process (optional);
- **Procesos relacionados** (related processes): the processes it interacts
  with (to pick several, hold down Ctrl, or ⌘ on a Mac);
- **Procesos anteriores (entregan sus salidas a este)** and **Procesos
  siguientes (reciben las salidas de este)** (previous processes, which hand
  their outputs to this one, and next processes, which receive its outputs):
  the process sequence;
- **Información documentada que cita** (documented information it cites): the
  documents it consults or uses;
- **Entradas**, **Salidas** and **Recursos** (inputs, outputs and resources);
- **Criterios de operación** (operating criteria, 8.1) and **Criterios de
  aceptación** (acceptance criteria) of its outputs;
- **Notas**.

"Control de proveedores externos" (external supplier control) is no longer
ticked by hand: it is "Sí" (yes) when at least one provider cites the process.

**Rules:**

- The relation works both ways: the page of each related process shows this
  one too. A process cannot be related to itself, and the picker does not
  offer it.
- On an edit, the related processes picked replace the previous ones; picking
  none leaves the process related to no other.
- The sequence has a direction: a previous process hands its outputs to this
  one and a next one receives its outputs, and each one's page shows it. A
  process cannot precede or follow itself: **Un proceso no puede ser anterior
  ni siguiente de sí mismo.**
- On an edit, the previous and next processes and the documents picked replace
  the earlier ones. Only the documents you may read are offered.

### Screens

- **The list**, by name, shows each process's type and owner and how many
  related processes, quality objectives and risks and opportunities it has.
  **Filters**: **Tipo** and **Responsable** (only the people owning a process
  are offered).
- **A process's page** shows every field, its **Procesos relacionados**, its
  **Procesos anteriores** and **Procesos siguientes**, the **Información
  documentada** it cites, the **Alcance del SGC** versions citing it and
  the **Registros que citan el proceso** (records citing the process):
  **Objetivos de calidad**, **Riesgos** and **Oportunidades**, each linked,
  and, for those who may read audits, the **Auditorías · 9.2** citing it and
  the **Programas de auditoría · 9.2.2** planning it. A process cited that way
  cannot be deleted.
- **Deleting**: only a process without related processes or sequence, that
  cites no documents and that no objective, risk, opportunity or scope version
  cites can be deleted. Otherwise its page shows no
  **Eliminar** button and the system refuses the delete with one of these
  messages:
  - **No se puede eliminar un proceso relacionado con otros procesos; quita
    antes esas relaciones.**
  - **No se puede eliminar un proceso al que se refieren objetivos de calidad;
    quítalo antes de esos objetivos.**
  - **No se puede eliminar un proceso al que se refieren riesgos u
    oportunidades; quítalo antes de esos registros.**
  - **No se puede eliminar un proceso con procesos anteriores o siguientes;
    quita antes esa secuencia.** (with a sequence)
  - **No se puede eliminar un proceso que cita documentos; quita antes esas
    citas.** (cites documents)
  - **No se puede eliminar un proceso al que se refieren versiones del alcance;
    quítalo antes de esas versiones.** (cited by scope versions)
  - **No se puede eliminar un proceso vinculado a proveedores externos;
    quítalo antes de esos proveedores.** (linked to external providers)

## Risks and opportunities

**Riesgos** (risks, `/riesgos/`) and **Oportunidades** (opportunities,
`/oportunidades/`), in the **Planificación** menu, are the two registers of
ISO 9001:2026 clause 6.1, which treats risks and opportunities as separate
concepts. A risk is assessed by its likelihood and impact; an opportunity by
its benefit and feasibility. Each record has its actions, with an owner, a
deadline and an effectiveness evaluation, and a risk also has a residual
assessment. Every role reads both registers and their PDFs. Administrators
and auditors create and edit records, and add, edit and evaluate actions;
only administrators delete.

### The record

Press **+ Nuevo riesgo** or **+ Nueva oportunidad** and fill in:

- **Título** and **Descripción**;
- **Origen**: **Interno** (internal) or **Externo** (external) to the
  organization;
- **Parte interesada** (interested party, optional; see
  [Interested parties](#interested-parties)), **Cuestión del contexto**
  (context issue, optional; in force only, see
  [Organization context](#organization-context)) and **Proceso** (optional;
  see [Processes](#processes));
- **Responsable** (owner, a person);
- the assessment, the risk's **Tratamiento** (treatment) or the opportunity's
  **Decisión** (see [Assessment](#assessment)) and the **Estado** (see
  [States and review](#states-and-review));
- **Fecha de identificación** (identification date): the form starts on
  today; never in the future;
- **Próxima revisión** (next review, optional): never before the
  identification date;
- **Notas** (notes).

A record with actions cannot be deleted: **No se puede eliminar un riesgo que
tiene acciones; elimina antes sus acciones.** (or the same message for an
opportunity).

### Assessment

Each value runs from 1 to 5. The product of a pair gives the risk's level or
the opportunity's priority:

| Register | Values | Result |
|---|---|---|
| Risk | **Probabilidad (1-5)** (likelihood) × **Impacto (1-5)** (impact) | **Nivel** (level): **Bajo** (low) 1–4, **Medio** (medium) 5–9, **Alto** (high) 10–16, **Crítico** (critical) 20–25 |
| Opportunity | **Beneficio (1-5)** (benefit) × **Viabilidad (1-5)** (feasibility) | **Prioridad** (priority): **Baja** (low) 1–6, **Media** (medium) 8–12, **Alta** (high) 15–25 |

- Both values of a pair are given together, or both are left on **Sin
  valorar** (not assessed). Until then the record shows **Sin valorar**: a
  to-do the dashboard flags.
- A risk's **Tratamiento**: **Aceptar** (accept), **Mitigar** (mitigate),
  **Transferir** (transfer) or **Evitar** (avoid). An opportunity's
  **Decisión**: **Aprovechar** (pursue), **Posponer** (postpone) or
  **Descartar** (discard). Both may stay on **— Sin decidir —** (undecided).
- A risk's **residual assessment**: **Probabilidad residual (tras las
  acciones)** and **Impacto residual (tras las acciones)** (after the actions)
  give the **Nivel residual** (residual level) on the same bands. It needs the
  risk's assessment first: **La valoración residual necesita antes la
  valoración del riesgo («probabilidad» e «impacto»).**

### States and review

| Register | Open states | Closed states |
|---|---|---|
| Risk | **Identificado** (identified), **En tratamiento** (being treated), **Controlado** (under control) | **Cerrado** (closed) |
| Opportunity | **Identificada** (identified), **En curso** (in progress) | **Aprovechada** (pursued), **Descartada** (discarded) |

- The state is changed on the record's form.
- A closed record takes no new actions: **El riesgo está cerrado: no admite
  acciones nuevas.** or **La oportunidad está aprovechada o descartada: no
  admite acciones nuevas.** Its existing actions can still be edited and
  evaluated.
- **Overdue rule.** An open record whose **Próxima revisión** is before today
  shows **Revisión vencida** (review overdue). A closed record is never
  overdue.

### Actions

On the record's page, **+ Nueva acción** records:

- **Descripción**;
- **Responsable** (owner, a person);
- **Fecha límite** (deadline);
- **Estado**: **Pendiente** (pending, to start with), **En curso** (in
  progress), **Completada** (completed) or **Cancelada** (cancelled);
- **Fecha de finalización (solo si está completada)** (completion date, only
  when completed): required on a completed action, never in the future and
  only in that state.

A pending or in-progress action past its deadline shows **Vencida**
(overdue). An action never moves to another record.

**Effectiveness evaluation (6.1.2 b).** A completed action shows **Evaluar
eficacia** (evaluate effectiveness, or **Reevaluar** once evaluated), which
records:

- **Resultado** (result): **Eficaz** (effective) or **No eficaz** (not
  effective);
- **Fecha de la evaluación** (evaluation date): the form starts on today;
  never before the action's completion nor in the future;
- **Comentario**.

Only a completed action is evaluated: **Solo se evalúa la eficacia de una
acción completada.**

### Screens

- **The list** filters by **Estado**, **Nivel** (or **Prioridad**),
  **Responsable**, **Proceso**, **Cuestión del contexto**, **Origen**, **Sin
  valorar**, **Revisión vencida** and **Abierto** (or **Abierta**, open); risks also by
  **Probabilidad**, **Impacto** and **Alto o crítico sin acción abierta**
  (high or critical without an open action). It shows each record's process,
  owner, level and residual level with the treatment (or priority with the
  decision), state, **Próxima revisión** (with an overdue badge) and
  **Acciones abiertas** (pending or in-progress actions).
- **The heat map** (**Mapa de calor**), above the risk list, is a 5 × 5 grid:
  likelihood on the rows (5 at the top) and impact on the columns. Each cell
  counts the open assessed risks with that likelihood and impact, takes the
  colour of its level and opens the list filtered by it.
- **A record's page** shows its **Valoración** (assessment, with the level
  before and after the actions for a risk), its **Identificación**, its
  **Descripción**, its **Notas** and the **Acciones** table.

### PDF

**PDF** on each list produces the whole register as of today:

- a summary of the open records: how many there are by level (or priority),
  how many are **Sin valorar** and how many have a **Revisión vencida**, and
  how many are closed;
- in the risk PDF, the heat map as a table;
- the open records and, in a section of their own, the closed ones, each
  group by level (or priority) from the highest, the unassessed last, then by
  title. For each record: process, owner, origin, level and residual level
  with the treatment (or priority and decision), state, next review and
  description;
- a table of its actions: description, owner, deadline, state and
  effectiveness (result, date and comment).

Risks by level and opportunities by priority are also management review
inputs (see [Inputs (9.3.2)](#inputs-932)).

## Quality objectives

**Objetivos de calidad** (`/objetivos-calidad/`, ISO 9001:2026 clause 6.2)
records what the QMS sets out to achieve, how it is measured and whether it is
on track. Every role reads objectives and measurements, because objectives
must be communicated. Administrators and auditors create, edit, record
measurements and change an objective's state; only administrators delete.

### The objective

Press **+ Nuevo objetivo** and fill in:

- **Título** and **Descripción**;
- **Proceso** (optional; processes come from the process register, see
  [Other registers](#other-registers));
- **Responsable** (owner, a person);
- **Indicador** and **Unidad** (for example %, days);
- **Meta** (target) and **Sentido de la meta** (direction): **≥ igual o
  superior a la meta** is met at or above the target, **≤ igual o inferior a
  la meta** at or below it;
- **Valor inicial** (baseline, optional);
- **Frecuencia de medición**: **Mensual**, **Trimestral** (quarterly),
  **Semestral** (half-yearly) or **Anual**;
- **Fecha de inicio** and **Fecha límite** (deadline, not before the start);
- **Año** (year; left empty, it takes the start date's year);
- **Recursos necesarios** (resources needed) and **Cómo se evalúan los
  resultados** (how results are evaluated).

Numbers take a decimal point or comma.

### States

An objective starts **Activo**. Its page closes it with **Alcanzado**
(achieved), **No alcanzado** (not achieved) or **Cancelar** (state
**Cancelado**); **Reactivar** makes it active again. Only an active objective
takes measurements.

### Measurements

On the objective's page, **+ Nueva medición** records:

- **Fecha**: the form starts on today;
- **Valor**;
- **Registrada por**: the form starts on your own person;
- **Comentario**.

**Rules:**

- One measurement per objective and date: **El objetivo ya tiene una medición
  en esa fecha.**
- The date lies in the objective's period and is never in the future.
- Measurements are added, edited and deleted only while the objective is
  **Activo**: **Solo se pueden añadir o modificar mediciones de un objetivo
  activo.**
- Once an objective has measurements, its target and direction are fixed and
  it cannot be deleted (delete its measurements first, while it is active).
  Its period must keep including them.

### Actions of an objective

On the objective's page, actions are planned (what is to be done, person
responsible, deadline, state and result). A completed action needs its
completion date (not in the future) and its result; overdue ones carry the
**Vencida** (overdue) label and appear in the yearly PDF. Actions are added
only to an active objective, an objective with actions is not deleted, and
deleting an action asks for the reason. The objective also cites the published
version of the quality policy it supports and the risks and opportunities it
addresses (a risk or opportunity cited by an objective is not deleted).

### Status and trend

- Each measurement meets the target or not, and so does the objective,
  through its latest measurement: **Cumple**, **No cumple**, or **Sin medir**
  without measurements.
- **Tendencia** (trend) compares the latest measurement with the one before:
  **Sube** (up), **Baja** (down) or **Estable**.
- **Overdue rule.** An active objective's next measurement is due one
  frequency period after its latest measurement, or after its start date when
  it has none, and never later than its deadline. Once that date has passed,
  the objective shows **Medición vencida** (overdue measurement).

### Screens

- **The list** filters by **Año**, **Estado**, **Responsable** and
  **Proceso**. It shows each objective's indicator, target, latest value,
  **Meta cumplida** (target met), owner, deadline, **Próxima medición** (next
  measurement, with an overdue badge) and state.
- **An objective's page** shows its **Resultado** (target, baseline, latest
  value and whether it meets the target, trend, next measurement), its
  **Planificación**, the **Mediciones** table and the **Evolución** chart of
  the measurements against the target.

### PDF

**PDF** *year* on the list produces the objectives of the year in the
**Año** filter, or of the current year:

- the objectives counted by state, how many active objectives meet their
  target and how many have an overdue measurement;
- each objective, by deadline and title, with its process, indicator, target,
  baseline, owner, deadline, frequency, state, latest value and date, met or
  not, trend, next measurement, resources and evaluation;
- a table of its measurements: date, value, met or not, and comment.

## Changes to the QMS

**Cambios** (`/cambios/`, menu **Planificación**) records the changes to the quality
management system planned under ISO 9001:2026 clause 6.3. Each change keeps
where it comes from, its purpose and potential consequences, how the
integrity of the QMS is kept, the resources, the responsibilities and
authorities, to whom and how it is communicated, the processes and documents
it affects and the tasks that carry it out. It then records its approval, its
implementation and the review of its effectiveness. Every role reads changes,
their tasks and their PDFs. Administrators and auditors propose and edit
changes and tasks, record the implementation and review the effectiveness;
only administrators approve, cancel and delete.

### The change

Press **+ Nuevo cambio** and fill in:

- **Título** and **Descripción**;
- **Origen**: **Revisión por la dirección** (management review), **No
  conformidad**, **Auditoría**, **Riesgo**, **Oportunidad**, **Cuestión del
  contexto** (context issue) or **Otro** (other);
- **Registro que lo origina (del origen elegido)** (optional): the record the
  change comes from, with the records grouped by origin. Only review actions
  of type **Cambio en el SGC** and context issues in force are offered. A
  record of another origin is refused (**El registro elegido no corresponde
  al origen «…»; elige uno de ese origen o ninguno.**). The origin **Otro**
  has no record;
- the considerations of clause 6.3: **a) Propósito del cambio** (purpose,
  required), **a) Consecuencias potenciales** (potential consequences), **b)
  Integridad del SGC** (integrity of the QMS), **c) Disponibilidad de
  recursos** (resources) and **d) Asignación de responsabilidades y
  autoridades** (responsibilities and authorities). The last four may stay
  blank when the change is proposed, but approving it needs them;
- **Comunicación (a quién y cómo)** (communication: to whom and how);
- **Responsable** (owner, a person);
- **Fecha de propuesta** (proposal date): the form starts with today's;
  never in the future;
- **Fecha prevista de implantación** (planned implementation date; optional
  when proposing, needed to approve): never before the proposal date;
- **Procesos afectados** and **Documentos afectados** (processes and
  documents affected; only the documents the role may read);
- **Roles afectados** (roles affected, optional): the QMS roles the change
  reaches (clause 5.3). The same rules as the processes and documents apply:
  they can change while the change is proposed or approved, and an unknown
  role is refused (**Roles desconocidos en «roles»: …**). The role's page
  lists the changes that cite it.

A record a change comes from cannot be deleted; for example: **No se puede
eliminar un riesgo al que se refieren cambios en el SGC.**

Once the change is implemented, each affected document can name the revision
that implements it (administrators and auditors). Every change of the planned
date is kept in an immutable history (date, person, previous and new date,
reason); once the change is approved the reason is mandatory.

### Tasks of a change

On the change's page, **+ Nueva tarea** records:

- **Descripción**;
- **Responsable** (owner, a person);
- **Fecha límite** (deadline);
- **Estado**: **Pendiente** (at first), **En curso** (in progress),
  **Completada** or **Cancelada**;
- **Fecha de finalización (solo si está completada)** (completion date):
  required for a completed task, never in the future and only in that state;
- **Resultado**.

Tasks are added, edited and deleted while the change is proposed or
approved; deleting them is for administrators. A task never moves to another
change. A pending or in-progress task past its deadline, in a proposed or
approved change, shows **Vencida** (overdue).

### Lifecycle of a change

| State | What can change | Next step |
|---|---|---|
| **Propuesto** (proposed) | Everything, with **Editar**, and its tasks | An administrator approves it (**Aprobar**) or cancels it |
| **Aprobado** (approved) | The owner, the planned date, the communication, the processes, the documents, the roles and the tasks | An administrator or an auditor records the implementation (**Registrar la implantación**); an administrator may cancel it |
| **Implantado** (implemented) | Nothing | An administrator or an auditor reviews the effectiveness (**Revisar la eficacia**) |
| **Eficacia revisada** (effectiveness reviewed) | Nothing | Final state |
| **Cancelado** (cancelled) | Nothing | Final state |

The decisions are taken under **Decidir sobre el cambio** on the change's
page, which offers each role only those it may take:

- **Aprobar** needs the four considerations, the planned date and at least
  one task that is not cancelled. When something is missing, the message
  lists it (**Para aprobar el cambio falta: …**). The change is approved
  today, in the name of the person linked to the user. From then on its plan
  (the title, the description, the origin with its record, the purpose and
  the four considerations) no longer changes. The planned date can move, but
  not be removed.
- **Registrar la implantación** needs every task completed or cancelled, and
  at least one completed (**Quedan tareas pendientes o en curso; complétalas o
  cancélalas antes de implantar el cambio.**). The **Fecha de implantación**
  (implementation date) is never in the future nor before the approval.
- **Revisar la eficacia** records the **Resultado** (**Eficaz** or **No
  eficaz**), the **Fecha de la revisión** (never before the implementation
  nor in the future) and the **Comentario (obligatorio si no ha sido
  eficaz)** (comment, required when the change was not effective). Someone
  other than the change's owner reviews it (**La persona que revisa la eficacia no puede
  ser la responsable del cambio.**).
- **Cancelar el cambio** needs the **Motivo de la cancelación** (reason); the
  change is cancelled today and its tasks stay as they were.
- **Eliminar** (administrators) works only on a proposed change, and deletes
  its tasks too.

An approved change is **Fuera de plazo** (late) when its planned
implementation date is before today. None of these decisions is taken from the
MCP server (see [Agents and API tokens](#agents-and-api-tokens)).

### Change screens

- **The list** filters by **Texto (título o descripción)** (text in the title
  or description), **Estado**, **Origen**, **Responsable**, **Proceso**,
  **Fuera de plazo** and **Con tareas vencidas** (with overdue tasks), and is
  paged; a page past the last one shows the last one. For each change it
  shows the origin with the record it comes from, the owner, the state, the
  **Implantación prevista** (with the **Fuera de plazo** badge) and the
  **Tareas abiertas** (pending or in progress).
- **The change's page** shows the **Plan del cambio**, the
  **Consideraciones** a) to d), the **Procesos afectados**, the **Documentos
  afectados** the role may read (an Operativo user sees only those in force),
  the **Roles afectados**, the **Tareas** and **Aprobación, implantación y eficacia**. The record the
  change comes from is linked for the roles that may read it; the others see
  **Registro vinculado** (linked record).
- **The pages of the origin records.** The page of a nonconformity, an audit,
  a risk, an opportunity or a context issue shows the card **Cambios en el SGC
  que origina** (changes it gives rise to), with each change's state. On a
  management review's page, each action lists the changes it gives rise to,
  and actions of type **Cambio en el SGC** offer **Planificar cambio** (plan a
  change) to those who create changes: it opens the change form with the
  origin and the action already chosen.
- **The dashboard** shows the **Cambios en el SGC** card (see
  [Dashboard](#dashboard)).

### Change PDFs

- **PDF** on the list produces the change register as of today:
  - how many changes are in each state and how many approved ones are late,
    with their list;
  - the changes grouped by state, the open ones first (proposed, approved and
    implemented), then those with the effectiveness reviewed and the
    cancelled ones. For each change: the origin with its record, the owner,
    the proposal, planned, approval and implementation dates, the tasks
    completed of the total and the result (the effectiveness one, or the date
    and reason of the cancellation).
- **Plan PDF** on the change's page produces its plan:
  - the title, the state, the origin with its record, the owner and the
    proposal and planned dates;
  - the description, the considerations a) to d) and the communication;
  - the processes, documents and roles affected, with the same visibility
    rule as the page;
  - the tasks: description, owner, deadline (and whether overdue), state,
    completion date and result;
  - the approval, the implementation, the effectiveness review and, when it
    was cancelled, the cancellation.

The changes of the period are also a management review input (see
[Inputs (9.3.2)](#inputs-932)).

## External providers

**Proveedores** (`/proveedores/`, menu **Operación**) is the register of external
providers of processes, products and services (ISO 9001:2026 clause 8.4): who
they are, what they supply, which processes they affect, the criteria they
were selected on, whether they may supply and how the organization evaluates
them. Every role reads the providers, their evaluations and the PDF.
Administrators and auditors create and edit providers, and record and edit
evaluations; only administrators decide the state and delete.

### The provider

Press **+ Nuevo proveedor** and fill in:

- **Nombre** (name; required and unique: **Ya existe un proveedor con ese
  nombre.**);
- **NIF** (tax id; optional, unique when given): stored upper case without
  spaces or hyphens, with 8 to 10 letters or digits;
- **Persona de contacto**, **Correo electrónico** and **Teléfono** (contact
  person, e-mail and phone);
- **Tipo de suministro** (supply type, required): **Producto**, **Servicio** or
  **Proceso externalizado** (outsourced process), and **Qué suministra** (what
  it supplies);
- **Procesos afectados**: the QMS processes it affects (hold Ctrl, or ⌘ on a
  Mac, to pick several); on edit, the ones picked replace the earlier ones;
- **Criterios de selección** (selection criteria, 8.4.1);
- **Próxima evaluación** (next evaluation; see
  [The next evaluation](#the-next-evaluation));
- **Notas**.

A new provider starts **Pendiente** (pending); the form never changes the
state.

### States and decisions

| State | Meaning |
|---|---|
| **Pendiente** (pending) | Registered, no decision yet |
| **Aprobado** (approved) | May supply |
| **Condicionado** (conditioned) | May supply under the conditions the reason states |
| **Bloqueado** (blocked) | Must not supply |

- Only administrators decide, under **Decidir sobre el proveedor** on the
  provider's page: **Aprobar** (approve) with a **Motivo (opcional)**
  (optional reason), and **Condicionar** (condition) or **Bloquear** (block)
  with a required **Motivo** (**Indica el motivo de la decisión.**).
- The page does not offer the current state's decision, and the system
  refuses it without changing anything (for example, **El proveedor ya está
  aprobado.**).
- Each decision records today's date, the administrator's person and the
  reason, which the **Estado** card shows as **Decidido el**, **Decidido por**
  and **Motivo**. The audit log keeps the earlier decisions.
- There is no way back to **Pendiente**: a decision is corrected by another.
- An evaluation never changes the state by itself: the administrator decides
  in the light of the results. AI agents never decide the state.

### Supply verifications and decision history

**Supply verifications (8.4.2 d).** On the provider's page, **+ Nueva
verificación** records which supplied product or service was verified: date
(not in the future), what was verified, method (inspection, supplier
certificate, test, document review or other), result (conforming or
nonconforming), who verified and, when it led to a nonconformity, that
nonconformity. Administrators and auditors create and edit; only
administrators delete, with a reason. A provider with verifications cannot be
deleted.

**Decision history.** Each time an administrator approves, conditions or
blocks, the page adds a line with the date, who decided, the previous state,
the new one and the reason. Decisions made before this history exist only in
the audit log.

### Evaluations

Under **Evaluaciones** on the provider's page, **+ Nueva evaluación** records
an evaluation:

- **Fecha de la evaluación** (evaluation date): today by default and never in
  the future (**La fecha de la evaluación no puede ser futura.**);
- **Evaluador** (evaluator): an active person;
- **Calidad**, **Plazo de entrega**, **Servicio** and **Documentación**
  (quality, delivery time, service and documentation), each from 1 to 5;
- **Comentario** (comment);
- **Próxima evaluación** (next evaluation): after the evaluation date (**La
  próxima evaluación debe ser posterior a la fecha de la evaluación.**).

An evaluation's score is the mean of its four scores, with two decimals, and
its result follows from it:

| Score | Result |
|---|---|
| 3.50 or more | **Apto** (suitable) |
| 2.50 to 3.49 | **Condicionado** (conditioned) |
| Below 2.50 | **No apto** (not suitable) |

- The score and the result are computed; nobody writes them.
- A provider's latest evaluation is the one with the latest date; of two on
  the same date, the one recorded later.
- The provider's **Puntuación media** (average score) is the mean of all its
  evaluations.
- Any provider takes evaluations, a blocked one too, and an evaluation never
  moves to another provider.
- Administrators and auditors edit evaluations; only administrators delete
  them.

### The next evaluation

The provider's **Próxima evaluación** follows its evaluations:

- recording the provider's latest evaluation with a **Próxima evaluación**
  gives the provider that date; an older evaluation recorded later does not
  change it;
- afterwards, the provider follows the latest evaluation that has a next
  evaluation: when an edit or a delete changes that date (it is cleared or
  changed, the evaluation's date changes, or the evaluation is deleted), the
  provider takes the new one; when none remains, it keeps its own;
- a date typed on the provider's form stays until an evaluation changes that
  date.

An evaluation is **vencida** (overdue) when a provider that is not blocked has
its next evaluation before today.

### The provider's nonconformities

- A nonconformity with the **Proveedor** origin may name the provider that
  caused it in **Proveedor (solo con el origen «Proveedor»)**. With another
  origin, the system refuses the provider (**Solo una no conformidad de origen
  «Proveedor» puede indicar el proveedor.**).
- The provider's page lists its nonconformities, each with its link, and the
  nonconformity's page links to the provider.
- The nonconformity list filters by **Proveedor**.

### Information communicated to the provider (8.4.3)

The application has no separate register for what is communicated to external
providers: record it as a **communication plan** (the **Plan de comunicación**
register, clause 7.4) addressed to the provider. The application sends
nothing.

1. Under **Apoyo → Plan de comunicación**, press **Nueva
   comunicación planificada**. In **Asunto** (subject) and **Contenido o
   propósito** (content or purpose), write the requirements communicated (for
   example the acceptance criteria for the product or service, the controls,
   the competence required or the verification the organization will carry out
   at its premises).
2. Choose the scope **Externa** and select the provider under **Proveedores**
   (a blocked provider is not offered for new plans).
3. After communicating them, press **Registrar comunicación** on the plan and
   save the date and the evidence (for example the e-mail or minutes
   reference).

The provider's page lists under **Comunicaciones al proveedor** the plans
addressed to it, each with a link and its latest recorded communication (date
and evidence), or **Sin comunicaciones registradas** when it has none. When no
plan is addressed to the provider, the section says so. Retired plans stay in
the list with the **Retirada** badge, because they are evidence of what was
communicated. Only users who may read the communication plan see the section.

### Screens

- **The list**, by name, shows what each provider supplies, its state, the
  latest result with its score (and the average when there is more than one
  evaluation), the next evaluation with the **Evaluación vencida** badge and
  its open nonconformities out of the total. **Filtros** (filters):
  **Nombre**, **Estado**, **Tipo de suministro**, **Proceso**, **Con
  procesos** (linked to processes), **Último resultado** (latest result) and
  **Evaluación vencida**.
- **A provider's page** shows its **Identificación**, its **Estado**, its
  **Desempeño** (performance, 9.1.3 f: evaluations, latest result, average
  score and open nonconformities out of the total), what it supplies, its
  selection criteria and notes, its **Procesos afectados**, its **No
  conformidades**, its **Comunicaciones al proveedor** (8.4.3) and its
  **Evaluaciones**.
- **Deleting** (administrators): a provider with evaluations or
  nonconformities is not deleted. Its page shows no **Eliminar** and the
  system refuses it (**No se puede eliminar un proveedor que tiene
  evaluaciones; bloquéalo en su lugar.**). Nor is a process linked to
  providers deleted.
- The **Proveedores** card on the [dashboard](#dashboard) counts the providers
  that need attention.

### Approved providers PDF

**PDF**, on the list, produces for every role the list of approved providers
an audit usually asks for (`proveedores_YYYY-MM-DD.pdf`):

- the header counts the providers registered and by state, the overdue
  evaluations and the **Puntuación media de los aprobados**, the mean of every
  evaluation of the approved providers;
- **Proveedores aprobados y condicionados** (approved and conditioned), by
  name: what each supplies, its processes, its state with the date and the
  reason, the date, score and result of its latest evaluation, its average
  score with the number of evaluations, its next evaluation (and whether it is
  overdue) and its open nonconformities;
- **Proveedores pendientes y bloqueados** (pending and blocked), by name and
  with the same data.

## Management review

**Revisión por la dirección** (`/revisiones-direccion/`, ISO 9001:2026 clause
9.3) records each review of the QMS by top management: what was presented,
what was concluded and what was decided. Administrators and auditors read and
write reviews and their actions; only administrators hold, close and delete.
Operativo users have no access.

### The review

Press **+ Nueva revisión** and fill in:

- **Fecha de la reunión** (meeting date);
- **Periodo revisado: desde** and **hasta** (period reviewed): it ends on or
  before the meeting (**El periodo revisado debe terminar en la fecha de la
  reunión o antes.**);
- **Asistentes** (attendees, people);
- a comment for each input of clause 9.3.2, a) to f) (the c) comment also
  covers external providers).

### States

| State | What can change | Who moves it |
|---|---|---|
| **Borrador** (draft) | The meeting, period, attendees and comments: **Editar** | An administrator presses **Celebrar revisión** (hold) |
| **Celebrada** (held) | Only the comments and the conclusions: **Comentarios y conclusiones** | An administrator presses **Cerrar revisión** (close) |
| **Cerrada** (closed) | Nothing; only the follow-up of its actions | Final: there is no way back |

- **Holding** needs a meeting date that is not in the future and at least one
  attendee (**Indica al menos un asistente antes de celebrar la revisión.**).
  It records the administrator's person as **Celebrada por** and freezes the
  inputs.
- **Conclusions.** Once the review is held, **Comentarios y conclusiones**
  takes the comments and the **Conclusiones sobre la conveniencia, adecuación y
  eficacia del SGC** (conclusions on the suitability, adequacy and
  effectiveness of the QMS).
- **Closing** needs the conclusions (**Escribe las conclusiones antes de
  cerrar la revisión.**) and records the closing date.
- **Deleting** (administrators) is only for a draft without actions.

### Inputs (9.3.2)

The review's page lists each input with figures drawn from the registers for
the period, next to its comment:

- **a)** the actions of earlier reviews: open at the end of the period, by
  state, completed after it, overdue, and completed in the period;
- **b)** external and internal issues: those new, changed and superseded in
  the period, with their list, and how many are in force, how many are
  relevant and how many concern climate change (all and only the relevant
  ones); interested parties; the QMS scope version in force and its approval
  date; and risks and opportunities: registered, new and changed in the
  period, the risks by level with the open high or critical ones, and the
  opportunities by priority;
- **c)** customer satisfaction (surveys and average score), quality objectives
  (on target, off target, without measurement, with an overdue measurement,
  by state), process performance (audit indicator records), nonconformities
  (detected by severity and origin, closed, and the effectiveness of
  corrective actions), audits (in the period, completed, findings by type) and
  external providers (9.1.3 f): the providers by their current state (the
  system keeps no history of states), those overdue for evaluation on the
  cut-off date, the evaluations in the period with their average score and
  results, the providers with a **No apto** evaluation in the period, and the
  nonconformities with the **Proveedor** origin detected in the period, with
  the ten most cited providers; and the changes to the QMS (6.3): those
  proposed, approved, implemented, with the effectiveness reviewed (effective
  and not effective) and cancelled in the period, each counted by the date of
  that stage; those implemented or reviewed in the period, with their state,
  dates and result, the most recent first; and the approved ones that were
  late on the cut-off date, neither implemented nor cancelled, with their
  owner, the most overdue first. Each list shows ten at most and says when
  there are more (**Se muestran los 10 más recientes de …**);
- **d)** training: sessions, hours and topics;
- **e)** the effectiveness of actions on risks and opportunities: each action
  records its own (see [Actions](#actions)), but the review does not summarize
  it yet, so the comment covers it;
- **f)** improvements implemented in the period.

The figures count the period up to its end, or up to today when the end is
later (the **Fecha de corte**, cut-off date); the counts of issues in force
and the scope version are those of the moment they are computed. Reviews held
before the provider register existed show no provider figures, those held
before the context issue register show neither the issues nor the scope, and
those held before the change register show no changes. In a
draft they are computed live and marked **Datos provisionales**. Holding the review freezes them, so
the review and its minutes keep showing what was presented even if the
registers change later.

### Actions (9.3.3)

Under **Resultados: acciones** (results: actions), **+ Nueva acción** records a
decision:

- **Tipo**: **Oportunidad de mejora** (improvement opportunity), **Cambio en
  el SGC** (QMS change) or **Necesidad de recursos** (resource need);
- **Descripción**, **Responsable** and **Fecha límite** (deadline);
- **Estado**: **Pendiente**, **En curso** (in progress), **Completada** or
  **Cancelada**;
- **Fecha de finalización** (completion date, only when completed) and
  **Resultado**.

**Rules:**

- Actions are added, edited and deleted while the review is a draft or held.
  Once it is closed, **Seguimiento** (follow-up) changes only the state, the
  completion date and the result.
- A completed action needs its completion date: never in the future, nor
  before the review's date. The review's date cannot move past a completed
  action.
- An action is overdue when it is **Pendiente** or **En curso** after its
  deadline.

### Screens

- **The list** filters by **Año** and **Estado**, and counts each review's
  attendees and its open, overdue and total actions.
- **The review's page** shows the **Reunión** (meeting), the conclusions, the
  inputs with their comments and the actions with an overdue badge.
- **Registro de acciones** (action register, `/revisiones-direccion/acciones`)
  lists every review's actions and filters by **Estado**, **Responsable**,
  **Tipo** and **Vencidas** (overdue).
- The dashboard card **Acciones de la revisión por la dirección** lists the
  overdue actions.

### Minutes PDF

**Acta PDF** on the review's page produces the minutes:

- the meeting: date, period, state, attendees, who held it, the closing date
  and the cut-off date of the data;
- each input with its figures and comment, marked **BORRADOR — datos
  provisionales** while the review is a draft;
- the conclusions;
- the actions: type, description with the changes to the QMS it gives rise
  to and their state, owner, deadline (and whether overdue), state,
  completion date and result;
- the date the minutes were generated.

## Measuring equipment and calibrations

**Equipos y calibraciones** (measuring equipment, `/equipos/`), in the
**Apoyo** menu, supports clause 7.1.5. Every role reads it; administrators and
auditors create and edit equipment and record checks; only administrators delete
equipment that has no checks yet.

The list shows each equipment's state (**Apto**, **No apto · fuera de
servicio**, **Vencido**, **Sin comprobar** or **Retirado**) and filters by code
and by state. The dashboard card **Equipos de seguimiento y medición** counts the
equipment in use that is overdue, unfit or never checked.

Each equipment record has a unique **Código**, **Nombre**, **Número de serie**,
**Ubicación**, **Uso previsto** and **Responsable**, plus two optional texts:

- **Identificación del estado de calibración** (how the calibration status is
  identified: which label the equipment carries and where it is placed).
- **Medidas de protección** (how it is protected against adjustment, damage or
  deterioration: storage, handling, seals).

You set and change them wherever the other fields can be changed. An empty value
is shown as «Sin registrar».

Each calibration or verification is recorded from the equipment page with
**Registrar comprobación**. Besides the date, type, result, who performed it and
the traceability reference, every new check answers **Etiqueta de estado
actualizada** (status label updated) and **Protección intacta** (protection
intact) with **Sí** or **No**. Both answers are required. If either is **No**, the
**Observación** is required too. The answers do not change the result, the next
date, the impact evaluation, the cited standard or the certificate rules.

Checks cannot be edited or deleted, so a wrong answer is corrected with a new
check. Checks recorded before these answers existed keep them empty and show
«No registrado»; nothing is filled in afterwards.

The organization remains responsible for applying the label and the protection
in practice, for deciding which measures are enough for each item, and for
acting on the observations. The application records what was done; it does not
verify it.

## Leadership evidence and awareness sessions

**Liderazgo** (leadership, `/liderazgo/`, clause 5.1) keeps immutable evidence of
top management's commitment. Every role reads it; administrators and auditors
record it, and only an administrator can annul an entry, with a reason, from
the web. Each entry has a date, a person of top management, an **Apartado**
(item), a description and an optional reference. The items are **5.1.1 a** to
**5.1.1 j**, **Promover la cultura de la calidad y el comportamiento ético**
(promote a culture of quality and ethical behaviour; stored as `5.1.1 cultura`)
and **5.1.2 a** to **5.1.2 c**, in that order. The culture item has no letter
because its lettering in the Spanish standard text has not been confirmed. The
coverage page lists all fourteen items with their count of evidence, and the
list filters by item and person.

**Sensibilización** (awareness, `/sensibilizacion/`, clause 7.3) records
awareness sessions. A session needs at least one topic from a fixed list: a)
the quality policy, b) the relevant quality objectives, c) the person's
contribution to the effectiveness of the QMS, d) the implications of not
conforming, and **Cultura de la calidad y comportamiento ético** (quality
culture and ethical behaviour), which has no letter for the same reason. It can
be the only topic of a session. Sessions recorded before this topic existed do
not have it marked.

A session may also cite the roles whose responsibilities and authorities it
communicated (clause 5.3), in **Roles cuyas responsabilidades y autoridades se
comunicaron (opcional)**. Like its document revisions, the roles can be
changed and removed only while the session is a draft, and are fixed when it
is closed; earlier sessions cite none. An unknown role is refused (**El campo
«role_ids» no corresponde a ningún rol.**). The session's page lists them, or
shows **Sin roles citados.**; the role's page shows, for each person who holds
it, the latest closed session citing it that they attended (see [Roles and
responsibilities](#roles-and-responsibilities)).

## Design and development

**Diseño y desarrollo** (design and development, `/diseno/`, clause 8.3) records
design projects. Every role reads; administrators and auditors maintain
projects, stages, inputs, outputs and planned controls. Approving outputs,
authorizing changes and closing a project are decisions of an administrator
other than the project owner, on the web only.

Press **Nuevo proyecto** and fill in **Título** and **Producto o servicio que
se diseña** (both required), **Responsable** (an active person, required) and,
optionally, **Cliente**, **Procesos vinculados**, **Inicio previsto** and
**Fin previsto**. Two optional fields record who takes part in the design
(clause 8.3.2):

- **Partes interesadas que participan**: the interested parties of the
  register of clause 4.2 (see [Interested parties](#interested-parties)) that
  take part in the project. Several can be chosen.
- **Participación de las partes interesadas**: one free text for the whole
  project on how they take part, not one text per party.

Both can be changed or cleared while the project is in **borrador**,
**planificado** or **en curso**, like its other fields; a completed or
cancelled project keeps them as read-only evidence. The project's page links
every cited party, and each party's page lists the projects citing it. A draft
project that is deleted takes its citations with it. A party that a project
cites cannot be deleted: **No se puede eliminar una parte interesada que citan
proyectos de diseño: quita la cita de los proyectos que aún se pueden editar;
los proyectos completados o cancelados la conservan como evidencia.**

The outputs of a project (clause 8.3.5) have a type: **especificación**,
**plano o dibujo**, **procedimiento o instrucción**, **prototipo o muestra**,
**software**, **información para el uso previsto** (the information that the
product or service needs to be used as intended), or **otro**. They all need
acceptance criteria and go through versions and independent approval in the
same way; **información para el uso previsto** is not treated differently.

MCP agents can read, create and update projects with the `design_projects`
module, including `stakeholder_ids` and `stakeholder_participation`, and
outputs with `design_outputs` (see [`mcp.md`](mcp.md)); MCP never deletes,
approves, authorizes or completes.

## Other registers

These registers predate the modules above. All of them have screens, and the
MCP server (see [Agents and API tokens](#agents-and-api-tokens) and
[`mcp.md`](mcp.md), in Spanish) reads and writes them with the same role
rules.

| Register | Clause | Where | Fields |
|---|---|---|---|
| **Capacitaciones** (training) | 7.2 | Menu **Apoyo** | **Tema** (topic), **Fecha**, **Personal** and **Persona**, **Duración en Horas**, **Evaluación Final** |
| **Mejoras** (improvements) | 10.1 | Menu **Mejora** | **No conformidad** (required), **Acción correctiva**, **Acción preventiva**; the **Implantada** date is set when the improvement is recorded |
| **Satisfacción** (customer satisfaction) | 9.1.2 | Menu **Evaluación del desempeño** | **Cliente**, **Fecha de Encuesta**, **Puntuación (1-10)**, **Comentarios** |

Notes:

- Audit indicators, training and improvements feed the management review
  inputs.
- **Capacitaciones** filters by **Tema**, **Fecha** and **Personal**, and each
  session has a **PDF** (**Registro de capacitación**). Demonstrated competence
  can cite a session as evidence.
- A training session's **final evaluation** records the result (Eficaz, No
  eficaz or Pendiente), the date (not later than today nor earlier than the
  training), the evaluator and a comment. A result other than "Pendiente" needs
  the date and the evaluator. The earlier free text is shown as "Evaluación
  final (texto heredado)" (legacy text) and can no longer be edited.
- **Satisfacción** filters by **Cliente** and **Puntuación mínima** (minimum
  score), and each survey has a **PDF** (**Encuesta de satisfacción**).
- **Mejoras** lists ten improvements per page.
- **Proponer mejora** (propose an improvement). On the page of a
  nonconformity, an audit finding, a management review action, an opportunity
  or an objective, the **Proponer mejora** button creates the linked
  improvement in one step, with the record's description, its origin, today's
  date and, when the user is linked to an active person, that person as the
  owner, and opens it for editing. It is not offered on cancelled or
  discarded records.
- **Effectiveness trend.** Below the list, a table by quarter and year shows
  the improvements implemented, the effective ones, the ineffective ones, those
  pending review and the effectiveness rate (effective over reviewed); it also
  appears among the management review inputs.
- Every role records training, improvements and surveys; only administrators
  delete them.

### Communication to customers in a contingency (8.2.1 e)

The application has no separate register for what is communicated to customers
when a contingency occurs: record it as a **communication plan** (the **Plan de
comunicación** register, clause 7.4) marked **Plan de contingencia** and
addressed to the customers concerned. The application sends nothing.

1. Under **Apoyo → Plan de comunicación**, press **Nueva
   comunicación planificada**. In **Asunto** (subject) and **Contenido o
   propósito** (content or purpose), write what is communicated to the
   customers and why (for example the service interruption, the expected
   time to recover or the measures taken).
2. Choose the scope **Externa**, select the customers under **Clientes
   destinatarios** (or describe the recipients) and tick **Plan de
   contingencia**.
3. After communicating it, press **Registrar comunicación** on the plan and
   save the date and the evidence (for example the e-mail or minutes
   reference).

The mark can be cleared and set again when the plan is edited. The list of
plans filters by **Plan de contingencia** (**Todos**, **Solo planes de
contingencia** or **Sin marca de contingencia**), and the plan page shows the
mark. Existing plans start unmarked. In MCP, the `communication` module accepts
the `contingency` field and filter.

### Training resources

**Recursos de capacitación** (training resources, `/recursos-formacion/`), in
the **Apoyo** menu, records the resources needed (clause
7.1). Each resource has **Recurso necesario** (resource needed; required),
**Requiere capacitación del personal** (needs staff training) and
**Descripción y documentación** (description and documentation). The list
sorts them by resource, and each one's page shows its fields. Every role
reads them; administrators and auditors create and edit them; only
administrators delete them, from the resource's page.

Each training resource has a **type** (material, course, platform, facility or
other; optional), an **owner** (an active person) and a **status** (active or
withdrawn). The list filters by type and status. Earlier resources stay active,
with no type or owner.

### Audit indicators

**Indicadores de auditoría** (audit indicators, `/indicadores-auditoria/`),
in the **Evaluación del desempeño** menu, is a legacy register of audit results and
performance indicators (clause 9.1). Each indicator has **Área auditada**
(audited area; required, up to 50 characters), **Fecha de la auditoría**
(audit date; required, and a new indicator starts at today's date),
**Resultado** (result), **Acción correctiva** (corrective action) and
**Indicador de desempeño** (performance indicator).

- The list shows the most recent first and recalls that the register is
  legacy: new process indicators are recorded as
  [quality objectives](#quality-objectives), with their target and
  measurements.
- It is a read-only history: indicators are no longer created or edited here
  (not on the web, nor through the JSON API, nor through MCP). New indicators
  are recorded as quality objectives. Administrators can still delete an
  entry, with a reason.
- Every role reads them.

## Reports and e-mail notifications

### Monthly quality report

The **Informe mensual de calidad** (monthly quality report, clause 9.1) is a
PDF e-mailed to administrators on the 1st of each month. It covers the
calendar month that has just ended, and is not available from the web
screens.

The header gives the report's period (for example, **Periodo: septiembre de
2026**) and, under **Generado el**, the day it was generated: the 1st on which
it is sent, not the month's last day.

Each figure counts:

| Figure | What it counts |
|---|---|
| **Auditorías** | Audits dated in the month, in any state |
| **No conformidades** | Nonconformities detected in the month |
| **Satisfacción media** | The average score of the surveys dated in the month, out of 10 (0 without surveys) |
| **Capacitaciones** | Training sessions dated in the month |
| **No conformidades por estado** | The month's nonconformities, split by their state when the report is generated |
| **Acciones correctivas verificadas** | Corrective actions whose verification date is in the month, split into **Eficaces** and **No eficaces** |
| **Auditorías completadas** | Audits dated in the month that are **Completada** |
| **Hallazgos de auditoría por tipo** | Findings of the audits dated in the month, by type |
| **Mediciones registradas** | Quality objective measurements dated in the month |
| **Objetivos activos** | Objectives that are **Activo** when the report is generated and started by the month's last day |
| **Objetivos activos que cumplen la meta** | Of those, the ones meeting their target with the measurements up to the month's last day |
| **Objetivos activos con medición vencida** | Of those, the ones with an overdue measurement on the month's last day |

An objective closed after the month ended no longer counts as active, because
the system keeps no date of state changes.

### E-mail notifications

The server sends four scheduled e-mails, at the times below in the
organization's time zone. They go to active users with an e-mail address;
anyone else is skipped. The audit and document e-mails are not sent when
there is nothing to list.
The server side (Redis and Celery) is described in the
[operations guide](operaciones.md#redis-y-celery) (in Spanish).

| Subject | To | When | Contents |
|---|---|---|---|
| **Recordatorio de Auditorías Próximas** | Users with the **Auditor** role | Every day at 07:00 | Audits **Pendiente** or **En Proceso** dated from today to 7 days ahead, with area and date |
| **Reporte de Auditorías Pendientes** | Users with the **Administrador** role | Mondays at 08:00 | Every audit in state **Pendiente**, whatever its date, with number, area and date |
| **Reporte Mensual del Sistema de Gestión de Calidad** | Users with the **Administrador** role | The 1st of each month at 08:00 | The [monthly report](#monthly-quality-report) of the month that ended, attached as `reporte-calidad-YYYY-MM.pdf` |
| **Revisiones periódicas de documentos pendientes** | Administrators and document owners | Mondays at 08:00 | Documents in use whose next review date has arrived, with code, title and review date |

The document review e-mail works per recipient:

- Administrators receive the whole list, with each document's owner.
- Each owner receives their own documents through the user account linked to
  their person (an operativo, only documents in force).
- Owners without a linked user receive nothing.

The password reset e-mails are not scheduled: they are sent when someone asks
for a link or an administrator sends one (see
[Signing in and your account](#signing-in-and-your-account)).

## Glossary

| Spanish | English |
|---|---|
| Acción correctiva | Corrective action |
| Acción planificada | Action planned (nonconformity state) |
| Acta | Minutes (of a management review) |
| Administrador, Auditor, Operativo | The three roles: administrator, auditor, operational staff |
| Alcance | Scope |
| Alcance del SGC | QMS scope (clause 4.3), kept as versions: draft, in force and obsolete |
| Auditor jefe | Lead auditor |
| Borrador | Draft |
| Cambio en el SGC | Change to the QMS (clause 6.3): its plan, tasks, approval, implementation and effectiveness review |
| Capacitación | Training session |
| Causa raíz | Root cause |
| Celebrada | Held (management review) |
| Cerrada | Closed |
| Competencia acreditada | Demonstrated competence |
| Competencia requerida | Required competence |
| Contención | Containment |
| Cuestión del contexto | Context issue (an external or internal factor, clause 4.1) |
| Dar de baja, De baja | Withdraw, withdrawn (document) |
| Eficaz, No eficaz | Effective, not effective |
| En verificación | Under verification (nonconformity state) |
| Encuesta | Customer survey |
| Fecha límite | Deadline |
| Fuera de plazo | Late (an approved change past its planned implementation date) |
| Gravedad | Severity |
| Hallazgo | Audit finding |
| Línea de reporte | Reporting line (the roles above a role, up to the top) |
| Medición | Measurement |
| Meta | Target |
| Mejora | Improvement |
| Nivel, nivel residual | Level of a risk (likelihood times impact), before and after its actions |
| No conformidad | Nonconformity |
| Objetivo de calidad | Quality objective |
| Obsoleto | Obsolete (revision) |
| Origen | Origin |
| Panel | Dashboard |
| Parte interesada | Interested party |
| Persona | Person (who works under the QMS; not a user account) |
| Pertinente | Relevant (a context issue or an interested party that bears on the QMS) |
| Prioridad | Priority of an opportunity (benefit times feasibility) |
| Proceso relacionado | Related process (the relation works both ways) |
| Programa de auditoría | Audit programme |
| Propietario | Owner (document) |
| Responsable | Responsible person, owner |
| Revisión (documento) | Revision of a document |
| Revisión por la dirección | Management review |
| Revisión vencida | Review overdue (an open risk or opportunity, a context issue in force or an interested party past its next review) |
| Riesgo, Oportunidad | Risk, opportunity |
| SGC | QMS (quality management system) |
| Sin valorar | Not assessed yet (risk or opportunity) |
| Superada | Superseded (context issue) |
| Vencida | Overdue |
| Vigente | In force |
