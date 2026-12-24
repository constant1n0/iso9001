# Este archivo es parte de "ISO9001 QMS".
#
# "ISO9001 QMS" es software libre: puede redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a su
# elección) cualquier versión posterior.
#
# "ISO9001 QMS" se distribuye con la esperanza de que sea útil,
# pero SIN NINGUNA GARANTÍA; incluso sin la garantía implícita de
# COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. Consulte la
# Licencia Pública General GNU para obtener más detalles.
#
# Debería haber recibido una copia de la Licencia Pública General GNU
# junto con este programa. En caso contrario, consulte <https://www.gnu.org/licenses/>.

"""Processes (``ProcesoOperacion``, ISO 9001 clauses 4.4 and 8.1): the JSON register and its pages.

A process has a unique name (a duplicate raises ``Conflict``), a type
(``TipoProceso`` by name; blank or ``None`` means none, as on rows that predate
it), an owner (``responsable_id``, checked by ``people.check_reference``), its
inputs, outputs, resources, operating criteria (``criterio_calidad``) and
acceptance criteria, the nonconformity text, and the processes it interacts with (decision PR1
of ``process-role-registers``). The legacy flag ``control_proveedor`` is no longer written
(decision D17 of ``quality-hardening``): a process is under external provider control when at
least one provider cites it (``provider_ids``, from ``proveedor_procesos``); the column keeps the
value stored before.

Decision D11 of ``quality-hardening`` adds the documented information a process cites
(``documentos``, a list of document ids that replaces the current ones) and the sequence
between processes: ``anteriores`` are the processes that deliver their outputs to this one and
``siguientes`` those this one delivers its outputs to, each a list of process ids that replaces
the current set. A process never feeds itself (``FEEDS_ITSELF``); two processes may feed each
other. The sequence is directed (one row ``proceso_id`` to ``siguiente_id`` in
``proceso_secuencia``), apart from the mutual interactions, which stay as they were. These tables
have no audit row of their own either: the audit rows of a process carry ``documentos``,
``anteriores`` and ``siguientes`` next to ``relacionados``. ``sequence_ids`` and ``sequence`` read
the sequence.

``relacionados`` is a list of process ids that replaces the current set; every
id must exist and none may be the process itself. The relation is mutual: each
pair is stored once in ``proceso_relaciones``, lower id first, and
``related_ids`` and ``related`` read it both ways. The table has no audit row
of its own, so the create and update rows of a process carry ``relacionados``
next to the columns. ``list_`` and ``list_page`` filter by ``tipo`` and
``responsable_id``; ``cited_by`` gathers the quality objectives, risks,
opportunities and nonconformities citing a process (PR2 and clause 8.7) and, for readers of
audits, the audits that cite it and the audit-programme lines that cover it (9.2.2, D6), and
``counts`` how many of them and of
related processes each process has, for the list. Writes flush and never
commit, and an update that changes nothing writes nothing.

A process that quality objectives cite cannot be deleted (``Conflict`` with
``CITED_BY_OBJECTIVES``), nor one that risks or opportunities cite
(``CITED_BY_RISKS``), nor one related to other processes (``HAS_RELATIONS``),
nor one linked to external providers (``LINKED_TO_PROVIDERS``), nor one that
changes to the QMS affect (``LINKED_TO_CHANGES``, CP1 of ``change-planning``):
nor one cited by nonconformities (``CITED_BY_NONCONFORMITIES``, 8.7), nor one
with environment conditions (``CITED_BY_ENVIRONMENT``, 7.1.4), nor one cited by audits
(``CITED_BY_AUDITS``) or planned in an audit programme (``CITED_BY_PROGRAMMES``).
``delete`` checks these citations, and the ``ON DELETE RESTRICT`` foreign keys, which
SQLite only enforces on request, refuse a citation, relation or link added
after the check. Any other conflict keeps its own message.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any, NamedTuple

from sqlalchemy import and_, exists, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    AlcanceSGC, Auditoria, CondicionAmbiente, ControlOperacional, Document, NoConformidad, ObjetivoCalidad,
    Oportunidad, ProcesoOperacion, ProgramaAuditoria, ProgramaProceso, Riesgo, TipoProceso,
    alcance_procesos, auditoria_procesos, cambio_procesos, proceso_documentos,
    proceso_relaciones, proceso_secuencia, proveedor_procesos, rol_procesos,
)
from . import audit, crud, fields, nonconformities, people, policy, quality_objectives, risks
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, NotFound, ValidationError
from .policy import Action, Resource, can

PROCESO_MAX = 100  # mirrors ProcesoOperacion.proceso
RELATED, DOCUMENTS, PREVIOUS, NEXT = "relacionados", "documentos", "anteriores", "siguientes"
LINK_KEYS = (RELATED, DOCUMENTS, PREVIOUS, NEXT)
NOT_A_MAPPING = "Los datos deben ser un objeto con campos."
RELATED_IDS = "El campo «relacionados» debe ser una lista de identificadores de proceso."
RELATED_ITSELF = "Un proceso no puede relacionarse consigo mismo."
SEQUENCE_IDS = "El campo «{key}» debe ser una lista de identificadores de proceso."
FEEDS_ITSELF = "Un proceso no puede ser anterior ni siguiente de sí mismo."
DOCUMENT_IDS = "El campo «documentos» debe ser una lista de identificadores de documento."
BAD_TYPE_FILTER = "El filtro «tipo» no es válido."


def _optional_type(data: Mapping[str, Any], key: str) -> TipoProceso | None:
    """A ``TipoProceso`` given as the member or its name; blank or ``None`` means none."""
    if data[key] is None or data[key] == "":
        return None
    return fields.enum_member(data, key, TipoProceso)


_TEXT = partial(fields.text, strip=False)

SPEC = crud.Spec(
    model=ProcesoOperacion,
    resource=Resource.PROCESS_OPERATIONS,
    not_found="Proceso de operación no encontrado.",
    fields=(
        crud.Field("proceso", partial(fields.text, required=True, max_length=PROCESO_MAX), required=True),
        crud.Field("tipo", _optional_type),
        crud.Field("responsable_id", fields.integer, check=people.check_reference),
        crud.Field("entradas", _TEXT),
        crud.Field("salidas", _TEXT),
        crud.Field("recursos", _TEXT),
        crud.Field("criterio_calidad", _TEXT),
        crud.Field("criterios_aceptacion", _TEXT),
        crud.Field("no_conformidad", _TEXT),
    ),
    order_by=(ProcesoOperacion.id_proceso,),
    conflict="Ya existe un proceso con ese nombre.",
)
# The columns plus the link lists; the MCP registry mirrors them.
WRITABLE_FIELDS = SPEC.writable | set(LINK_KEYS)
REQUIRED_ON_CREATE = frozenset(f.name for f in SPEC.fields if f.required)

PROVIDER_CONTROL = "control_proveedor"
DERIVED_PROVIDER_CONTROL = (
    "El campo «control_proveedor» se deduce de los proveedores que citan el proceso y no se "
    "modifica: indica los proveedores en su ficha."
)

CITED_BY_OBJECTIVES = (
    "No se puede eliminar un proceso al que se refieren objetivos de calidad; "
    "quítalo antes de esos objetivos."
)
CITED_BY_RISKS = (
    "No se puede eliminar un proceso al que se refieren riesgos u oportunidades; "
    "quítalo antes de esos registros."
)
HAS_RELATIONS = (
    "No se puede eliminar un proceso relacionado con otros procesos; "
    "quita antes esas relaciones."
)
LINKED_TO_PROVIDERS = (
    "No se puede eliminar un proceso vinculado a proveedores externos; "
    "quítalo antes de esos proveedores."
)
LINKED_TO_CHANGES = "No se puede eliminar un proceso afectado por cambios en el SGC."
CITED_BY_ENVIRONMENT = 'No se puede eliminar un proceso con condiciones de ambiente.'
CITED_BY_CONTROLS = 'No se puede eliminar un proceso con controles operacionales.'
CITED_BY_NONCONFORMITIES = (
    "No se puede eliminar un proceso al que se refieren no conformidades; "
    "quítalo antes de esos registros."
)
CITED_BY_AUDITS = (
    "No se puede eliminar un proceso al que se refieren auditorías; quítalo antes de esas auditorías."
)
CITED_BY_PROGRAMMES = (
    "No se puede eliminar un proceso incluido en un programa de auditoría; "
    "quítalo antes de esos programas."
)
CITED_BY_SCOPES = (
    "No se puede eliminar un proceso al que se refieren versiones del alcance; "
    "quítalo antes de esas versiones."
)
HAS_SEQUENCE = (
    "No se puede eliminar un proceso con procesos anteriores o siguientes; "
    "quita antes esa secuencia."
)
HAS_DOCUMENTS = (
    "No se puede eliminar un proceso que cita documentos; quita antes esas citas."
)
CITED_BY_ROLES = (
    "No se puede eliminar un proceso del que son responsables roles; quítalo antes de esos roles."
)

get = partial(crud.get, SPEC)


@dataclass(frozen=True)
class Citations:
    """The records citing a process, each list in its own register's order."""

    objetivos: list[ObjetivoCalidad]
    riesgos: list[Riesgo]
    oportunidades: list[Oportunidad]
    no_conformidades: list[NoConformidad]
    # ``None`` when the reader may not read audits: the citations are unknown, not absent.
    auditorias: list[Auditoria] | None = None
    lineas_programa: list[tuple[ProgramaProceso, ProgramaAuditoria]] | None = None


