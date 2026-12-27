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

Technical documentation:

- installation and server administration, in the
  [operations guide](operaciones.md) (in Spanish);
- the MCP server for AI agents, in the [MCP server guide](mcp.md) (in
  Spanish);
- the architecture, the permission matrix and the state rules, in the
  [services layer](architecture/services.md) (for developers).

## Contents

- [Leadership and top management](#leadership-and-top-management)
- [Orders and contracts](#orders-and-contracts)
- [Production and service](#production-and-service)
- [Release](#release)
- [Infrastructure and maintenance](#infrastructure-and-maintenance)
- [Process environment](#process-environment)
- [Operational controls](#operational-controls)
- [Measuring equipment and calibrations](#measuring-equipment-and-calibrations)
- [Knowledge and lessons](#knowledge-and-lessons)
- [Communication plan](#communication-plan)
- [Signing in and your account](#signing-in-and-your-account)
- [Working with the screens](#working-with-the-screens)
- [Roles and access](#roles-and-access)
- [Dashboard](#dashboard)
- [Users](#users)
- [Audit log](#audit-log)
- [Settings](#settings)
- [People and competence](#people-and-competence)
- [Nonconformities and corrective actions](#nonconformities-and-corrective-actions)
- [Read confirmations](#read-confirmations)
- [Awareness sessions](#awareness-sessions)
- [Document control](#document-control)
- [Audit programme, audits and findings](#audit-programme-audits-and-findings)
- [Organization context](#organization-context)
- [Interested parties](#interested-parties)
- [QMS scope](#qms-scope)
- [Processes](#processes)
- [Risks and opportunities](#risks-and-opportunities)
- [Quality objectives](#quality-objectives)
- [Changes to the QMS](#changes-to-the-qms)
- [Design and development](#design-and-development)
- [External providers](#external-providers)
- [Management review](#management-review)
- [Customers, complaints and satisfaction](#customers-complaints-and-satisfaction)
- [Improvements](#improvements)
- [Other registers](#other-registers)
- [Reports and e-mail notifications](#reports-and-e-mail-notifications)
- [Glossary](#glossary)

## Leadership and top management

In **Liderazgo → Liderazgo** (leadership, `/liderazgo/`), keep evidence of top
management's commitment and of customer focus (5.1). Every role reads;
administrators and auditors record evidence, also through MCP.

1. In **Roles y responsabilidades** (roles and responsibilities), tick **Alta
   dirección** (top management) on the roles that apply. The mark starts
   cleared, also on existing roles. Assign those roles from each person's page.
2. In **Liderazgo → Alta dirección**, check the active people who hold at least
   one of those roles. Deactivated people do not appear.
3. Press **Registrar evidencia** (record evidence) and give a date that is not in
   the future, a person of top management, the item **5.1.1 a–j**, **Promover la
   cultura de la calidad y el comportamiento ético** (promote a culture of
   quality and ethical behaviour; 5.1.1, without a letter) or **5.1.2 a–c**, and
   a description. You may add **Documento o referencia (opcional)** (document or
   reference, optional) and any number of citations of existing management
   reviews, communications made and quality objectives. The reference is text,
   as in the execution records: it does not upload or replace a file.

Whether the person and their role are active is checked when you record, not
historically for the date given. Earlier dates and repetitions are allowed.
Later changes to the person or the role do not alter the stored evidence. The
cited records are protected against deletion; a citation does not change their
state or imply approval.

The person filter of the list offers the current top management and anyone who
has evidence recorded, even if they no longer hold a top management role or are
deactivated.

**Evidence is never edited or deleted.** Only an Administrador from the web can
**Anular evidencia** (annul evidence), with a mandatory reason. The annulment
cannot be changed either: the original and the reason stay visible. Every entry
and annulment leaves an audit record with the user and the channel used.

**Cobertura por apartado** (coverage by item) shows the fourteen items (the one
on the culture of quality and ethical behaviour sits between 5.1.1 j and 5.1.2
a), the number of evidence entries not annulled for each and the latest one by
date (in a tie, the one recorded last). It is not an automatic declaration of
conformity. The list filters by item and person; unknown values do not filter.
Cited reviews keep their own permissions: a reader without access sees their
identifier, not their content.

## Orders and contracts

In **Operación → Pedidos y contratos** (orders and contracts, `/pedidos/`),
record an order, contract or accepted quotation with a unique internal code (up
to 50 characters), customer, date of receipt not in the future and mandatory
requirements. The customer's reference, delivery requirements and after-sales
requirements are optional. Filter by state, type or customer. Every role reads;
administrators and auditors create and edit drafts.

**Revisar requisitos** (review requirements) is for web administrators with a
linked active person only. It reviews the five checks of 8.2.3: customer,
delivery and after-sales, not stated but necessary, legal and own requirements;
each has the result **cumple** (met), **no cumple** (not met) or **no aplica**
(not applicable), and an optional note. Accepting requires that none is «no
cumple» and that **Diferencias resueltas** (differences resolved) is **Sí**
(yes). Without a documented statement from the customer, record their
confirmation with a date not in the future and the means. The result
accepted/rejected, the reviewing person and the server's current date are kept;
you cannot change them. No separation between author and reviewer is required.

Only an order whose **latest** review is accepted is **committed**. A reviewed
revision is read-only. **Nueva revisión** (new revision), after acceptance or
rejection, requires a reason and who the change has been communicated to; it
opens the next number (1, 2, …) pending review and leaves the earlier ones
immutable. Only the latest unreviewed one can be edited. The commercial identity
is fixed after the first review; changed requirements are saved in the new one.
Cancellation requires a reason and a web administrator, and freezes the order.
Only a web administrator deletes an order that is not cancelled and has a single
unreviewed revision. Cited customers and reviewers are protected against
deletion. MCP maintains drafts and reads the revisions and their requirement
reviews, but never decides, cancels or deletes.
On the order's page, **Editar vínculos** (edit links) cites communications made
in the 7.4 module and existing complaints from the same customer. Administrators
and auditors can change these sets even after acceptance; a cancelled order is
read-only. Choose «Sin comunicaciones» (no communications) or «Sin
reclamaciones» (no complaints) to empty a set, without combining that option
with records. The links are evidence: they do not change the requirements or
replace a review. Cited complaints and communications are protected against
deletion; communications made are never deleted.
The page also lists the production orders that cite the order, without editing
them.

## Production and service

In **Producción y servicio** (production and service, `/produccion/`), create a
production or service order with a unique code of your own, a description and a
mandatory process. You may add a customer, the exact approved version of a
design output, a batch or reference, a responsible person and planned dates (the
end not before the start). You do not need serial numbers.
The **Pedido aceptado** (accepted order) is optional: a new citation requires a
committed order and, if you give a customer, it must be the same one. You can
keep an existing citation if the order later goes back to pending, is rejected
or is cancelled; you can also remove it. The page links to the order and shows
its current state. Orders cited by production cannot be deleted.

The controlled conditions link exact approved or in-force document revisions that
you may read, equipment currently fit and active people. You can replace or empty
each set while the order is planned or in progress. Saved links are kept if the
revision stops being in force, or the fitness or activity changes; the page shows
the current fitness and hides the data of restricted revisions.
Whether 8.5.1 and 8.5.2 apply is read from the approved scope, without changing
it.

Every role reads; administrators and auditors create, edit, start and finish
orders. From the web only: **planificada → en curso → terminada** (planned → in
progress → finished), or **planificada/en curso → cancelada** (cancelled) with a
mandatory reason. Finished and cancelled orders allow no changes to the order.
Only an administrator can delete a planned order without records, including its
links; its audited snapshot remains.

**Finishing an order never amounts to releasing the product.** «Terminada» means
work finished, NOT authorization to deliver. Release (8.6) is independent and has
a record with independent authorization. You need no records to finish an order.
Activities after delivery are recorded in **Posventa** (after-sales, 8.5.5).

### Post-delivery activities (8.5.5)

In **Posventa** (`/produccion/posventa/`), record the obligation or description,
the type (warranty, maintenance, technical assistance, withdrawal/recycling,
supplementary service or other), the responsible person, active when chosen, and
a mandatory planned date. You may give the origin of the requirement (legal,
contractual, customer feedback…) and cite a customer, complaint, NC and several
existing orders. New links require orders that are not cancelled; existing ones
are kept. To empty them, choose «Sin órdenes» (no orders); combining it with an
order is refused. Deactivated responsible people already cited are kept.

Every role reads; administrators and auditors create and edit pending ones. On
the web only, **Registrar realización** (record completion) requires a date not
in the future, a result and textual evidence or a reference (not a file);
**Anular actividad** (annul activity) requires a date not in the future and a
reason. Completed and annulled ones are read-only. Only a web administrator
deletes pending ones without linked orders.
Citations are protected against deletion. Filter by state, type, customer,
responsible person or **Vencidas** (overdue): pending with a planned date before
today; due today does not count.
MCP reads the whole history and creates and edits pending ones, but does not
complete, annul or delete.
**No activity changes the orders or releases product (8.6).**

### Customer and provider property (8.5.3)

In **Propiedad de terceros** (third-party property, `/produccion/propiedad/`),
filter by owner type, state, customer or provider. To receive property, choose
**exactly one owner** (customer or provider) and give the identification,
description, date of receipt not in the future, active responsible person,
location and condition on receipt. Reference or serial number and orders are
optional; new links require orders that are not cancelled.
Existing links are kept even if the person is deactivated or the order
cancelled. To empty the orders, select «Sin órdenes».

Every role reads; administrators and auditors record and edit custody.
From the page, **Registrar devolución o baja** (record return or disposal)
requires a date not in the future and a note. Returned and disposed items are
read-only, but still accept incidents.
Each incident is immutable: date not in the future, type (loss, damage, unfit for
use or other), description and **mandatory notification to the owner**, with a
date on or after the incident and not in the future, and the means or reference.
Pending notification is not allowed. You may cite an existing complaint and/or
NC; none are created automatically. Only a web administrator deletes property in
custody with no incidents or orders. Citations are preserved by delete
restrictions. MCP does not return, dispose of or delete.
**No operation releases the product (8.6).**

### Production changes (8.5.6)

From **Cambios de producción** (production changes, `/produccion/cambios/`), read
the history by state or order. Each order page lists the changes that affect it.
Administrators and auditors propose and edit **proposed** changes: reason,
description, actions and at least one order that is not cancelled (finished ones
too). You may cite an authorized design change and/or a change to the QMS in any
state. Fill in the **Revisión de los resultados** (review of the results) before
authorizing.

Only an administrator on the web, with a linked person different from **all** the
responsible people of the affected orders, can **Autorizar cambio** (authorize
change) or **Rechazar cambio** (reject change). Rejecting requires a reason.
Authorized and rejected changes are immutable; no change is deleted, not even a
proposed one: reject it.
The orders, cited changes and authorizing person are protected against deletion.
The record keeps the authorization, but **does not block order transitions or
release the product**. MCP only creates, reads, lists and updates proposals.

### Execution, control and preservation

On the order's page, **Registros de ejecución y control** (execution and control
records) and **Preservación** (preservation) show the history by date and
identifier, most recent first. Every role reads; administrators and auditors add
records. They are never edited or deleted: if you need to correct evidence,
record another one with a reference to the earlier one.

- Execution/control: in progress only. Choose inspection/control, measurement,
  verification of conditions or other; give a date not in the future, an active
  person, a description, a result (conforming/nonconforming) and textual
  evidence or a reference (not a file). If it is nonconforming, link an existing
  NC or state the actions; no NC is opened automatically.
- Optional equipment: it must be fit on the date of the record. The last check of
  that date or earlier is used; if there are several, the one with the highest
  identifier. The expiry date is inclusive. The current retirement is honoured,
  since there is no dated retirement history.
- Preservation: in progress or finished, so that later storage is documented too.
  Give a date not in the future, an active person, the condition/description, the
  result and the aspect: identification, handling (including contamination
  control), packaging, storage, transport (including transmission), protection
  or other. You may link an existing NC.
- Cancelled orders accept no records. Cited people, equipment and NCs are kept:
  you cannot delete them while they are still referenced. Citations do not change
  when a person is deactivated or equipment stops being fit.

## Release

In **Liberación** (release, `/liberacion/`), every role reads the register and
filters by state, order, customer of the order or **Con concesión** (with
concession; also **Sin concesión**, without concession).
Unknown filter values are ignored. Administrators and auditors create a
**draft** on exactly one finished order; it cannot change order.
Customer, batch and traceability are inherited. There can be only one release
that is not rejected per order. Notes are optional and the order's page links its
releases.

Add verifications with **Criterio** (criterion), **Resultado** (result:
conforming/nonconforming), textual **Evidencia o referencia** (evidence or
reference), **Persona**, active when chosen, and **Fecha** (date) not in the
future (dates before the order are accepted). While it is a draft,
administrators and auditors can edit and delete verifications; an already cited
person is kept if later deactivated. Only a web administrator deletes the draft
together with its verifications; every write leaves an audit entry and citations
are protected.
A decided release and its verifications are immutable and are never deleted.

### Authorizing or rejecting

Only a **web administrator**, with an **active linked person different from the
responsible person of the order**, can decide from the page of a draft. The
person, the user and the current date are kept, and you cannot change them.
Authorization requires at least one verification and all of them **conforming**,
unless there is a concession.
An order that is no longer finished cannot be authorized.

To authorize **Con concesión**, tick the box and give a reason and the active
person who approves it. This may be the same person who decides the release: they
are the relevant authority. You can record a concession even if all the
verifications are conforming. The customer's approval is optional, but you must
give the **date (not in the future) and the means or reference together**, or
leave both empty. Concession data is not accepted unless you tick the box.

To **reject**, give the reason. The release is kept and you can create another on
the same order. Neither an authorization nor a rejection can be edited, deleted
or decided again; nor can their verifications. The release page and the order
page show the decision, who took it, the concession and the customer's approval.
Cited people and the user of the decision are protected against deletion; you can
deactivate a person without losing traceability.

**Having a draft or verifications does not authorize delivery. No decision
changes the order.** MCP creates, reads, lists and edits drafts; for
verifications it only creates, reads and lists, and never edits, deletes or
decides.

## Infrastructure and maintenance

In **Apoyo → Infraestructura** (infrastructure, `/infraestructura/`), record the
resources that support the processes (7.1.3): unique code, name and type
(**Edificio** building, **Equipo de proceso** process equipment,
**Hardware/software**, **Transporte** transport or **TIC** ICT), location,
responsible person and supported processes. The responsible person is optional
and must be active when chosen; the historical link is kept if they are later
deactivated. The process selection replaces the previous set; it does not change
the resources text of the process.

Give a maintenance frequency in free text and an explicit next date. The list
filters by code, type, state, maintenance (**Vencidos** overdue or **No
vencidos** not overdue) and process; it ignores unknown selector values. An
element that is not retired shows **Vencido** (overdue) from the day after its
next date, without sending notifications; the dashboard counts them on the
**Infraestructura** card.

On the element's page, press **Registrar mantenimiento** (record maintenance):

1. Give the date (not in the future nor before the last maintenance), the type
   **Preventivo** (preventive) or **Correctivo** (corrective), the result and who
   performed it.
2. Add mandatory evidence or a reference, such as the work report; no files are
   attached. **No conforme** (nonconforming) requires explaining the actions
   taken, even when a nonconformity is cited.
3. If appropriate, manually choose an **existing nonconformity**. It is optional:
   recording maintenance creates no nonconformity automatically.
4. Give the new next date, later than the intervention. It is kept in the history
   and updates the element in the same transaction, with an audit entry for both
   records; it is never calculated from the frequency.

The history is immutable on the web and in MCP: an error is corrected with a new
intervention, without editing or deleting the earlier one. Several on the same
day are accepted, ordered by identifier. A **retirement** prevents new
maintenance and keeps the history. Every role reads; Administrador and Auditor
maintain and record. Only Administrador can delete elements without history; with
history, retire them. Cited people and nonconformities are protected against
deletion. The organization remains responsible for carrying out the maintenance
and keeping the evidence. The environment for the operation of processes is
recorded separately, in the next section (7.1.4).

## Process environment

In **Apoyo → Ambiente de los procesos** (process environment, `/ambiente/`), keep
the conditions needed to operate each process (7.1.4). Every role reads;
Administrador and Auditor create, edit, retire and record checks.

1. Press **Nueva condición** (new condition). Choose exactly one **Proceso**
   (process) and one **Factor**: **Físico** (physical), **Social** or
   **Psicológico** (psychological).
2. Give the **Descripción** (description), **Criterio de aceptación** (acceptance
   criterion), **Frecuencia de comprobación** (check frequency) in free text and
   **Próxima comprobación** (next check), all mandatory. The **Responsable**
   (responsible person) is optional and must be active when chosen; the link is
   kept if they are later deactivated.
3. From the condition's page, press **Registrar comprobación** (record check) and
   give a date that is not in the future nor before the last one recorded, the
   result **Conforme** (conforming) or **No conforme** (nonconforming), who
   performed it and mandatory textual evidence or a reference (not a file).
   **No conforme** requires explaining the actions taken. No NC is cited.
4. Give the **Nueva próxima fecha** (new next date), mandatory and later than the
   check. It is kept in the history and updates the condition in the same audited
   transaction. It is never calculated from the frequency.

The list filters by process, factor, state and due date; it ignores unknown
selectors. **Vencida** (overdue) means not retired with a next date before today:
the date is valid for the whole of that day. No notifications are sent. The
process page shows its conditions with links; it does not change its resources
text.

The history is immutable on the web and in MCP: it is not edited or deleted. To
correct it, record another check; several on the same day are accepted, in the
order recorded. A **Retirada** (retired) condition keeps its history and accepts
no new checks. Only a web Administrador deletes conditions without history; with
history, retire them. Cited processes and people cannot be deleted, even after
retirement. The organization decides whether the criteria are sufficient, carries
out the checks and keeps the evidence; recording conditions does not prove that
they have been checked.

## Operational controls

In **Operación → Controles operacionales** (operational controls,
`/controles/`), keep the control plan of each process (8.1). Every role reads;
Administrador and Auditor create, edit, retire and record executions. You can
also open the controls from the process page, or press **Nuevo control** (new
control) there.

1. Choose exactly one **Proceso** (process) and give **Qué se controla** (what is
   controlled), the **Criterio de aceptación del control** (acceptance criterion
   of the control), the free-text **Frecuencia** (frequency), the **Registro
   esperado** (expected record) in text and the **Próxima fecha** (next date),
   all mandatory. **Responsable** (responsible person) is optional and must be an
   active person when chosen; the link is kept if they are later deactivated. The
   form shows the existing criteria of the processes as read-only reference; the
   control's page shows those of the chosen process. The criteria and fields of
   the process are not changed.
2. From the control's page, press **Registrar ejecución** (record execution).
   Give a date that is not in the future nor before the last execution, the
   result **Conforme** (conforming) or **No conforme** (nonconforming), who
   performed it and mandatory textual evidence or a reference (not a file).
   **No conforme** requires explaining the actions taken. You may cite an
   **existing nonconformity**, chosen manually; an NC is never created
   automatically and the citation does not change the NC.
3. Give the **Nueva próxima fecha** (new next date), mandatory and later than the
   execution. It is kept in the history and updates and audits the control in the
   same transaction. It is not calculated from the frequency.

The list filters by process, state and due date; it ignores unknown selectors.
**Vencido** (overdue) means not retired with a next date before today: the date
is valid for the whole of that day. No notifications are sent.

The history is immutable on the web and in MCP: it is not edited or deleted. To
correct it, record another execution; several on the same day are accepted, in
the order recorded. A **Retirado** (retired) control keeps its history and
accepts no new executions. Only a web Administrador deletes controls without
history; with history, retire them. Cited processes, responsible people and NCs
cannot be deleted, even after retirement. The organization defines sufficient
criteria, carries out the controls and keeps the evidence; a plan with no
executions does not demonstrate that it is met.

## Measuring equipment and calibrations

In **Apoyo → Equipos y calibraciones** (measuring equipment and calibrations,
`/equipos/`), record the equipment's unique code, name, serial number, location,
intended use and responsible person.
To meet 7.1.5, its page also describes **Identificación del estado de
calibración** (how the calibration status is identified: which label the
equipment carries and where it is placed) and **Medidas de protección**
(protection measures: storage, handling, seals against adjustment, damage or
deterioration). Both fields are optional and are edited where the rest of the
record is; if they are empty, the page shows «Sin registrar» (not recorded).
Every role reads; Administrador and Auditor record and modify; only
Administrador deletes equipment that has no checks yet.

The list shows each equipment's state (**Apto** fit, **No apto · fuera de
servicio** unfit and out of service, **Vencido** overdue, **Sin comprobar** never
checked or **Retirado** retired) and filters by code and by state. The dashboard
card **Equipos de seguimiento y medición** counts the equipment in use that is
overdue, unfit or never checked.

On the equipment's page, press **Registrar comprobación** (record check):

1. Give the date (not in the future), the type **Calibración** (calibration) or
   **Verificación** (verification), the result and the person or laboratory that
   performs it.
2. Describe the standard or the traceability reference and, if there is one, the
   certificate reference (text). Optionally, select the **Certificado PDF** (PDF
   certificate) before saving: PDF only, validated by content, at most **20 MB**.
   You can also record without a file.
3. If it is **Apto** (fit), give the next date, later than the check. The
   equipment stays fit for the whole of that day; the day after it shows as
   overdue.
4. If it is **No apto** (unfit), leave the next date empty and explain the
   validity of earlier measurements and the actions on the affected outputs. The
   equipment becomes **No apto · fuera de servicio** automatically.
5. Answer **Etiqueta de estado actualizada** (status label updated) and
   **Protección intacta** (protection intact) with **Sí** (yes) or **No**; both
   are required on every new check. If either answer is **No**, the
   **Observación** (observation) is required: say what happened and what was
   done. The answers do not change the result, the next date, the impact
   evaluation, the cited standard or the certificate rules.

Checks recorded before these answers existed keep the three values empty and show
«No registrado» (not recorded); nothing is filled in afterwards. As the history
is not edited, a wrong answer is corrected with a new check.

To recover it, record a new fit check, with its evidence and next date. If, after
a failure, you resubmit a fit check identical to one already recorded, it is
refused and the equipment stays unfit; to recover it, record a new one with
another reference or certificate. The history is not edited or deleted. Checks
earlier than the last one recorded are not accepted; if there are several on the
same day, the last one recorded prevails. Wrong data is corrected with another
check, not by rewriting evidence. A fit check does not lift a manual
**retirement**.

**Equipo patrón (opcional)** (reference equipment, optional) lets you cite another
piece of equipment from the register; leave **Sin equipo patrón** (no reference
equipment) if an external laboratory or another reference was used. The selector
offers all equipment except the one being checked. On saving, the reference
equipment must exist, not be retired and have **Apto** as the result of its last
check on that date or earlier; in ties, the last one recorded is used. A later fit
check does not validate an earlier date. This rule uses the historical result,
not the reference equipment's next check date.

The citation is immutable and the check links to the reference equipment's page.
On that page, **Utilizado como patrón en** (used as a standard in) links the 20
most recent checks that cite it (by date and, in a tie, by record), also after it
is retired; if there are more, it says how many there are in total. Retirement
keeps the historical chain; it does not allow new citations. Equipment with checks
is not deleted: retire it.
The textual traceability reference and the records without reference equipment
work as before.

The PDF is immutable together with the check: it cannot be added later, replaced
or deleted. In the history, **Descargar certificado** (download certificate) shows
its name, size and SHA-256; every role with permission to read equipment can
download it after signing in. The download is an attachment, never a preview.
Validating the format does not vouch for the content or for metrological
conformity.

For administrators of the server: certificates are stored outside `static/`, in
`equipment-certificates/` inside `DOCUMENT_STORAGE_DIR` (by default,
`instance/documents/`). Include that subdirectory in backups together with the
database. `DOCUMENT_MAX_BYTES` limits each file: for certificates the lower of
that setting and 20 MB applies. If the check is refused, it is rolled back and the
file just uploaded is deleted. If the database commit fails, the outcome is
uncertain: the commit may have completed even though its reply was lost, and then
the check is saved. That is why the file is kept and noted in the log; check the
equipment's history before recording it again; `flask cleanup-document-files`
later deletes unreferenced certificates more than an hour old. If the migration is
reverted, the files remain on disk, although their metadata in the database is
lost.

Equipment without checks shows **Sin comprobar**. The state serves the document
control of the QMS: it does not physically block the instrument or certify its
calibration. The organization remains responsible for its standards,
certificates, physical identification, custody and use.

## Knowledge and lessons

In **Apoyo → Conocimientos y lecciones** (knowledge and lessons,
`/conocimientos/`), keep the organization's know-how and the lessons learned in a
single register. Every role reads. Administrador and Auditor create, edit and
retire; only Administrador can delete items that nothing cites. MCP never
deletes.

1. Press **Nuevo conocimiento** (new knowledge) and choose **Conocimiento de la
   organización** (organizational knowledge) or **Lección aprendida** (lesson
   learned) under **Tipo** (type).
2. Write a mandatory **Título** (title) and **Resumen** (summary). The summary
   holds the content of the knowledge, not just a reference. **Origen** (source)
   is optional free text: an external source, an experience or a reference.
3. Choose an active **Responsable** (responsible person). If they are later
   deactivated, they stay listed and you can edit the rest of the data; to change
   them, choose another active person. A person responsible for an item cannot be
   deleted.
4. If you want to review it periodically, give the **Próxima revisión** (next
   review). The date stays valid during that day; the next day it shows
   **Revisión vencida** (review overdue). Without a date nothing falls due. Edit
   the date when you record the review.
5. When it stops being used, edit it and mark it **Retirado** (retired) instead
   of deleting it. Its page stays readable and it never shows as overdue for
   review.

The list hides retired items when you open it. Use **Tipo**, **Revisión**
(review) and **Estado** (state) to filter; **Retirados** shows retired items only
and **Todos** (all), both states.
Changes are kept in the audit log; saving without changes creates no extra entry.

### Links to preserve and pass on knowledge

In the form you can select several existing records:

- **Procesos afectados** (affected processes): the processes where the knowledge
  applies.
- **Documentos donde se recoge** (documents that record it): the controlled
  documents that explain it. Only documents in use are accepted for a new link
  (not withdrawn; they are not required to have a published revision yet).
- **Personas expertas** (experts): active people who hold it, besides the
  responsible person. You may also include the responsible person if they are one
  of the experts.
- **Formación para transmitirlo** (training to pass it on): **Capacitaciones**
  (training) sessions.
- **Requisitos de competencia** (competence requirements): what the roles need to
  know or demonstrate.

Hold Ctrl (Cmd on macOS) to select or remove several options. Saving replaces the
selection of each group; leaving it empty removes those links. A person already
linked is kept even if later deactivated, and a document already linked is kept
even if withdrawn. The form marks them.
A new choice of a deactivated person or a withdrawn document is refused.

To record which record a lesson comes from, choose **at most one** of **Origen: no
conformidad** (nonconformity), **Origen: hallazgo de auditoría** (audit
finding), **Origen: mejora** (improvement) and **Origen: acción de revisión por
la dirección** (management review action). Leave the others empty.
To change the type of source, empty the previous one in the same save.
This optional link is also accepted on **organizational knowledge**; it is not
lost if you change its classification. **Origen** remains independent free text.
It is recorded by hand and nothing is created automatically.

The page shows the links and lets you open the cited records. Training opens its
PDF; a requirement opens the list of requirements of its role. A link grants no
extra permissions: a restricted source or a document you cannot see does not
reveal its data. Cited records are not changed by linking them.

Changes to the selections are audited on the knowledge item itself. Retiring it
keeps all the links and still protects the cited records against deletion; to
delete one of them, remove the link first. Cited experts cannot be deleted
either: deactivate them. Deleting a knowledge item with no incoming citations
removes its own links, not the records they point to.

## Communication plan

In **Apoyo → Plan de comunicación** (communication plan, `/comunicaciones/`),
plan the communications of clause 7.4. **The plan does not prove that the
communication took place. The application sends nothing.** Record each
communication made separately, with its date and evidence.

Every role reads. Administrador and Auditor create, edit and retire; only
Administrador deletes entries that nothing cites. MCP never deletes.

1. Press **Nueva comunicación planificada** (new planned communication) and write
   the **Asunto** (subject, up to 200 characters) and **Contenido o propósito**
   (content or purpose), both mandatory.
2. Choose the **Ámbito** (scope): **Interna** (internal), **Externa** (external)
   or **Ambas** (both). Select existing **Partes interesadas destinatarias**
   (recipient interested parties), **Clientes destinatarios** (recipient
   customers), **Proveedores destinatarios** (recipient providers) or **Personas
   destinatarias** (recipient people) and, if you wish, add a free-text
   **Descripción de destinatarios** (description of recipients). At least one
   link or a description is mandatory: **Indica al menos un destinatario o una
   descripción de destinatarios.** You can combine all the groups.
3. Choose the **Canal** (channel): **correo** (e-mail), **reunión** (meeting),
   **teléfono** (telephone), **tablón o intranet** (notice board or intranet),
   **web** or **otro** (other). **Detalle del canal** (channel detail) is
   optional text.
4. Choose **Quién comunica** (who communicates): an active person, mandatory.
   Write the **Frecuencia o desencadenante** (frequency or trigger) and the
   **Próxima fecha** (next date), both mandatory. The date is valid for the whole
   of that day; the next day it shows **Vencida** (overdue). It is not
   recalculated automatically and no sending is scheduled.
5. Save. The page shows all the data and links the recipients. **Editar
   comunicación planificada** (edit planned communication) changes them or marks
   it **Retirada** (retired) when it is no longer used. It stays readable and
   never appears as overdue.
   The **Plan de contingencia** (contingency plan) box marks the plan as a
   contingency one (see [Communication to customers in a contingency
   (8.2.1 e)](#communication-to-customers-in-a-contingency-821-e)).
   The page and the list show the mark.

The list hides retired entries by default. Filter by **Ámbito**, **Canal**,
**Vencimiento** (due date), **Estado** (state) and **Plan de contingencia**
(**Todos** all, **Solo planes de contingencia** contingency plans only or **Sin
marca de contingencia** without the contingency mark); press **Filtrar**
(filter). **Retiradas** shows only those entries and **Todas** (all), both
states. The selection is kept when you change page.

Hold Ctrl (Cmd on macOS) to select or remove several options. Saving replaces
each selected group; emptying it removes those links, as long as another
recipient or a description remains. New links require active people and
providers that are not blocked. People already chosen, including the one who
communicates, are kept even if deactivated; providers already linked are kept
even if blocked. Customers and interested parties have no active state.

Cited recipients and the person who communicates cannot be deleted, also after
the plan is retired. People are deactivated; to remove another record, delete its
links first. The selections are audited with the plan; saving without changes
adds no audit entry and a refusal changes nothing.

### Recording a communication made

On the page of an entry in use, Administrador and Auditor can press **Registrar
comunicación** (record communication):

1. Give the **Fecha de comunicación** (communication date), mandatory and never
   in the future. To keep the order of the history, a date before the last
   communication recorded for that entry is not accepted; the same day is.
2. Choose **Quién comunicó** (who communicated), an active person. The form
   suggests the person of the plan; if they have been deactivated, choose another
   active one. Give the **Canal utilizado** (channel used) and, if you wish, its
   detail and the actual **Destinatarios de la comunicación** (recipients of the
   communication). The channel, detail and recipients start with those of the
   plan, but you can change them. You can add free text and select **Partes
   interesadas que recibieron la comunicación** (interested parties that received
   the communication) from the 4.2 register; these actual selections are not
   copied from the plan.
3. If you wish, add a **Resumen de lo comunicado** (summary of what was
   communicated). You must write the **Evidencia o referencia** (evidence or
   reference): for example, the minutes, the e-mail reference or the attendance
   list. It is text, not a file upload.
4. You must choose the **Nueva próxima fecha** (new next date), later than the
   communication date. It starts empty: it is not calculated from the frequency
   or copied from the previous one. On saving, it is applied to the plan in the
   same transaction, and both the change to the plan and the new record are
   audited.

The **Historial de comunicaciones** (communication history) on the page shows the
most recent dates first; in ties, the one recorded last. It keeps the actual
channel and recipients, the summary, the evidence and the next date chosen at the
time.
Records **are not changed or deleted**, neither from the web nor from MCP: to
correct one, record another communication explaining the correction.

**Registro de comunicaciones** (communications log, `/comunicaciones/registro`),
reachable from the plan or its page, lets every role filter by **Entrada del
plan** (plan entry), **Quién comunicó**, **Desde** (from) and **Hasta** (to),
both dates inclusive. It includes the history of retired entries and deactivated
people. The selections are kept when you change page.

A retired entry keeps its history but accepts no new records. An entry with
communications made cannot be deleted: retire it. The person who communicated is
protected against deletion even if they no longer appear in the plan or the entry
is retired; you can deactivate them.
A refusal changes neither the plan nor the log nor the audit trail.

### Disseminating the quality policy

1. Create or reuse a communication plan with scope **Externa**, with the subject
   **política de la calidad** (quality policy), recipients from the 4.2 register
   and the intended channel.
2. After communicating, press **Registrar comunicación**. Select the **Revisión
   de la política difundida (opcional)** (revision of the policy disseminated,
   optional) and the **Partes interesadas que recibieron la comunicación**, as
   well as the date, channel, evidence and new next date. Select the actual
   recipients even if they differ from the plan.
3. Save and check the **Comunicación registrada** (recorded communication) link
   from the history. The page of the policy document lists the disseminations of
   all its revisions, next to its public publication state; the page of each
   interested party shows only the disseminations that name it as an actual
   recipient. All three pages link the record, the policy and the interested
   parties.

The citation must be of category `POLITICA_CALIDAD` and have been in force on the
date communicated: `effective_from ≤ date < obsolete_from` (no upper limit if it
has not become obsolete). The date it came into force is included; the date it
became obsolete is excluded, also when the document is withdrawn. Drafts,
revisions in review or approved but not published, other categories and revisions
without an effective date are not accepted. Being the current revision does not
allow citing it before it came into force. A revision already obsolete can be
cited for a historical communication within its period of validity, respecting
the chronological order of the 7.4 log.

Both fields are optional for other communications. The selections are audited and
immutable once the record is created: they are not edited or deleted. Cited
interested parties and revisions are protected against deletion; a cited policy
cannot change category. Publishing the policy does not by itself record or carry
out a dissemination, and a dissemination does not by itself prove understanding:
the organization communicates and keeps the evidence.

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
| Your own API tokens (on **Mi perfil**) | Read and revoke | Read and revoke | Read and revoke |
| Audit log | Read, including the entries of API tokens and of the settings | Read, except the entries of API tokens and of the settings | No access |
| Settings (company data, logo and mail server) | Read, edit and send a test e-mail | No access | No access |
| People | Read, create, edit, delete | Read, create, edit | Read |
| Process environment | Read, create, edit, retire; delete without history; record immutable checks | Read, create, edit, retire and record immutable checks | Read |
| Infrastructure and maintenance | Read, create, edit, retire; delete without history; record immutable maintenance | Read, create, edit, retire and record immutable maintenance | Read |
| Measuring equipment and calibrations | Read, create, edit, retire; delete without checks; record immutable checks | Read, create, edit, retire and record immutable checks | Read |
| Knowledge and lessons | Read, create, edit, retire; delete if nothing cites it | Read, create, edit, retire | Read |
| Competence (requirements, records, matrix) | Read, create, edit, delete | Read, create, edit | Read |
| Training | Read, create, edit, delete | Read, create, edit | Read, create, edit |
| Read confirmations | Read and create; annul document ones with a reason, web only; edit and delete objective ones | Read and create; edit objective ones | Read and create; edit objective ones |
| Awareness | Read, create, edit and close; delete drafts | Read, create, edit and close | Read, create, edit and close |
| Communication plan | Read, create, edit, retire, delete if not cited | Read, create, edit, retire | Read |
| Communications log | Read and record; never edit or delete | Read and record; never edit or delete | Read |
| Nonconformities | Read, create, edit, delete; cancel, close, reopen | Read, create, edit; cancel, close | Read, create, edit |
| Corrective actions | Read, create, edit, delete; verify | Read, create, edit; verify | Read, create, edit |
| Documents | Read every revision, create, edit, submit, reject, publish, attach files; approve, withdraw, record the disposition, turn public publication and the read confirmation requirement on or off | Read every revision, create, edit, submit, reject, publish, attach files | Read the revision in force |
| Context issues | Read, create, edit, delete | Read, create, edit | Read |
| QMS scope | Read; create, edit and delete drafts; approve | Read; create, edit and delete drafts | Read |
| Leadership (top management evidence) | Read; record immutable evidence; annul it with a reason, web only | Read; record immutable evidence | Read |
| Audit programmes, audits and findings | Read, create, edit, delete; approve programmes | Read, create, edit | No access |
| Risks, opportunities and their actions | Read, create, edit, delete; evaluate the actions' effectiveness | Read, create, edit; evaluate the actions' effectiveness | Read |
| Quality objectives and measurements | Read, create, edit, change state, delete | Read, create, edit, change state | Read |
| Changes to the QMS and their tasks | Read, create, edit, delete; approve, cancel, record the implementation, review the effectiveness | Read, create, edit; record the implementation, review the effectiveness | Read |
| Design and development | Read and maintain projects, stages, inputs, draft outputs and plans; record evidence, propose and apply changes; approve outputs, authorize/reject changes and complete as a person other than the responsible one; plan, start, cancel; delete empty draft projects, pending stages not cited, inputs and first draft versions of outputs | Read and maintain; record evidence, propose and apply changes; plan, start, cancel; delete pending stages not cited, inputs and first draft versions of outputs; no approvals | Read |
| Operational controls | Read, create, edit, retire; delete without history; record immutable executions | Read, create, edit, retire and record immutable executions | Read |
| Production and service | Read; create, edit, start, finish and cancel orders; maintain post-delivery activities and third-party property; add execution, preservation and incident records; propose and edit changes; authorize or reject changes as a person other than the responsible ones; delete planned orders without records or changes, pending post-delivery activities without orders and property in custody without orders or incidents | Read; create, edit, start, finish and cancel orders; maintain post-delivery activities and third-party property; add execution, preservation and incident records; propose and edit changes | Read |
| Release | Read; create and edit drafts; add, edit and delete their verifications; authorize or reject as a person other than the responsible person of the order; delete drafts | Read; create and edit drafts; add, edit and delete their verifications | Read |
| External providers and their evaluations | Read, create, edit, delete; approve, condition, block | Read, create, edit | Read |
| Management reviews and their actions | Read, create, edit, delete; hold, close | Read, create, edit | No access |
| Customers | Read, create, edit, delete | Read, create, edit | Read |
| Orders and contracts | Read and maintain drafts; review, cancel and delete single drafts from the web | Read and maintain drafts | Read |
| Complaints | Read, create, edit; respond, close, cancel and reopen | Read, create, edit; respond, close and cancel | Read, create, edit; respond, close and cancel |
| Satisfaction targets | Read, create, edit and retire; never delete | Read, create, edit and retire | Read, create, edit and retire |
| Satisfaction analysis | Read | Read | Read |
| Improvements, customer satisfaction, interested parties | Read, create, edit, delete | Read, create, edit | Read, create, edit |
| Processes, roles, training resources | Read, create, edit, delete | Read, create, edit | Read |
| Audit indicators (legacy history) | Read, delete | Read | Read |

- Nobody deletes users or documents: users are deactivated and documents are
  withdrawn, so the history stays complete.
- API tokens are not issued from the web. They are issued, all of them listed
  and any of them revoked from the server's command line, which asks for no
  application account: whoever has access to the server acts as an
  administrator. Deactivating a user also revokes their active tokens.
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
  cancelling changes to the QMS, responding, closing, cancelling and reopening
  complaints, and the PDFs are done in the web interface only.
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
  the [Settings](#settings) are visible to the Administrator only.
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
  acreditadas** (demonstrated competence), their **Confirmaciones de lectura**
  (read confirmations) and their **Sensibilización · 7.3** (awareness) status
  and history.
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

**No conformidades** (`/no_conformidades/`, ISO 9001:2026 clauses 8.7 and 10.2)
records what went wrong, the treatment of the nonconforming output, how it was contained, its root cause, the corrective actions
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
- **Proceso** (process): optional; links to the affected process. Its page shows
  the nonconformities that cite it and the process list counts them;
- **Riesgos actualizados a raíz de ella** (risks updated because of it),
  **Oportunidades actualizadas a raíz de ella** (opportunities updated because of
  it) and **No conformidades similares** (similar nonconformities): optional; see
  [Nonconformity links (10.2)](#nonconformity-links-102), below;
- **Tratamiento de la salida no conforme** (treatment of the nonconforming
  output): optional; **Corrección** (correction), **Separación** (segregation),
  **Devolución** (return), **Concesión** (concession), **Reproceso** (rework) or
  **Desecho** (scrap);
- **Concesión autorizada por** (concession authorized by, a person) and **Fecha
  de la concesión** (concession date): both required only when the treatment is
  **Concesión**. With another treatment, or without one, both must be empty; to
  change away from **Concesión**, clear them in the same save;
- **Justificación de la concesión** (justification of the concession): optional
  text;
- **Contención** (containment) and **Causa raíz** (root cause);
- **Producto o servicio afectado** (product or service affected, up to 200
  characters) and **Lote o partida** (lot or batch, up to 100): optional;
- **Cantidad afectada** (quantity affected): optional; a number greater than
  zero with up to three decimals (comma or point).

The old free-text **Acción Correctiva** field can no longer be written or
edited: corrective actions are recorded as actions, below. When a
nonconformity keeps text from earlier versions, its page and PDF show it
read-only as **Acción correctiva (texto heredado)**.

The page and PDF also show the treatment, the process, the concession details,
and the product or service, the lot and the quantity affected. The treatment
does not replace corrective actions or change the closing rules.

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
verifier and evidence). It also includes the cited risks, opportunities and
similar nonconformities, those that cite it as similar and the QMS changes that
originate from it.

## Read confirmations

**Confirmaciones de lectura** (read confirmations, `/confirmaciones/`), under
**Apoyo**, keeps evidence of reading for clauses 5.1, 5.2 and 7.3. Every role
reads and creates them, for themselves or for another person. **Documento**
(document) confirmations are immutable, old ones included: they are not edited or
deleted. **Objetivos de calidad** (quality objectives) confirmations can still be
edited by every role, and only an administrator deletes them, on the web. Every
change keeps authorship and audit history.

1. Press **+ Nueva confirmación** (new confirmation) and choose the **Persona**
   (person), active when selected.
2. Choose the **Tipo** (type): **Documento** requires the **Revisión del
   documento** (document revision) currently in force, of any category and of a
   document in use. Drafts, revisions in review, approved but unpublished ones,
   obsolete ones and withdrawn documents are refused. You cannot confirm the same
   revision twice for the same person while a confirmation that is not annulled
   exists. **Objetivos de calidad** requires the revision to be left empty. No
   list of objectives is frozen: you can explain what was communicated in
   **Notas** (notes).
3. Give the **Fecha de confirmación** (confirmation date; today by default, never
   in the future) and optional **Notas**; press **Crear** (create).

The list filters by person, type and revision; it shows the most recent dates
first and, in ties, the entry recorded last. Unknown values do not filter. The
confirmation's page offers **Editar** (edit) and, for administrators,
**Eliminar** (delete) for objectives only. A cited person cannot be deleted; the
RESTRICT foreign keys also keep the cited revision.

To correct a document confirmation, an Administrador on the web presses
**Anular** (annul) and gives the mandatory **Motivo de anulación** (reason for
annulment). The annulment is not changed or repeated: the original and the reason
stay visible as **Anulada** (annulled). It does not count towards the status and
allows another correct confirmation to be recorded.
MCP creates and reads confirmations, but never annuls.

### Documents that require confirmation and status per person

On the page of any document, a web Administrador presses **Requerir confirmación
de lectura** (require read confirmation) or **Desactivar requisito de lectura**
(turn off the reading requirement). The mark starts cleared, also for existing
documents. It is an explicit and audited action; it does not change the content
or publish a revision, and it is not available through MCP.

Each person's page shows **Estado de lectura de documentos requeridos** (reading
status of required documents): **Confirmada** (confirmed) if they have a
confirmation that is not annulled for the revision in force, and **Pendiente**
(pending) if not. A new revision in force requires confirming again without
losing the earlier history. Only documents visible to the person reading are
listed; without a revision in force it says **Sin revisión vigente** (no revision
in force), never the draft.
**Historial de confirmaciones** (confirmation history) also keeps annulled and
old ones, even if the person is later deactivated. The document page shows the
**Lecturas de la revisión vigente** (readings of the revision in force), with
person, date and a link to the confirmation.

A policy is recorded as a document of category **Política de Calidad**.
Historical rows keep their revisions and possible duplicates unaltered; the rules
on being in force and uniqueness apply to new confirmations. It is not an
electronic signature or automatic proof of understanding, and it does not change
the visibility of the document text.

When PostgreSQL is upgraded, the migration adds the document categories that were
missing. Undoing it removes the confirmations, but keeps the values added to the
native enumeration so as not to put existing documents at risk.

## Awareness sessions

**Sensibilización** (awareness, `/sensibilizacion/`), under **Apoyo**, records
the sessions of clause 7.3. Every role reads, creates, edits and closes sessions
on the web; only administrators delete drafts. Every change keeps authorship and
audit, the attendees' results included.

1. Press **+ Nueva sesión** (new session), give the date and **Impartida por**
   (delivered by; an active person).
2. Tick at least one topic from the fixed list: a) the quality policy; b) the
   relevant objectives; c) contribution to the effectiveness of the QMS and the
   benefits of improved performance; d) the implications of not conforming with
   its requirements; and culture of quality and ethical behaviour (without a
   letter). Earlier sessions do not have this last topic marked.
3. Select at least one active attendee and, optionally, exact document revisions.
   Any existing revision is accepted; unlike new document read confirmations, it
   need not be in force. Their identifiers give no access to the text.
   If the session communicated the responsibilities and authorities of one or
   more roles (clause 5.3), choose them in **Roles cuyas responsabilidades y
   autoridades se comunicaron (opcional)** (roles whose responsibilities and
   authorities were communicated, optional). Like the document revisions, the
   roles can be changed and removed only while the session is a draft, and are
   fixed when it is closed; earlier sessions cite none. An unknown role is
   refused (**El campo «role_ids» no corresponde a ningún rol.**).
   Add the evidence or reference, such as minutes or an attendance list.
4. On the session's page, press **Registrar resultado** (record result) for each
   attendee: **Comprende** (understands) or **Requiere refuerzo** (needs
   reinforcement), checked by **Pregunta** (question), **Cuestionario**
   (questionnaire) or **Observación** (observation). If they need reinforcement,
   give the action that will be taken.
5. Press **Cerrar sesión** (close session). Evidence, attendees and a complete
   result for each one are required. Closing is irreversible: the session,
   attendees, results, documents and objective snapshot cannot be edited or
   deleted, not even through MCP. A session with reinforcement can be closed if
   it gives the action.

If b) was covered, closing copies the objectives whose state is **Activo**
(active) at that moment: title, identifier, target, unit and direction (greater
than or equal / less than or equal). The objectives model has no separate code.
The copy includes all objectives in the active
state, without filtering by period dates; it does not include achieved, not
achieved or cancelled ones. The snapshot is shown on the page, under **Objetivos
comunicados (foto al cierre)** (objectives communicated, snapshot at closing),
and does not change if an objective is later edited, cancelled or deleted.
Without b), it stays empty.
Existing read confirmations are not changed and do not get this snapshot.

The list filters by state and by the person who delivered the session; unknown
values are ignored. Cited people and revisions cannot be deleted, nor can cited
roles (see [Roles and responsibilities](#roles-and-responsibilities)); people
deactivated later keep their historical citations.
The session page shows its roles, or **Sin roles citados.** (no roles cited). The
record does not assess understanding automatically or keep the referenced files.

### Status per person

From the session list, press **Estado por persona** (status per person,
`/sensibilizacion/estado`). Every role reads this list of active people, sorted
by name: the last **closed** session each person attended (date and link), their
result, status and pending reason. Delivering a session without attending does
not count. The last one is the one with the most recent date; in ties, the one
with the highest identifier. Drafts do not count, even if they have results.

| Status | Reason |
|---|---|
| **Pendiente** (pending) | **Sin sesión**: they have no closed session as attendee |
| **Pendiente** | **Requiere refuerzo**: that is their result in the last closed session |
| **Pendiente** | **Antigüedad mayor que la periodicidad** (older than the period): the last closed session is before the cut-off date |
| **Al día** (up to date) | Their last closed session has the result **Comprende** and is not before the cut-off date |

If reinforcement and age coincide, **Requiere refuerzo** is shown. A new closed
session with the result **Comprende** and within the period brings the person up
to date. Filter by **Estado** (status) and **Motivo pendiente** (pending reason)
and press **Buscar** (search); both combine and unknown values are ignored.
**Limpiar** (clear) restores the list. Each person's page also shows their status
and their sessions with date, state, result and link, drafts included and
identified as such. Inactive people keep that information on their page, but do
not appear in the coverage list. Reading these screens changes no records.

**Server period:** `AWARENESS_PERIOD_MONTHS` is a positive integer, with a
default of **12**, defined in `app/config.py`. Administration can set it with the
environment variable of the same name before starting the application; it is not
changed from these screens. Both read the same setting. The cut-off date is today
in the organization's time zone minus that number of **calendar months**,
adjusted to the last day of the target month if the original day does not exist.
A session on the cut-off date is still up to date; only an earlier one is pending
for age. For example, on 30/11/2026, with 12 months, the cut-off is 30/11/2025;
with 9 months, it is 28/02/2026. On 29/02/2024, with 12 months, it is
28/02/2023. The organization decides on a suitable period, holds the sessions,
checks understanding and keeps the referenced evidence.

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
  Desempeño**, **Plan de Capacitación**, **Política de Calidad** or **Otro**;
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

### Publishing the policy for external interested parties

1. Create a document of category **Política de Calidad** and bring its approved
   revision to **Vigente** (in force) by following the revision workflow.
2. As administrator, open its page and press **Activar publicación pública**
   (turn on public publication) under **Publicación externa** (external
   publication). This action is attributed and audited; it is not available to
   auditors, operativo users or MCP.
3. Share the URL shown on the page: `/politica-calidad`. It needs no sign-in and
   does not include the internal navigation or user menu.

The public sees only the title, revision number, effective date, text and file
download link of the revision **Vigente** of the policies whose publication has
been turned on. They do not see drafts, obsolete revisions, other documents,
authors, approvers, internal notes or the audit trail. The file is exactly the
verified attachment of that revision; no new PDF is generated if there is no
attachment.

**Activar publicación pública** does not bring a draft into force: without a
revision in force no content is shown. A new revision that comes into force
automatically replaces the previous one on the public page and its previous
download link stops being available. **Desactivar publicación pública** (turn off
public publication) removes public access to the text and the file; withdrawal
also hides them. Public responses are not cached, although copies someone has
already downloaded cannot be recalled. Turn publication off before changing the
category of the document. When there are no policies available, the page shows a
neutral message, without saying whether internal policies exist.

Public availability does not by itself record to whom the policy has been
disseminated, or prove that it was understood.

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
  design project (see [Design and development](#design-and-development)); a
  party that a design project cites cannot be deleted.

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
  cannot be deleted. The page also shows its **Plan de control operacional ·
  8.1** (operational control plan) and its environment conditions. The **Cambios
  en el SGC · 6.3** card lists the existing changes that cite the process, with
  title, state and link, by most recent proposal date and, in a tie, last
  recorded, like the change register. It is read-only and respects the read
  permission for changes; it creates no new records. Without citations it shows
  **Ningún cambio en el SGC cita este proceso.** A process cited by a change
  offers no **Eliminar** button.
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
  - **No se puede eliminar un proceso afectado por cambios en el SGC.**
    (affected by QMS changes)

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

## Design and development

**Operación → Diseño y desarrollo** (design and development, `/diseno/`) records
the design projects for products and services (8.3). Every role reads;
Administrador and Auditor create and maintain projects, stages, inputs, outputs
and planned controls, and record immutable evidence of review, verification and
validation. Approved outputs are kept by version; authorized changes open new
drafts. Only an Administrador with a linked person different from the project's
responsible person approves outputs, authorizes or rejects changes and approves
the closure. These decisions are not available through MCP.

1. Press **Nuevo proyecto** (new project). Write the **Título** (title, up to 200
   characters) and **Producto o servicio que se diseña** (product or service
   being designed), both mandatory.
2. Choose an active **Responsable** (responsible person), mandatory. Add, if
   appropriate, a **Cliente** (customer), several **Procesos vinculados** (linked
   processes), **Inicio previsto** (planned start) and **Fin previsto** (planned
   end). If you give both dates, the end cannot be before the start. A saved
   responsible person is kept even if later deactivated.
   Choose also, if appropriate, several **Partes interesadas que participan**
   (interested parties that take part; those of the 4.2 register) and write
   **Participación de las partes interesadas** (how they take part): a single
   text for the whole project on how they participate (8.3.2). Both fields are
   optional and can be changed or emptied while the project is in **borrador**
   (draft), **planificado** (planned) or **en curso** (in progress); on a
   completed or cancelled project they are read-only, like the other fields. The
   project page links each cited party.
3. Tick **Crear etapas iniciales** (create initial stages) only if you want the
   editable sequence Planificación, Entradas, Diseño, Revisión, Verificación,
   Validación and Cierre (planning, inputs, design, review, verification,
   validation and closure). All start pending, with the project's responsible
   person. Without it, the project starts with no stages.
4. Save. On the project page, **Añadir etapa** (add stage) records the **Nombre**
   (name), an active **Responsable** and an optional **Fecha prevista** (planned
   date). **Editar / ordenar** (edit / reorder) changes these data and the
   **Posición** (position, from 1); a new stage without a position goes last. You
   cannot move a stage to another project.
5. To finish a stage, mark **Finalizada** (finished) and give the **Fecha de
   finalización** (completion date), mandatory only when finishing and never in
   the future. A finished stage is not edited, reordered or deleted; nor can you
   shift it by inserting, moving or deleting an earlier stage.

### Project lifecycle

| State | Action on the page | Result |
|---|---|---|
| **borrador** | **Planificar** (plan), with at least one stage | **planificado** |
| **planificado** | **Iniciar** (start) | **en curso** |
| **borrador**, **planificado** or **en curso** | **Cancelar proyecto** (cancel project), with a non-empty **Motivo de cancelación** (reason) | **cancelado** (cancelled), keeps the reason |

Administrador and Auditor perform these actions on the web only. The state is not
chosen in the form. The closure **en curso → completado** (completed) requires
the independent approval described below. A cancelled or completed project and
its stages, inputs, outputs, controls and changes are read-only, with no
reopening. Only Administrador deletes a **draft project without stages, inputs,
outputs or controls** (its interested party citations are deleted with it);
Administrador and Auditor can delete pending stages when no control cites them
and no finished stage is shifted.

The list filters by **Estado** (state), **Responsable** and **Cliente**. The list
and the page show whether 8.3 applies according to the approved scope and its
justification when it does not. **This module changes neither the scope nor its
exclusions**; creating a project does not decide whether it applies to the
organization.

### Design inputs and outputs (DD2)

The project page shows **Entradas del diseño** (design inputs, 8.3.3) and
**Salidas del diseño** (design outputs, 8.3.5). Press **Añadir entrada** (add
input) or **Añadir salida** (add output), choose the **Tipo** (type) and write the
**Texto** (text), both mandatory. Outputs also need non-empty **Criterios de
aceptación** (acceptance criteria). Each section can be filtered by type.

- Input types: **funcional o de desempeño** (functional or performance), **legal
  o reglamentario** (legal or regulatory), **conocimiento previo** (previous
  knowledge), **consecuencias de fallo** (consequences of failure), **otro**
  (other).
- Output types: **especificación** (specification), **plano o dibujo** (plan or
  drawing), **procedimiento o instrucción** (procedure or instruction),
  **prototipo o muestra** (prototype or sample), **software**, **información para
  el uso previsto** (the information that the product or service needs to be used
  as intended, 8.3.5), **otro**. **Información para el uso previsto** goes through
  versions, acceptance criteria and independent approval like the other types.
- You may choose an optional **Revisión de documento controlado** (controlled
  document revision): it must be approved or in force and you must be able to read
  it. Drafts, revisions in review, unknown ones or ones you cannot read are not
  accepted.
- The link cites that exact revision, not the document or its latest version. The
  link opens the text of that revision. If it later becomes obsolete, the link is
  kept and you can save other changes without losing it. Choose **Sin revisión**
  (no revision) to remove it. Cited revisions are protected against deletion by
  RESTRICT; document control only discards drafts, which cannot be cited here.
- Every role reads the items, but only sees links and data of the revisions they
  may read. Otherwise **Revisión vinculada** (linked revision) appears, without
  code, title or link. MCP returns only the revision identifier, like other links
  between records.
- Administrador and Auditor can edit **draft** inputs and outputs while the
  project is neither cancelled nor completed. They cannot move them to another
  project. Inputs and first draft versions can be deleted from the web; versions
  opened by a change are kept even as drafts. MCP creates and edits drafts, never
  deletes or approves. Inputs have no versions.

Cited responsible people, customers, processes and interested parties are
protected against deletion by RESTRICT foreign keys; to remove an optional link,
edit the project first. An interested party cited by a design project cannot be
deleted: **No se puede eliminar una parte interesada que citan proyectos de
diseño: quita la cita de los proyectos que aún se pueden editar; los proyectos
completados o cancelados la conservan como evidencia.** Changes to processes and
interested parties are audited with the project. Every write keeps attribution
and audit; saving without changes writes nothing and a refusal changes neither
data nor audit. MCP reads, creates and edits the ordinary fields, never
transitions or deletions.

### Design controls (DD3)

On the project page, **Controles del diseño** (design controls) separates what is
planned from the evidence. Every role reads; Administrador and Auditor plan, edit
pending plans, retire them with a justification and record controls performed.

1. Press **Planificar control** (plan control). Choose the **Tipo** (type):
   **revisión** (review), **verificación** (verification) or **validación**
   (validation). Write the **Descripción o propósito** (description or purpose)
   and choose an active **Responsable**; both are mandatory. You may add an
   **Etapa** (stage) of the same project and a **Fecha prevista**. Plans are
   maintained on **borrador**, **planificado** or **en curso** projects, while
   they are pending.
2. On a **planificado** or **en curso** project, press **Registrar control**
   (record control). Choose the type and the active responsible person, give the
   **Fecha del control** (date of the control; mandatory, never in the future),
   the **Resultado** (result) and a non-empty **Evidencia o referencia**. It is
   text, not a file upload. If the result is **conforme con observaciones**
   (conforming with observations) or **no conforme** (nonconforming), also write
   the **Acciones** (actions); with **conforme** (conforming) they are optional.
   You may link a stage and a planned control of the same project; the plan must
   be of the same type as the record.
3. You can record several controls of the same type, date or plan, also earlier
   controls recorded later. The history shows the most recent dates first; in
   ties, the one recorded last. **Records are not edited or deleted**, neither on
   the web nor through MCP. To correct one, add another record and explain the
   correction in its evidence.

**Plan resolution:** it shows **Resuelto** (resolved) if it has at least one
linked record that is **conforme** or **conforme con observaciones**, or if it is
retired with a justification. **no conforme** does not resolve it; a later
nonconforming record does not undo an earlier resolution. A record not linked to
the plan does not resolve it. Resolution is calculated, not marked by hand; it
does not approve or complete the project; closure requires an independent
approval.

To skip a pending plan, write the **Justificación de la retirada** (justification
for retiring it) and press **Retirar control planificado** (retire planned
control). An empty justification is not accepted. The plan is **Retirado**
(retired), keeps its reason and counts as resolved. Plans are not deleted: that
way every omission is justified. A resolved plan no longer changes or is
reactivated. A plan still pending with nonconforming records can be edited or
retired, but cannot change type if a record cites it.
Saving an edit form without changes creates no audit entry.

Responsible people and stages cited by plans or records cannot be deleted, not
even after the plan is retired; deactivate the people. Nor is a project with
controls deleted. Cancelled or completed projects accept no writes to controls.
Refusals are explained and change neither data nor audit.

### Approving outputs, authorizing changes and completing (8.3.5–8.3.6)

1. Under **Salidas del diseño**, review the content and acceptance criteria. As an
   independent Administrador, press **Aprobar** (approve). The person and the date
   are recorded: that version is no longer edited or deleted, not even through
   MCP.
2. To modify it, press **Proponer cambio** (propose change) under **Cambios del
   diseño** (design changes). Give a non-empty **Motivo** (reason), **Impacto**
   (impact) and **Acciones**. Select at least one **Salida afectada** (affected
   output): it must be a current approved version of the same project. You may
   leave the **Revisión** (review) pending when proposing, but it is mandatory to
   authorize. Administrador and Auditor can edit proposals on the web.
3. An Administrador other than the responsible person presses **Autorizar**
   (authorize), or writes a **Motivo del rechazo** (reason for rejection) and
   presses **Rechazar** (reject). The authorization keeps person and date. A
   decision is not changed or deleted; rejections are kept too. If the outputs
   change while a proposal is being reviewed, update its links before authorizing
   it.
4. Administrador or Auditor presses **Aplicar cambio: abrir nuevas versiones**
   (apply change: open new versions). It is a single operation for all the
   affected outputs: it copies their text, criteria and exact document citation
   into new numbered drafts. The change stays immutable and is applied only once.
   If another authorization has already opened a later version of some output,
   this application is refused as a whole; propose a new change on the current
   versions, without deleting the earlier one.
   Edit and approve the new drafts. **Historial de versiones** (version history)
   keeps earlier versions readable; numbering belongs to each original output.
5. When the project is **en curso**, look at **Completar proyecto** (complete
   project). The page shows each pending condition. To complete you need **at
   least one output**, all its current versions approved, all planned controls
   resolved, no **propuesto** (proposed) change and no **authorized change not yet
   applied**: apply each authorized change and approve its new versions before
   closing. The independent Administrador presses **Completar proyecto**: person
   and date are saved under **Aprobación final** (final approval) and the whole
   project becomes read-only, including submissions without changes. Evidence is
   never deleted.

The separation compares the person linked to the user with the responsible
person, not the name or the numeric identifier of the user. If you have no linked
person, it is refused with **Tu usuario debe tener una persona vinculada para
aprobar.** Link the user from **Personas** before approving. The forms accept no
files or extraneous fields; a refusal changes neither data nor audit.

Through MCP you can read the whole history and propose changes, but not edit
proposals, approve outputs, authorize, reject, apply or complete.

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
providers: record it as a **communication plan** (see
[Communication plan](#communication-plan)) addressed to the provider. The application sends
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

The review's page lists each input with figures drawn from the registers for the
period, next to its comment:

- **a)** the actions of earlier reviews: open at the end of the period, by state,
  completed after the period, overdue, and completed in the period;
- **b)** external and internal issues: those new, changed and superseded in the
  period, with their list, and how many are in force, how many are relevant and
  how many concern climate change (all and only the relevant ones); interested
  parties; the QMS scope version in force and its approval date; and risks and
  opportunities: registered, new and changed in the period, the risks by level
  with the open high or critical ones, and the opportunities by priority;
- **c)** customer satisfaction (surveys and average score), next to the
  **Análisis de satisfacción del cliente** (customer satisfaction analysis,
  9.3.2 c 1): surveys, complaints, response time, breakdown by customer and
  targets against their actual values for the period reviewed, according to the
  [definitions of the analysis](#satisfaction-analysis-912); quality objectives
  (on target, off target, without measurement, with an overdue measurement, by
  state), process performance (audit indicator records), nonconformities
  (detected, by severity and origin; closed; and the effectiveness of corrective
  actions), audits (in the period, completed, findings by type) and external
  providers (9.1.3 f): the providers by their current state (the system keeps no
  history of states), those overdue for evaluation on the cut-off date, the
  evaluations in the period with their average score and results, the providers
  with a **No apto** evaluation in the period, and the nonconformities with the
  **Proveedor** origin detected in the period, with the ten most cited providers;
  the **Conformidad de productos y servicios** (conformity of products and
  services, 9.1.3 a), defined below; and the changes to the QMS (6.3): those
  proposed, approved, implemented, with the effectiveness reviewed (effective and
  not effective) and cancelled in the period, each counted by the date of that
  stage; those implemented or reviewed in the period, with their state, dates and
  result, the most recent first; and the approved ones that were late on the
  cut-off date, neither implemented nor cancelled, with their owner, the most
  overdue first. Each list shows ten at most and says when there are more (**Se
  muestran los 10 más recientes de …**);
- **d)** training: sessions, hours and topics;
- **e)** the **Eficacia de las acciones de riesgos y oportunidades**
  (effectiveness of actions on risks and opportunities, 9.1.3 e): actions
  completed in the period, effective, not effective and not assessed, with a row
  for risks and one for opportunities and the list of ineffective actions, next
  to the comment; it is defined below;
- **f)** improvements implemented in the period.

Dated events count over the whole period, both ends included. Situations at the
close (for example, overdue objectives or evaluations) are assessed up to its
end, or up to today if that is earlier (the **Fecha de corte**, cut-off date);
the counts of issues in force and the scope version are those of the moment they
are calculated. Reviews held before the provider register existed do not show the
provider part, those held before the context issue register show neither the
issues nor the scope, and those held before the change register show no changes.
In a draft they are computed at that moment and marked **Datos provisionales**
(provisional data). Holding the review freezes them, so that the review and its
minutes keep showing what was presented even if the registers change later.

The **Análisis de satisfacción del cliente** keeps the previous average as an
independent input. The review and its minutes show up to ten customers by name
and ten targets in register order, with a notice if there are more; names are
limited to 120 characters and totals are not truncated. Averages without
observations and targets without an actual value show **sin datos** (no data),
never **cumplida** (met). Holding the review freezes the figures, states, names
and comparisons with the targets, also for the MCP preview; closing recalculates
nothing. Old reviews without this input do not add it.
The monthly report shows the same analysis for its month, without truncating
lists.

#### Conformity of products and services (9.1.3 a)

This input of c) and the section of the monthly report show the same indicators,
without creating or changing records:

- **Liberadas sin concesión** (released without concession), **Liberadas con
  concesión** (released with concession) and **Rechazadas** (rejected):
  decisions whose **fecha de decisión** (decision date) falls between the start
  and end of the period, both included. Drafts do not count. A rejection and a
  later release are two different decisions, even for one order.
- **Verificaciones de liberaciones decididas** (verifications of decided
  releases): all the verifications of those decisions, even if the verification
  date is outside the period. **Verificaciones conformes (%)** and
  **Verificaciones no conformes (%)** divide each result by that total, rounded to
  two decimals; without verifications **—** is shown, not 0 %.
- **No conformidades de producción** (production nonconformities): distinct NC
  identifiers cited by control or preservation records, or property incidents,
  whose date falls in the period; also by **completed** post-delivery activities
  whose result date falls in it. Pending or annulled post-delivery activities do
  not count. The date of the evidence is used, not the detection date of the NC;
  the origin and current state of the NC do not exclude it. No release is
  required. Citing an NC several times counts it only once in the total.

The tables **Por proceso de la orden** (by order process) and **Por cliente de la
orden** (by order customer) repeat the same metrics. They use the current process
and customer of the linked orders, not the owner of a property or the customer of
a post-delivery activity. Citations without an order count under **Sin orden** (no
order; process) and **Sin cliente** (no customer); orders without a customer also
count under **Sin cliente**.
An NC linked to several orders counts once per affected group, so adding up the
groups can exceed the total of distinct NCs. Only groups with decisions or
citations in the period are shown.

Like provider evaluations, these events are counted over the whole requested
period: the cut-off date assesses situations and does not trim the dates of
decisions or citations. The review and its minutes show up to ten groups per
table, sorted by name, and say if there are more; the monthly report shows all.
Totals are never truncated. Holding the review freezes the figures and names along
with those of providers; old reviews without this input do not show it. Read it
with the same permissions as the review (administrator or auditor).

#### Effectiveness of actions on risks and opportunities (9.1.3 e)

Input e) summarizes only actions in the state **Completada** (completed) whose
**Fecha de finalización** (`fecha_completada`, completion date) falls between the
start and end of the period, both included. Pending, in progress and cancelled
ones do not count, and neither the deadline nor the identification or evaluation
date is used to include them. As with releases, the whole requested period is
used, without trimming it by the cut-off date.

**Eficaces** (effective) and **No eficaces** (not effective) count the result
recorded at the time of reading; **Sin evaluar** (not assessed) are the completed
ones without an effectiveness evaluation. An evaluation after the period counts by
its current result: its historical state at the close is not reconstructed. The
total and the rows for **Riesgos** (risks) and **Oportunidades** (opportunities)
are not truncated. **Acciones no eficaces** (ineffective actions) shows the
description, type, title of the risk or opportunity and completion date: up to
ten, by most recent completion and, in a tie, ascending action identifier. If
there are more, it says: **Se muestran los 10 más recientes de …**.
Descriptions and titles are limited to 120 characters.

It only reads records: it changes no actions or evaluations. It has the same
permissions as the review (administrator or auditor). Holding the review freezes
counts, results and texts for the screen, the minutes and the MCP preview; old
reviews without this input add no new blocks. The monthly report does not include
this summary.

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

## Customers, complaints and satisfaction

### Customers (8.2)

**Clientes** (customers, `/clientes/`), under **Operación**, opens the register
by name, with search and pages. An administrator or auditor records **Nombre**
(name), **NIF** (tax id), **Persona de contacto** (contact person), **Correo
electrónico** (e-mail), **Teléfono** (telephone) and **Notas** (notes). The name
is mandatory and unique. The NIF is optional and unique when given: it is stored
in upper case, without spaces or hyphens, with between 8 and 10 letters or
digits. The e-mail is validated and stored in lower case.

Every role reads the customer's page. Only an administrator deletes customers; if
there are surveys or complaints attached, the system prevents it with a warning.
The page links the customer's surveys and complaints. This register does not
replace a review of requirements, orders or contracts (8.2.2–8.2.4).

### Communication to customers in a contingency (8.2.1 e)

The application has no separate register for what is communicated to customers
when a contingency occurs: record it as a **communication plan** (section
[Communication plan](#communication-plan)) marked **Plan de contingencia** and
with the affected customers as recipients. The application sends nothing.

1. Under **Apoyo → Plan de comunicación**, press **Nueva comunicación
   planificada**. In **Asunto** (subject) and **Contenido o propósito** (content
   or purpose), write what is communicated to the customers and why (for example,
   the service interruption, the expected time or the measures taken).
2. Choose the scope **Externa**, select the customers under **Clientes
   destinatarios** (or describe the recipients) and tick **Plan de
   contingencia**.
3. After communicating it, press **Registrar comunicación** on the plan and save
   the date and the evidence (for example, the e-mail or minutes reference).

The mark can be cleared and set again when the plan is edited. The list of plans
filters by **Plan de contingencia** and the plan page shows the mark.
Existing plans start unmarked. In MCP, the `communication` module accepts the
`contingency` field and filter.

### Complaints (9.1.2)

**Reclamaciones** (complaints, `/reclamaciones/`) filters by customer, state and
channel. Every role can record and edit a complaint while it is not closed or
cancelled: **Cliente** (customer), **Fecha de recepción** (date of receipt; today
by default, never in the future), **Descripción** (description), optional
**Canal** (channel) and optional **No conformidad relacionada** (related
nonconformity). The channels are Teléfono, Correo electrónico, Presencial, Web,
Escrito and Otro (telephone, e-mail, in person, web, written and other). The link
to a nonconformity neither creates it nor changes its origin.

On the complaint's page, the operations are:

| Current state | Operation | Result |
|---|---|---|
| Recibida (received) | **Registrar respuesta** (record response), with a non-empty response | Respondida (answered); stores the response and today's date, not before the receipt |
| Respondida | **Cerrar** (close) | Cerrada (closed); stores today's date, not before the response |
| Recibida | **Cancelar reclamación** (cancel complaint), with a reason | Cancelada (cancelled); an answered complaint is closed, never cancelled |
| Cerrada | **Reabrir** (reopen), administrator only | Respondida; clears the closing date and keeps the response |
| Cancelada | **Reabrir**, administrator only | Recibida; clears the cancellation reason |

Answering, closing and cancelling are available to every role; reopening, to
administrators only. The states and their dates are not edited in the form. The
audit log keeps the previous values. These operations are done on the web only,
never through MCP.

### Satisfaction surveys (9.1.2)

**Satisfacción** (satisfaction, `/satisfaccion_cliente/`) picks a **Cliente**
(customer) from the register, not a free-text name. **Tipo de encuesta** (survey
type: Postventa after-sales, Periódica periodic, Puntual one-off or Otra other),
**Canal** (channel), **Fecha de Encuesta** (survey date) and **Puntuación
(1-10)** (score) are mandatory. **Comentarios** (comments) is optional. The lists
filter by customer, type, channel and minimum score; the PDF shows these data
too. Specific targets are recorded in **Metas de satisfacción** (satisfaction
targets), without replacing the quality objectives.

When the database is upgraded, each distinct non-empty old name creates a
customer and its surveys are linked to it, with type Otra and channel Otro. No
authorship is attributed to those historical customers. Empty names must be
corrected before migrating; no customer is invented and no survey is discarded.
The reverse migration recovers the names, but removes the data of the new
registers; it is refused if a name in use exceeds the 100 characters of the old
field, to avoid truncating it. Make a backup before migrating.

### Satisfaction targets (9.1.2)

In **Evaluación del desempeño → Metas de satisfacción** (satisfaction targets,
`/metas-satisfaccion/`), every role can read, create, edit and retire targets.
Press **+ Nueva meta** (new target) and give:

- **Inicio del periodo** and **Fin del periodo** (start and end of the period),
  both dates inclusive. A single day is allowed; an earlier end is refused: **El
  fin del periodo no puede ser anterior al inicio.**
- **Indicador** (indicator): **Puntuación media de encuestas** (average survey
  score), **Número de reclamaciones** (number of complaints) or **Plazo medio de
  respuesta a reclamaciones** (average complaint response time).
- **Valor objetivo** (target value): a score between 1 and 10, a non-negative
  whole number of complaints or a non-negative time in days. Finite numbers with
  up to eight integer digits are accepted, rounded to four decimals.
- **Sentido** (direction): **Mínimo** (minimum) requires actual value ≥ target;
  **Máximo** (maximum), actual value ≤ target. Equality meets the target in both
  directions.
- Optional **Responsable** (responsible person), active when chosen. It is kept
  if they are later deactivated; a cited person is not deleted. **Notas** (notes)
  is optional.

The list filters by indicator, state and responsible person, ignoring unknown
values; by default it includes current and retired targets. **Editar** allows
marking **Retirada** (retired). There is no deletion: a retired target keeps its
data, authorship and audit and stops being compared. Targets remain editable; no
immutable history of results is created. Saving without changes adds no audit
entry and a refusal changes nothing.

### Satisfaction analysis (9.1.2)

**Evaluación del desempeño → Análisis de satisfacción** (satisfaction analysis,
`/analisis-satisfaccion/`), also reachable from **Reclamaciones**, lets every
role choose a start and an end and press **Analizar** (analyse). By default it
covers the calendar year up to today. A reversed period or an invalid date shows
a warning without calculating results.

The figures are calculated when you read them, without changing the source
records. Only the management review keeps a snapshot when it is held:

| Metric | Definition |
|---|---|
| Number and average score of surveys | Surveys whose `fecha_encuesta` falls in the inclusive period; arithmetic mean of `puntuacion`, scale 1–10 |
| Complaints received | Complaints whose `fecha_recepcion` falls in the period, cancelled ones included |
| Currently open | Among those received in the period, current state `recibida` or `respondida` |
| Currently closed | Among those received in the period, current state `cerrada` |
| Currently cancelled | Among those received in the period, current state `cancelada`; they count neither as open nor as closed |
| Responses in the period and average response time | Complaints with `fecha_respuesta` within the period, even if received earlier; mean of calendar days from `fecha_recepcion` to `fecha_respuesta`, not to `fecha_cierre` |

The breakdown by customer repeats the metrics and includes customers with
surveys, receipts or responses in the period. The states are the current ones,
not a historical reconstruction at the end of the period. The response time may
include complaints not counted as received; a response on the day of receipt has
a time of zero.

Only targets that are not retired and whose period matches the analysed one or
fully contains it are compared. Each shows the target, the actual value and
**cumplida** (met), **no cumplida** (not met) or **sin datos** (no data).
Averages are compared before rounding for display. Without surveys or responses,
the average is **Sin datos**. If there are no complaints received, the count is
zero, but the target on the number of complaints shows **sin datos**, never met
for lack of observations.
The existing survey screens and PDF, the previous average of the review and the
monthly chart keep their calculations. The same analysis is added to the
[review inputs](#inputs-932) and the [monthly report](#monthly-quality-report),
for their respective periods.

## Improvements

**Mejoras** (improvements), in the **Mejora** menu (`/mejoras/`), records the
improvements of clause 10.1 (continual improvement). Every role reads, creates
and edits them; only administrators delete them. The list keeps the order in
which they were added, shows ten records per page and filters by state, origin
and responsible person.

1. Press **Nueva mejora** (new improvement) and enter the **Descripción**
   (description) and **Fecha de identificación** (date identified; both
   mandatory, and the date cannot be in the future).
2. Choose the **Responsable** (responsible person), if appropriate, and the
   **Origen** (origin). If you change the origin, press **Actualizar origen**
   (update origin) to show its selector: nonconformity, audit finding,
   management review action, opportunity or quality objective. The link is
   optional and only accepts records of the chosen origin; **Otro** (other) has
   no link. Add the **Beneficio esperado** (expected benefit).
3. Save and open the page from the description to record its handling.

| Action on the page | Required state | Result and evidence |
|---|---|---|
| **Aprobar** (approve) | Propuesta (proposed) | Aprobada (approved); person linked to your user and approval date |
| **Registrar implantación** (record implementation) | Aprobada | Implantada (implemented); actual date, not in the future nor before the approval |
| **Revisar eficacia** (review effectiveness) | Implantada | Eficacia revisada (effectiveness reviewed); result, date and reviewing person other than the responsible one |
| **Cancelar mejora** (cancel improvement) | Propuesta or Aprobada | Cancelada (cancelled); mandatory reason and date; keeps the approval if there was one |

These actions are available to every role, on the web only. To approve or review
effectiveness, your user must be linked to a person. The review cannot be before
the implementation nor in the future; **No eficaz** (not effective) requires a
comment. The implementation date stays empty until the actual implementation is
recorded: only those improvements feed the input of the management review for
their period.

**Proposing an improvement** (**Proponer mejora**). On the page of a
nonconformity, an audit finding, a management review action, an opportunity or an
objective, the **Proponer mejora** button creates the linked improvement in one
step, with the record's description, its origin, today's date and, if the user is
linked to an active person, that person as the responsible one, and opens it for
editing. It is not offered on cancelled or discarded records.

**Effectiveness trend.** Below the list, a table by quarter and year shows the
improvements implemented, the effective ones, the ineffective ones, those pending
review and the effectiveness rate (effective over reviewed); it also appears
among the management review inputs.

MCP and the JSON API allow creating and editing the ordinary data, never changing
the state or the lifecycle evidence. Cited people cannot be deleted; they must be
deactivated if they stop taking part.

## Other registers

These registers predate the modules above. All of them have screens, and the
MCP server (see [Agents and API tokens](#agents-and-api-tokens) and
[`mcp.md`](mcp.md), in Spanish) reads and writes them with the same role
rules.

| Register | Clause | Where | Fields |
|---|---|---|---|
| **Capacitaciones** (training) | 7.2 | Menu **Apoyo** | **Tema** (topic), **Fecha**, **Personal** and **Persona**, **Duración en Horas**, **Evaluación Final** |
| **Satisfacción** (customer satisfaction) | 9.1.2 | Menu **Evaluación del desempeño** | **Cliente** (picker), **Tipo de encuesta**, **Canal**, **Fecha de Encuesta**, **Puntuación (1-10)**, **Comentarios** |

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
- **Satisfacción** filters by **Cliente**, **Tipo de encuesta**, **Canal** and
  **Puntuación mínima** (minimum score), and each survey has a **PDF** (**Encuesta de satisfacción**).
- Every role records training, improvements and surveys; only administrators
  delete them.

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
retired). The list filters by type and status. Earlier resources stay active,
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

The **Conformidad de productos y servicios** section adds the totals for the
calendar month and the tables by process and by customer with the
[definitions of the conformity input](#conformity-of-products-and-services-913-a).
It follows the pattern of the figures for corrective actions and quality
objectives; the monthly report has no provider section.

The **Análisis de satisfacción del cliente** adds, for that same calendar month,
the totals, **Satisfacción por cliente** (satisfaction by customer) and **Metas de
satisfacción** (satisfaction targets), according to the
[definitions of the analysis](#satisfaction-analysis-912). It includes all rows,
without the review's limit of ten. The states of complaints and targets are those
at the time the report is generated; it does not reconstruct historical states.
Without observations it shows **sin datos** in averages and comparisons; the
earlier indicator **Satisfacción media** keeps its zero without surveys.
This section is included in the PDF sent by e-mail.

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
| Acta | Minutes: the PDF that records a management review |
| Administrador, Auditor, Operativo | The three user roles: administrator, auditor, operational staff; they decide what each account can do |
| Alcance | Scope |
| Alcance del SGC | QMS scope (clause 4.3): the boundaries and applicability of the QMS, kept as versions: draft, in force and obsolete |
| Auditor jefe | Lead auditor: the person who leads an audit, **Auditor (persona)** |
| Borrador | Draft |
| Cambio en el SGC | Change to the QMS: a planned change to the quality management system (clause 6.3), with its plan, tasks, approval, implementation and effectiveness review |
| Capacitación | Training session, as recorded; it can serve as evidence of competence |
| Causa raíz | Root cause |
| Celebrada | Held: a management review that has taken place; its inputs are frozen |
| Cerrada | Closed |
| Competencia acreditada | Demonstrated competence: the evidence that a person meets a competence requirement |
| Competencia requerida | Required competence: what a QMS role requires (education, training, skill or experience) |
| Contención | Containment |
| Cuestión del contexto | Context issue: an external or internal factor that can affect the intended results of the QMS (clause 4.1) |
| Dar de baja, De baja | Withdraw, withdrawn (document): it is not deleted and becomes read-only |
| Eficaz, No eficaz | Effective, not effective |
| En verificación | Under verification (nonconformity state) |
| Encuesta | Customer survey |
| Fecha de corte | Cut-off date: the date up to which the data of a management review count |
| Fecha límite | Deadline |
| Fuera de plazo | Late (an approved change past its planned implementation date) |
| Gravedad | Severity |
| Hallazgo | Audit finding |
| Línea de reporte | Reporting line (the roles above a role, up to the top) |
| Medición | Measurement |
| Medición vencida | Overdue measurement: an active objective whose next measurement should already have been recorded |
| Meta | Target |
| Mejora | Improvement |
| Nivel, nivel residual | Level of a risk (likelihood times impact), before and after its actions |
| No conformidad | Nonconformity |
| Objetivo de calidad | Quality objective |
| Obsoleto | Obsolete: a document revision that was replaced or withdrawn; kept as evidence |
| Origen | Origin |
| Panel | Dashboard |
| Parte interesada | Interested party |
| Persona | Person (who works under the QMS; not a user account) |
| Pertinente | Relevant: a context issue or an interested party that bears on the QMS; an issue that is not relevant says why |
| Prioridad | Priority of an opportunity (benefit times feasibility) |
| Proceso relacionado | Related process (the relation works both ways) |
| Programa de auditoría | Audit programme |
| Propietario | Owner: the person responsible for a document and its periodic review |
| Responsable | Responsible person, owner |
| Revisión (documento) | Revision of a document: each numbered version of its text; different from the periodic review and the management review |
| Revisión por la dirección | Management review |
| Revisión vencida | Review overdue (an open risk or opportunity, a context issue in force or an interested party past its next review) |
| Riesgo, Oportunidad | Risk, opportunity |
| SGC | QMS (quality management system) |
| Sin valorar | Not assessed yet (risk or opportunity) |
| Superada | Superseded: a context issue that no longer applies; kept as evidence |
| Token de API | API token: the credential with which an AI agent acts on behalf of a user |
| Vencida | Overdue |
| Vigente | In force: the document revision in force, the only one the Operativo role sees |