def _conditions(tipo: TipoProceso | str | None = None,
                responsable_id: int | None = None) -> list[Any]:
    """The list filters; they combine with AND."""
    where: list[Any] = []
    if tipo is not None:
        try:
            member = fields.enum_member({"tipo": tipo}, "tipo", TipoProceso)
        except ValidationError:
            raise ValidationError(BAD_TYPE_FILTER) from None
        where.append(ProcesoOperacion.tipo == member)
    if responsable_id is not None:
        where.append(ProcesoOperacion.responsable_id == responsable_id
                     if people.is_db_id(responsable_id) else false())
    return where


def list_(session: Session, actor: Actor, *, tipo: TipoProceso | str | None = None,
          responsable_id: int | None = None) -> list[ProcesoOperacion]:
    """Every process matching the filters, in id order."""
    policy.require(actor, Action.READ, SPEC.resource)
    return crud.list_(SPEC, session, actor, _conditions(tipo, responsable_id))


def list_page(session: Session, actor: Actor, *, tipo: TipoProceso | str | None = None,
              responsable_id: int | None = None, page: int = 1,
              per_page: int = crud.DEFAULT_PER_PAGE) -> tuple[list[ProcesoOperacion], int]:
    """One page in the ``list_`` order plus the total matching the same filters."""
    policy.require(actor, Action.READ, SPEC.resource)
    return crud.list_page(SPEC, session, actor, _conditions(tipo, responsable_id),
                          page=page, per_page=per_page)


def related_ids(session: Session, process_id: int) -> list[int]:
    """Ids of the processes related to ``process_id``, ascending, in either direction."""
    pairs = proceso_relaciones.c
    rows = session.execute(select(pairs.proceso_id, pairs.relacionado_id).where(
        or_(pairs.proceso_id == process_id, pairs.relacionado_id == process_id)))
    return sorted(second if first == process_id else first for first, second in rows)


class Sequence(NamedTuple):
    """The processes that deliver to a process and those it delivers to."""

    anteriores: list[ProcesoOperacion]
    siguientes: list[ProcesoOperacion]


def sequence_ids(session: Session, process_id: int) -> tuple[list[int], list[int]]:
    """Ids of the processes that deliver to ``process_id`` and of those it delivers to, ascending."""
    pairs = proceso_secuencia.c
    return (sorted(session.scalars(select(pairs.proceso_id).where(
                pairs.siguiente_id == process_id))),
            sorted(session.scalars(select(pairs.siguiente_id).where(
                pairs.proceso_id == process_id))))


def provider_ids(session: Session, process_id: int) -> list[int]:
    """Ids of the external providers that cite ``process_id``, ascending (decision D17).

    A process is under provider control (clause 8.4) when this is not empty. No policy check:
    for adapters that already read the process.
    """
    links = proveedor_procesos.c
    return sorted(session.scalars(select(links.proveedor_id).where(
        links.proceso_id == process_id)))


def sequence(session: Session, actor: Actor, process_id: int) -> Sequence:
    """The previous and the next processes of one (``NotFound`` if unknown), by name then id."""
    found = get(session, actor, process_id)

    def named(ids: list[int]) -> list[ProcesoOperacion]:
        if not ids:
            return []
        return list(session.scalars(
            select(ProcesoOperacion).where(ProcesoOperacion.id_proceso.in_(ids))
            .order_by(ProcesoOperacion.proceso, ProcesoOperacion.id_proceso)))

    before, after = sequence_ids(session, found.id_proceso)
    return Sequence(named(before), named(after))


def cited_by_scopes(session: Session, actor: Actor, process_id: int) -> list[AlcanceSGC]:
    """The scope versions that cover a process (4.3), the newest first.

    ``NotFound`` for an unknown process; needs the read grant of processes and of the scope.
    """
    found = get(session, actor, process_id)
    policy.require(actor, Action.READ, Resource.ORGANIZATION_CONTEXT)
    return list(session.scalars(
        select(AlcanceSGC).where(AlcanceSGC.procesos.any(
            ProcesoOperacion.id_proceso == found.id_proceso))
        .order_by(AlcanceSGC.version.desc())))


def related(session: Session, actor: Actor, process_id: int) -> list[ProcesoOperacion]:
    """The processes related to one (``NotFound`` if unknown), by name then id."""
    found = get(session, actor, process_id)
    ids = related_ids(session, found.id_proceso)
    if not ids:
        return []
    return list(session.scalars(
        select(ProcesoOperacion).where(ProcesoOperacion.id_proceso.in_(ids))
        .order_by(ProcesoOperacion.proceso, ProcesoOperacion.id_proceso)))


def cited_by(session: Session, actor: Actor, process_id: int) -> Citations:
    """The quality objectives, risks, opportunities and nonconformities citing a process.

    ``NotFound`` for an unknown process; needs the read grant of processes,
    quality objectives, risks and opportunities, and nonconformities. The audits and the
    audit-programme lines that cite it (the latter with their programme, newest year first)
    are read only with the grant of audits, and are ``None`` without it.
    """
    found = get(session, actor, process_id)
    own = found.id_proceso
    readable = can(actor, Action.READ, Resource.AUDITS)
    return Citations(
        auditorias=list(session.scalars(
            select(Auditoria).where(Auditoria.procesos.any(
                ProcesoOperacion.id_proceso == own)).order_by(Auditoria.fecha.desc(), Auditoria.id.desc())
        )) if readable else None,
        lineas_programa=[(line, programme) for line, programme in session.execute(
            select(ProgramaProceso, ProgramaAuditoria)
            .join(ProgramaAuditoria, ProgramaAuditoria.id == ProgramaProceso.programa_id)
            .where(ProgramaProceso.proceso_id == own)
            .order_by(ProgramaAuditoria.anio.desc(), ProgramaProceso.id))
        ] if readable else None,

        objetivos=crud.list_(quality_objectives.OBJECTIVE_SPEC, session, actor,
                             [ObjetivoCalidad.proceso_id == own]),
        riesgos=crud.list_(risks.RISK_SPEC, session, actor, [Riesgo.proceso_id == own]),
        oportunidades=crud.list_(risks.OPPORTUNITY_SPEC, session, actor,
                                 [Oportunidad.proceso_id == own]),
        no_conformidades=nonconformities.list_(session, actor, proceso_id=own),
    )


@dataclass(frozen=True)
class Counts:
    """How many related processes and citing records each process has, by process id."""

    relacionados: Counter[int]
    objetivos: Counter[int]
    riesgos: Counter[int]  # risks and opportunities together
    no_conformidades: Counter[int]


def counts(session: Session, actor: Actor) -> Counts:
    """The list's counts for every process, in six grouped queries.

    Needs the read grant of processes, quality objectives and risks and
    opportunities and nonconformities, like ``cited_by``.
    """
    for resource in (SPEC.resource, Resource.QUALITY_OBJECTIVES, Resource.RISKS_OPPORTUNITIES,
                     Resource.NONCONFORMITIES):
        policy.require(actor, Action.READ, resource)

    def by(column: Any) -> Counter[int]:
        return Counter(dict(session.execute(
            select(column, func.count()).where(column.is_not(None)).group_by(column)).all()))

    pairs = proceso_relaciones.c
    return Counts(
        relacionados=by(pairs.proceso_id) + by(pairs.relacionado_id),
        objetivos=by(ObjetivoCalidad.proceso_id),
        riesgos=by(Riesgo.proceso_id) + by(Oportunidad.proceso_id),
        no_conformidades=by(NoConformidad.proceso_id),
    )


def create(session: Session, actor: Actor, data: Mapping[str, Any]) -> ProcesoOperacion:
    """Create a process; only ``proceso`` is required."""
    policy.require(actor, Action.CREATE, SPEC.resource)
    columns, wanted = _split(session, data)
    fields.require_keys(columns, REQUIRED_ON_CREATE)
    created = ProcesoOperacion(**_clean(session, columns))
    stamp_created(created, actor)
    session.add(created)
    try:
        row = audit.record(session, actor, "create", created)  # flushes to obtain the id
    except IntegrityError as exc:
        raise Conflict(SPEC.conflict) from exc
    links = _empty() | wanted
    row.after = _snapshot(created, links)  # still pending: set it before any other flush
    _apply(session, created, _empty(), links)
    return created


def update(session: Session, actor: Actor, record_id: int,
           data: Mapping[str, Any]) -> ProcesoOperacion:
    """Apply the given fields; each link list given replaces the current one."""
    policy.require(actor, Action.UPDATE, SPEC.resource)
    found = _load(session, record_id)
    columns, wanted = _split(session, data, found.id_proceso)
    values = _clean(session, columns, found)
    current = _current(session, found.id_proceso)
    changes = {key: value for key, value in values.items() if getattr(found, key) != value}
    changed = {key: value for key, value in wanted.items() if value != current[key]}
    if not changes and not changed:
        return found
    before = _snapshot(found, current)
    for key, value in changes.items():
        setattr(found, key, value)
    stamp_updated(found, actor)
    audit.record(session, actor, "update", found, before=before,
                 after=_snapshot(found, current | changed))
    _apply(session, found, current, changed)
    try:
        session.flush()
    except IntegrityError as exc:
        raise Conflict(SPEC.conflict) from exc
    return found


def delete(session: Session, actor: Actor, record_id: int) -> None:
    """Hard-delete a process that nothing cites or relates to, keeping an audit snapshot.

    A process cited by quality objectives raises ``Conflict``
    (``CITED_BY_OBJECTIVES``), one cited by risks or opportunities
    ``CITED_BY_RISKS``, one with relations ``HAS_RELATIONS``, one linked to
    external providers ``LINKED_TO_PROVIDERS`` and one that changes to the QMS
    affect ``LINKED_TO_CHANGES``, or one cited by nonconformities
    ``CITED_BY_NONCONFORMITIES``, or one with environment conditions
    ``CITED_BY_ENVIRONMENT``; so does one cited, related or
    linked after the check, when the flush breaks one of those
    foreign keys and the database names it (PostgreSQL). A failed flush leaves
    the session unusable until rolled back, so nothing can be checked again:
    any other ``Conflict``, or one SQLite does not name, is raised as it came.
    The audit row holds the columns: a deletable process has no relations.
    """
    policy.require(actor, Action.DELETE, SPEC.resource)
    found = crud.get(SPEC, session, actor, record_id)
    if _cited_by_objectives(session, found.id_proceso):
        raise Conflict(CITED_BY_OBJECTIVES)
    if _cited_by_risks(session, found.id_proceso):
        raise Conflict(CITED_BY_RISKS)
    if _has_relations(session, found.id_proceso):
        raise Conflict(HAS_RELATIONS)
    if _linked_to_providers(session, found.id_proceso):
        raise Conflict(LINKED_TO_PROVIDERS)
    if _linked_to_changes(session, found.id_proceso):
        raise Conflict(LINKED_TO_CHANGES)
    if _cited_by_nonconformities(session, found.id_proceso):
        raise Conflict(CITED_BY_NONCONFORMITIES)
    if session.scalar(select(exists().where(auditoria_procesos.c.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_AUDITS)
    if session.scalar(select(exists().where(ProgramaProceso.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_PROGRAMMES)
    if session.scalar(select(exists().where(CondicionAmbiente.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_ENVIRONMENT)
    if session.scalar(select(exists().where(ControlOperacional.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_CONTROLS)
    if session.scalar(select(exists().where(alcance_procesos.c.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_SCOPES)
    if _in_sequence(session, found.id_proceso):
        raise Conflict(HAS_SEQUENCE)
    if session.scalar(select(exists().where(
            proceso_documentos.c.proceso_id == found.id_proceso))):
        raise Conflict(HAS_DOCUMENTS)
    if session.scalar(select(exists().where(rol_procesos.c.proceso_id == found.id_proceso))):
        raise Conflict(CITED_BY_ROLES)
    try:
        crud.delete(SPEC, session, actor, found.id_proceso)
    except Conflict as exc:
        message = _CITED_BY.get(_violated_constraint(exc.__cause__))
        if message is not None:
            raise Conflict(message) from exc.__cause__
        raise


def _load(session: Session, record_id: int) -> ProcesoOperacion:
    found = session.get(ProcesoOperacion, record_id)
    if found is None:
        raise NotFound(SPEC.not_found)
    return found


def _split(session: Session, data: Any,
           own_id: int | None = None) -> tuple[dict[str, Any], dict[str, set[int]]]:
    """The column keys of ``data`` and the link lists it gives, as sets of ids."""
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.reject_unknown(data, WRITABLE_FIELDS | {PROVIDER_CONTROL})
    if PROVIDER_CONTROL in data:
        derived = own_id is not None and bool(provider_ids(session, own_id))
        sent = data[PROVIDER_CONTROL]
        if not isinstance(sent, bool) or sent != derived:
            raise ValidationError(DERIVED_PROVIDER_CONTROL)
    columns = {key: value for key, value in data.items()
               if key not in LINK_KEYS and key != PROVIDER_CONTROL}
    wanted: dict[str, set[int]] = {}
    if RELATED in data:
        wanted[RELATED] = _related_ids(session, data[RELATED], own_id)
    if DOCUMENTS in data:
        wanted[DOCUMENTS] = _document_ids(session, data[DOCUMENTS])
    for key in (PREVIOUS, NEXT):
        if key in data:
            wanted[key] = _sequence_ids(session, data[key], own_id, key)
    return columns, wanted


def _clean(session: Session, data: Mapping[str, Any],
           found: ProcesoOperacion | None = None) -> dict[str, Any]:
    """The column values of ``data``, validated by ``SPEC`` as ``crud`` does."""
    values = {f.name: f.clean(data, f.name) for f in SPEC.fields if f.name in data}
    for f in SPEC.fields:
        if f.check is not None and f.name in values:
            current = None if found is None else getattr(found, f.name)
            f.check(session, f.name, values[f.name], current)
    return values


def _process_ids(session: Session, value: Any, own_id: int | None, shape: str,
                 itself: str, key: str) -> set[int]:
    """The processes named by ``value`` (``None`` means none); each must exist."""
    if value is None:
        return set()
    if not isinstance(value, (list, tuple)) or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in value):
        raise ValidationError(shape)
    wanted = set(value)
    if own_id is not None and own_id in wanted:
        raise ValidationError(itself)
    searchable = [item for item in wanted if people.is_db_id(item)]
    found = set(session.scalars(select(ProcesoOperacion.id_proceso).where(
        ProcesoOperacion.id_proceso.in_(searchable)))) if searchable else set()
    missing = sorted(wanted - found)
    if missing:
        raise ValidationError(
            f"Procesos desconocidos en «{key}»: {', '.join(map(str, missing))}.")
    return wanted


def _related_ids(session: Session, value: Any, own_id: int | None) -> set[int]:
    return _process_ids(session, value, own_id, RELATED_IDS, RELATED_ITSELF, RELATED)


def _sequence_ids(session: Session, value: Any, own_id: int | None, key: str) -> set[int]:
    return _process_ids(session, value, own_id, SEQUENCE_IDS.format(key=key), FEEDS_ITSELF, key)


def _document_ids(session: Session, value: Any) -> set[int]:
    """The documents named by ``value`` (``None`` means none); each must exist."""
    if value is None:
        return set()
    if not isinstance(value, (list, tuple)) or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in value):
        raise ValidationError(DOCUMENT_IDS)
    wanted = set(value)
    searchable = [item for item in wanted if people.is_db_id(item)]
    found = set(session.scalars(select(Document.id).where(Document.id.in_(searchable)))
                ) if searchable else set()
    missing = sorted(wanted - found)
    if missing:
        raise ValidationError(
            f"Documentos desconocidos en «documentos»: {', '.join(map(str, missing))}.")
    return wanted


def _empty() -> dict[str, set[int]]:
    return {key: set() for key in LINK_KEYS}


def _current(session: Session, process_id: int) -> dict[str, set[int]]:
    """The link lists a process holds now, as sets of ids."""
    before, after = sequence_ids(session, process_id)
    documents = proceso_documentos.c
    return {RELATED: set(related_ids(session, process_id)),
            DOCUMENTS: set(session.scalars(select(documents.documento_id).where(
                documents.proceso_id == process_id))),
            PREVIOUS: set(before), NEXT: set(after)}


def _apply(session: Session, found: ProcesoOperacion, current: dict[str, set[int]],
           changed: dict[str, set[int]]) -> None:
    """Write the link lists in ``changed``: drop the pairs no longer held, add the new ones."""
    process_id = found.id_proceso
    try:
        if RELATED in changed:
            _relate(session, process_id, changed[RELATED], current[RELATED])
        if DOCUMENTS in changed:
            _replace(session, proceso_documentos, "proceso_id", process_id, "documento_id",
                     changed[DOCUMENTS], current[DOCUMENTS])
            session.expire(found, ["documentos"])
        if PREVIOUS in changed:  # the pairs read other -> this
            _replace(session, proceso_secuencia, "siguiente_id", process_id, "proceso_id",
                     changed[PREVIOUS], current[PREVIOUS])
        if NEXT in changed:  # the pairs read this -> other
            _replace(session, proceso_secuencia, "proceso_id", process_id, "siguiente_id",
                     changed[NEXT], current[NEXT])
    except IntegrityError as exc:  # e.g. a process or document deleted, or the pair added, meanwhile
        raise Conflict() from exc


def _replace(session: Session, table: Any, fixed: str, fixed_id: int, other: str,
             wanted: set[int], current: set[int]) -> None:
    """Make the rows of ``table`` with ``fixed == fixed_id`` name exactly ``wanted`` in ``other``."""
    removed, added = current - wanted, wanted - current
    if removed:
        session.execute(table.delete().where(table.c[fixed] == fixed_id,
                                             table.c[other].in_(removed)))
    if added:
        session.execute(table.insert(), [{fixed: fixed_id, other: item} for item in sorted(added)])


def _relate(session: Session, process_id: int, wanted: set[int], current: set[int]) -> None:
    """Drop the pairs ``wanted`` no longer holds and add the new ones, lower id first."""
    pairs = proceso_relaciones.c
    removed, added = current - wanted, wanted - current
    if removed:
        session.execute(proceso_relaciones.delete().where(or_(
            and_(pairs.proceso_id == process_id, pairs.relacionado_id.in_(removed)),
            and_(pairs.relacionado_id == process_id, pairs.proceso_id.in_(removed)))))
    if added:
        session.execute(proceso_relaciones.insert(), [
            {"proceso_id": min(process_id, other), "relacionado_id": max(process_id, other)}
            for other in sorted(added)])


def _snapshot(found: ProcesoOperacion, links: dict[str, set[int]]) -> dict[str, Any]:
    """Column values plus the link lists, as stored on the process's audit rows."""
    return audit.snapshot(found) | {key: sorted(links[key]) for key in LINK_KEYS}


def _in_sequence(session: Session, process_id: int) -> bool:
    pairs = proceso_secuencia.c
    return bool(session.scalar(select(exists().where(
        or_(pairs.proceso_id == process_id, pairs.siguiente_id == process_id)))))


def _cited_by_objectives(session: Session, process_id: int) -> bool:
    return bool(session.scalar(
        select(exists().where(ObjetivoCalidad.proceso_id == process_id))))


def _cited_by_risks(session: Session, process_id: int) -> bool:
    return any(session.scalar(select(exists().where(column == process_id)))
               for column in (Riesgo.proceso_id, Oportunidad.proceso_id))


def _cited_by_nonconformities(session: Session, process_id: int) -> bool:
    return bool(session.scalar(select(exists().where(NoConformidad.proceso_id == process_id))))


def _has_relations(session: Session, process_id: int) -> bool:
    pairs = proceso_relaciones.c
    return bool(session.scalar(select(exists().where(
        or_(pairs.proceso_id == process_id, pairs.relacionado_id == process_id)))))


def _linked_to_providers(session: Session, process_id: int) -> bool:
    return bool(session.scalar(select(exists().where(
        proveedor_procesos.c.proceso_id == process_id))))


def _linked_to_changes(session: Session, process_id: int) -> bool:
    return bool(session.scalar(select(exists().where(
        cambio_procesos.c.proceso_id == process_id))))


def _foreign_key(model: type) -> str:
    """Name of ``model``'s foreign key to processes, as the model declares it."""
    (name,) = {fk.constraint.name for fk in model.__table__.foreign_keys
               if fk.column.table is ProcesoOperacion.__table__}
    return name


NONCONFORMITIES_FK = _foreign_key(NoConformidad)
OBJECTIVES_FK = _foreign_key(ObjetivoCalidad)
RISKS_FKS = frozenset({_foreign_key(Riesgo), _foreign_key(Oportunidad)})
RELATIONS_FKS = frozenset(fk.constraint.name for fk in proceso_relaciones.foreign_keys)
(PROVIDERS_FK,) = {fk.constraint.name for fk in proveedor_procesos.foreign_keys
                   if fk.column.table is ProcesoOperacion.__table__}
(CHANGES_FK,) = {fk.constraint.name for fk in cambio_procesos.foreign_keys
                 if fk.column.table is ProcesoOperacion.__table__}
# The message for each foreign key whose violation means "still cited", "still
# related" or "still linked".
_CITED_BY = {OBJECTIVES_FK: CITED_BY_OBJECTIVES, **dict.fromkeys(RISKS_FKS, CITED_BY_RISKS),
             **dict.fromkeys(RELATIONS_FKS, HAS_RELATIONS), PROVIDERS_FK: LINKED_TO_PROVIDERS,
             CHANGES_FK: LINKED_TO_CHANGES, NONCONFORMITIES_FK: CITED_BY_NONCONFORMITIES,
             _foreign_key(CondicionAmbiente): CITED_BY_ENVIRONMENT,
             _foreign_key(ProgramaProceso): CITED_BY_PROGRAMMES,
             **dict.fromkeys((fk.constraint.name for fk in auditoria_procesos.foreign_keys
                              if fk.column.table is ProcesoOperacion.__table__),
                             CITED_BY_AUDITS),
             _foreign_key(ControlOperacional): CITED_BY_CONTROLS,
             **dict.fromkeys((fk.constraint.name for fk in proceso_secuencia.foreign_keys),
                             HAS_SEQUENCE),
             **dict.fromkeys((fk.constraint.name for fk in proceso_documentos.foreign_keys
                              if fk.column.table is ProcesoOperacion.__table__), HAS_DOCUMENTS),
             **dict.fromkeys((fk.constraint.name for fk in alcance_procesos.foreign_keys
                              if fk.column.table is ProcesoOperacion.__table__),
                             CITED_BY_SCOPES),
             **dict.fromkeys((fk.constraint.name for fk in rol_procesos.foreign_keys
                              if fk.column.table is ProcesoOperacion.__table__),
                             CITED_BY_ROLES)}


def _violated_constraint(exc: BaseException | None) -> str | None:
    """The constraint the database names in ``exc`` (psycopg2 ``diag``), if any."""
    if not isinstance(exc, IntegrityError):
        return None
    return getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
