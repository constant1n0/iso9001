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

"""The scope of the quality management system (ISO 9001 clause 4.3, ``organization-context``).

Decisions OC3 and OC4. The scope is versioned (``AlcanceSGC``): the statement
(``declaracion``), the products and services, the sites (``centros``), notes,
and one applicability entry per requirement of the fixed ``CATALOGUE`` (clauses
4 to 10), stored in ``aplicabilidad_alcance``. A requirement either applies or
not; one that does not says why (``JUSTIFICATION_REQUIRED``).

- ``new_draft`` starts the next version (``version`` is the highest plus one) as
  a copy of the current version's texts and applicability, then applies the
  given changes. The first version has nothing to copy: every requirement
  applies and the statement is required (``STATEMENT_REQUIRED``). There is at
  most one draft (``ONE_DRAFT``).
- ``update_draft`` changes the texts and ``aplicabilidad``, a mapping
  ``{apartado: {"aplica": bool, "justificacion": str}}`` that gives only the
  requirements and keys it changes. Only a draft changes: current and obsolete
  versions never do (``IMMUTABLE``).
- A catalogue requirement a version does not store (a row lost, or a code the
  catalogue gained later) reads as applying, with no justification; an edit
  that writes anything stores every such row (``applicability_of``).
- The catalogue follows the ISO 9001:2026 numbering: 6.1 is 6.1.1, 6.1.2 and 6.1.3, and
  10.3 is part of 10.1 «Mejora continua». A version stored with the 2015 codes (6.1 or
  10.3) is never rewritten, and a version never shows rows it did not store: it reads
  against the 2015 catalogue it was written under (``LEGACY_CATALOGUE``), so an
  approved or obsolete version shows and exports exactly its own rows. ``new_draft``
  from such a version inherits by ``_converted`` (each 6.1.x takes 6.1; 10.1 applies
  when both 10.1 and 10.3 did, keeping any justification they stored, and otherwise
  keeps the justification of each that did not). ``update_draft`` takes catalogue codes
  only («6.1» and «10.3» are unknown), and the first write of the applicability of a
  draft that still stores 2015 codes converts it the same way and drops the 2015 rows;
  a text-only edit leaves them as they are.
- ``applicability_errors`` tells, row by row, what ``update_draft`` would
  refuse in a given ``aplicabilidad``, so a form can show each on its row.
- ``approve`` is for administrators outside the ``mcp`` channel. The approving
  person is the one linked to the acting user (``APPROVER_REQUIRED`` without
  one); approving the draft one wrote is allowed. The current version becomes
  ``obsoleto`` from ``today`` and the draft ``vigente``, approved ``today``.
- ``delete_draft`` (administrators and auditors, never on the ``mcp`` channel)
  deletes a draft with its applicability; its number is free again.

- A version also cites the processes (``procesos``) and the documents (``documentos``) it
  covers, as lists of ids that replace the current ones, and lists its products and services
  (``lineas_productos_servicios``) and its sites (``lineas_centros``) as lines, lists of
  ``{"nombre": ..., "descripcion": ...}`` that replace the current ones (decision D10 of
  ``quality-hardening``). The free-text ``productos_servicios`` and ``centros`` stay as they
  are. ``new_draft`` copies the links and the lines of the current version with the rest, and
  only a draft changes any of them (``IMMUTABLE``). A process a version cites cannot be deleted
  (``process_operations``); the documents are never deleted, only withdrawn, and the foreign
  keys guard both. Like the applicability, the links and the lines have no audit row of their
  own: every audit row of a version carries them next to the columns.

Every role reads every version (``get``, ``current``, ``draft``, ``history``,
``list_page``, ``applicability``). Drafts are written by administrators and
auditors (policy resource ``ORGANIZATION_CONTEXT``). The applicability table
has no audit row of its own, so every audit row of a version carries
``aplicabilidad`` next to the columns when it changes. Like every service
this module flushes and never commits, an edit that changes nothing writes
nothing, and the version rows that change are locked (``FOR UPDATE``). Two
partial unique indexes keep one draft and one current version when two writes
race; the loser gets ``Conflict``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    AlcanceSGC, Document, EstadoAlcance, ProcesoOperacion, RoleEnum, aplicabilidad_alcance,
    alcance_lineas,
)
from . import audit, crud, fields, people, policy
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

RESOURCE = Resource.ORGANIZATION_CONTEXT
APPROVE_ROLES = frozenset({RoleEnum.ADMINISTRADOR})
E = EstadoAlcance

# Every requirement of clauses 4 to 10 an organization may declare applicable or
# not, at the level of ``docs/analisis-brechas-iso-9001.md``, with the Spanish
# titles of the official index of UNE-EN ISO 9001:2026.
CATALOGUE: tuple[tuple[str, str], ...] = (
    ("4.1", "Comprensión de la organización y de su contexto"),
    ("4.2", "Comprensión de las necesidades y expectativas de las partes interesadas"),
    ("4.3", "Determinación del alcance del sistema de gestión de la calidad"),
    ("4.4", "Sistema de gestión de la calidad"),
    ("5.1", "Liderazgo y compromiso"),
    ("5.2", "Política de la calidad"),
    ("5.3", "Roles, responsabilidades y autoridades"),
    ("6.1.1", "Determinación de riesgos y oportunidades"),
    ("6.1.2", "Acciones para abordar los riesgos"),
    ("6.1.3", "Acciones para abordar las oportunidades"),
    ("6.2", "Objetivos de la calidad y planificación para lograrlos"),
    ("6.3", "Planificación de cambios"),
    ("7.1.1", "Recursos: generalidades"),
    ("7.1.2", "Personas"),
    ("7.1.3", "Infraestructura"),
    ("7.1.4", "Ambiente para la operación de los procesos"),
    ("7.1.5", "Recursos de seguimiento y medición"),
    ("7.1.6", "Conocimientos de la organización"),
    ("7.2", "Competencia"),
    ("7.3", "Toma de conciencia"),
    ("7.4", "Comunicación"),
    ("7.5", "Información documentada"),
    ("8.1", "Planificación y control operacional"),
    ("8.2", "Requisitos para los productos y servicios"),
    ("8.3", "Diseño y desarrollo de los productos y servicios"),
    ("8.4", "Control de los procesos, productos y servicios suministrados externamente"),
    ("8.5.1", "Control de la producción y de la prestación del servicio"),
    ("8.5.2", "Identificación y trazabilidad"),
    ("8.5.3", "Propiedad perteneciente a los clientes o proveedores externos"),
    ("8.5.4", "Preservación"),
    ("8.5.5", "Actividades posteriores a la entrega"),
    ("8.5.6", "Control de los cambios"),
    ("8.6", "Liberación de los productos y servicios"),
    ("8.7", "Control de las salidas no conformes"),
    ("9.1", "Seguimiento, medición, análisis y evaluación"),
    ("9.2", "Auditoría interna"),
    ("9.3", "Revisión por la dirección"),
    ("10.1", "Mejora continua"),
    ("10.2", "No conformidad y acción correctiva"),
)

# The 2015 codes the 2026 catalogue retired, with the titles versions stored under them
# still show (6.1 became 6.1.1 to 6.1.3; 10.3 was absorbed by 10.1).
RETIRED_TITLES = {
    "6.1": "Acciones para abordar riesgos y oportunidades",
    "10.3": "Mejora continua",
}
# The 2015 titles of the codes the 2026 edition kept but renamed.
_LEGACY_TITLES = {
    "4.4": "Sistema de gestión de la calidad y sus procesos",
    "5.2": "Política",
    "5.3": "Roles, responsabilidades y autoridades en la organización",
    "6.3": "Planificación de los cambios",
    "8.5.1": "Control de la producción y de la provisión del servicio",
    "10.1": "Mejora: generalidades",
}


def _legacy_catalogue() -> tuple[tuple[str, str], ...]:
    """The catalogue as it was under the 2015 numbering, derived from ``CATALOGUE``."""
    rows: list[tuple[str, str]] = []
    for code, title in CATALOGUE:
        if code == "6.1.1":
            rows.append(("6.1", RETIRED_TITLES["6.1"]))
        elif code not in ("6.1.2", "6.1.3"):
            rows.append((code, _LEGACY_TITLES.get(code, title)))
    rows.append(("10.3", RETIRED_TITLES["10.3"]))
    return tuple(rows)


LEGACY_CATALOGUE = _legacy_catalogue()
_TITLES = dict(CATALOGUE)

TEXT_FIELDS = ("declaracion", "productos_servicios", "centros", "notas")
APPLICABILITY = "aplicabilidad"
PROCESSES, DOCUMENTS = "procesos", "documentos"
PRODUCT_LINES, SITE_LINES = "lineas_productos_servicios", "lineas_centros"
LINE_KINDS = {PRODUCT_LINES: "producto", SITE_LINES: "centro"}  # the ``alcance_lineas.tipo``
LINE_NAME_MAX = 200  # mirrors ``alcance_lineas.nombre``
MAX_LINES = 100
DRAFT_WRITABLE = frozenset({*TEXT_FIELDS, APPLICABILITY, PROCESSES, DOCUMENTS, *LINE_KINDS})
_ENTRY_KEYS = frozenset({"aplica", "justificacion"})

NOT_FOUND = "Versión del alcance no encontrada."
NOT_A_MAPPING = "Los datos deben ser un objeto con campos."
STATEMENT_REQUIRED = (
    "La primera versión del alcance necesita su declaración («declaracion»).")
ONE_DRAFT = ("Ya hay un borrador del alcance; modifícalo o elimínalo antes de empezar "
             "otro.")
IMMUTABLE = "Una versión vigente u obsoleta del alcance no se puede modificar."
NOT_A_DRAFT = "Solo se puede aprobar un borrador del alcance."
ONLY_DRAFTS_DELETED = (
    "Solo se puede eliminar un borrador del alcance; las versiones aprobadas se conservan.")
APPROVER_REQUIRED = (
    "Tu usuario no está vinculado a ninguna persona; vincúlalo para aprobar el alcance.")
APPLICABILITY_NOT_A_MAPPING = (
    "El campo «aplicabilidad» debe ser un objeto con un apartado por clave, p. ej. "
    '{"8.3": {"aplica": false, "justificacion": "…"}}.')
UNKNOWN_REQUIREMENTS = (
    "Apartados desconocidos en «aplicabilidad»: {codes}. Se admiten los del catálogo, "
    "de 4.1 a 10.2.")
ENTRY_NOT_A_MAPPING = (
    "El apartado {code} de «aplicabilidad» debe ser un objeto con «aplica» y "
    "«justificacion».")
BAD_FLAG = "«aplica» del apartado {code} debe ser verdadero o falso."
BAD_JUSTIFICATION = "«justificacion» del apartado {code} debe ser texto."
JUSTIFICATION_REQUIRED = "Justifica por qué no aplica el apartado {code} ({title})."
PROCESS_IDS = "El campo «procesos» debe ser una lista de identificadores de proceso."
DOCUMENT_IDS = "El campo «documentos» debe ser una lista de identificadores de documento."
UNKNOWN_PROCESSES = "Procesos desconocidos en «procesos»: {ids}."
UNKNOWN_DOCUMENTS = "Documentos desconocidos en «documentos»: {ids}."
LINES_NOT_A_LIST = "El campo «{key}» debe ser una lista de líneas."
LINE_NOT_AN_OBJECT = (
    "Cada línea de «{key}» debe ser un objeto con «nombre» y, si quieres, «descripcion».")
LINE_NAME_REQUIRED = "Cada línea de «{key}» necesita un nombre («nombre»)."
LINE_TOO_LONG = "El nombre de una línea de «{key}» no puede pasar de {max} caracteres."
LINE_NAME_SEPARATOR = (
    "El nombre de una línea de «{key}» no puede contener «|»; separa nombre y descripción "
    "con «descripcion».")
LINE_BREAK = (
    "El nombre y la descripción de una línea de «{key}» no pueden contener saltos de línea; "
    "cada línea se guarda en una sola fila.")
DUPLICATE_LINE = "La línea «{name}» está repetida en «{key}»."
TOO_MANY_LINES = "«{key}» admite como máximo {max} líneas."
BAD_FILTER = "El filtro «estado» no admite ese valor."
CONFLICT = "Otra versión del alcance ha cambiado a la vez; vuelve a intentarlo."

_READS = crud.Spec(
    model=AlcanceSGC,
    resource=RESOURCE,
    not_found=NOT_FOUND,
    fields=(),  # writes are bespoke (see ``DRAFT_WRITABLE``)
    order_by=(AlcanceSGC.version.desc(), AlcanceSGC.id.desc()),
)

Entries = dict[str, dict[str, Any]]  # {apartado: {"aplica": ..., "justificacion": ...}}


@dataclass(frozen=True)
class Requirement:
    """One requirement of the catalogue and whether it applies to a scope version."""

    apartado: str
    titulo: str
    aplica: bool
    justificacion: str | None


def catalogue() -> tuple[tuple[str, str], ...]:
    """The requirements a scope declares applicable or not: ``(code, title)``, in order."""
    return CATALOGUE


def may_approve(actor: Actor) -> bool:
    """Whether ``actor`` may approve a draft (role, scopes and channel)."""
    return (policy.can(actor, Action.UPDATE, RESOURCE) and actor.role in APPROVE_ROLES
            and actor.channel != "mcp")


# -- reads -----------------------------------------------------------------------------


def get(session: Session, actor: Actor, scope_id: Any) -> AlcanceSGC:
    """One version, or ``NotFound``."""
    policy.require(actor, Action.READ, RESOURCE)
    return _load(session, scope_id)


def current(session: Session, actor: Actor) -> AlcanceSGC | None:
    """The version in force (``vigente``), if any."""
    policy.require(actor, Action.READ, RESOURCE)
    return _in_state(session, E.vigente)


def draft(session: Session, actor: Actor) -> AlcanceSGC | None:
    """The version in preparation (``borrador``), if any."""
    policy.require(actor, Action.READ, RESOURCE)
    return _draft(session)


def history(session: Session, actor: Actor) -> list[AlcanceSGC]:
    """Every version, the newest first."""
    return crud.list_(_READS, session, actor)


def list_page(session: Session, actor: Actor, *, estado: Any = None, page: int = 1,
              per_page: int = crud.DEFAULT_PER_PAGE) -> tuple[list[AlcanceSGC], int]:
    """One page of ``history``, optionally of one ``estado`` (member or name), plus the total."""
    where = [] if not estado else [AlcanceSGC.estado == _state(estado)]
    return crud.list_page(_READS, session, actor, where, page=page, per_page=per_page)


def applicability(session: Session, actor: Actor, scope_id: Any) -> list[Requirement]:
    """The catalogue with whether each requirement applies to a version, in catalogue order."""
    found = get(session, actor, scope_id)
    stored = _stored(session, found.id)
    titles = dict(_layout(stored))
    return [Requirement(code, titles.get(code) or RETIRED_TITLES.get(code, code),
                        entry["aplica"], entry["justificacion"])
            for code, entry in _backfilled(stored).items()]


def applicability_for_edit(session: Session, actor: Actor, scope_id: Any) -> list[Requirement]:
    """The rows a draft's form edits: the current catalogue, in order.

    A draft that still stores 2015 codes shows what ``update_draft`` would convert
    it to (``_converted``); the draft itself changes only when it is written.
    """
    found = get(session, actor, scope_id)
    stored = _stored(session, found.id)
    entries = _backfilled(stored)
    if _is_legacy(stored):
        entries = _converted(entries)
    return [Requirement(code, title, entries[code]["aplica"], entries[code]["justificacion"])
            for code, title in CATALOGUE]


def applicability_of(session: Session, scope_id: int) -> Entries:
    """``{apartado: {"aplica", "justificacion"}}`` of a version, in catalogue order.

    Every requirement of the catalogue the version was written under is a key:
    one it does not store reads as applying, with no justification. A version
    stored with 2015 codes (6.1 or 10.3) reads against the 2015 catalogue, so it
    shows its own codes and no 2026 row it never stored. A stored code outside
    that catalogue comes last. For adapters that already read the version (no
    policy check of its own).
    """
    return _backfilled(_stored(session, scope_id))


def lines_of(session: Session, scope_id: int) -> dict[str, list[dict[str, Any]]]:
    """The lines of a version by list: ``{"lineas_productos_servicios": [...], "lineas_centros": [...]}``.

    Each line is ``{"nombre": ..., "descripcion": ...}`` (``descripcion`` may be ``None``), in
    the order they were given. For adapters that already read the version (no policy check of
    its own).
    """
    table = alcance_lineas
    rows = session.execute(select(table.c.tipo, table.c.nombre, table.c.descripcion)
                           .where(table.c.alcance_id == scope_id)
                           .order_by(table.c.tipo, table.c.posicion))
    kinds = {kind: key for key, kind in LINE_KINDS.items()}
    result: dict[str, list[dict[str, Any]]] = {key: [] for key in LINE_KINDS}
    for kind, name, description in rows:
        result[kinds[kind]].append({"nombre": name, "descripcion": description})
    return result


def applicability_errors(aplicabilidad: Mapping[str, Any]) -> dict[str, str]:
    """What ``update_draft`` would refuse in each requirement of ``aplicabilidad``.

    Each entry is checked alone against a requirement that applies, so give it
    whole (``aplica`` and ``justificacion``), as a form posts it. The result
    maps a code to its message and leaves the valid ones out; the write still
    decides. Raises ``ValidationError`` when ``aplicabilidad`` is not a mapping.
    """
    if not isinstance(aplicabilidad, Mapping):
        raise ValidationError(APPLICABILITY_NOT_A_MAPPING)
    errors: dict[str, str] = {}
    for code, change in aplicabilidad.items():
        try:
            _applied({APPLICABILITY: {code: change}}, {code: dict(_APPLIES)})
        except ValidationError as exc:
            errors[str(code)] = exc.message
    return errors


# -- writes ----------------------------------------------------------------------------


def new_draft(session: Session, actor: Actor, data: Mapping[str, Any] | None = None
              ) -> AlcanceSGC:
    """Start the next version as a copy of the current one, with ``data``'s changes.

    ``data`` takes the keys of ``update_draft``; without a current version every
    requirement applies and ``declaracion`` is required.

    Raises:
        PermissionDenied: The actor may not write the scope.
        ValidationError: Bad data, a draft already exists (``ONE_DRAFT``) or the
            first version has no statement (``STATEMENT_REQUIRED``).
        Conflict: A concurrent draft won the race (``CONFLICT``).
    """
    policy.require(actor, Action.CREATE, RESOURCE)
    data = {} if data is None else _mapping(data)
    fields.reject_unknown(data, DRAFT_WRITABLE)
    texts = _texts(data)
    covered, lines = _covered(session, data), _lines(data)
    if _draft(session) is not None:
        raise ValidationError(ONE_DRAFT)
    base = _in_state(session, E.vigente)
    if base is None:
        values: dict[str, Any] = dict.fromkeys(TEXT_FIELDS)
        entries = {code: {"aplica": True, "justificacion": None} for code, _ in CATALOGUE}
        covered = {PROCESSES: [], DOCUMENTS: []} | covered
        lines = {key: [] for key in LINE_KINDS} | lines
    else:
        values = {key: getattr(base, key) for key in TEXT_FIELDS}
        stored = _stored(session, base.id)
        copied = _backfilled(stored)
        if _is_legacy(stored):
            copied = _converted(copied)
        entries = {code: copied[code] for code, _ in CATALOGUE}
        covered = {PROCESSES: list(base.procesos), DOCUMENTS: list(base.documentos)} | covered
        lines = lines_of(session, base.id) | lines
    values |= texts
    entries = _applied(data, entries)
    if values["declaracion"] is None:
        raise ValidationError(STATEMENT_REQUIRED)
    last = session.scalar(select(func.max(AlcanceSGC.version))) or 0
    created = AlcanceSGC(version=last + 1, estado=E.borrador, procesos=covered[PROCESSES],
                         documentos=covered[DOCUMENTS], **values)
    stamp_created(created, actor)
    session.add(created)
    try:
        row = audit.record(session, actor, "create", created)  # flushes to obtain the id
    except IntegrityError as exc:  # a concurrent draft or version number
        raise Conflict(CONFLICT) from exc
    row.after = _snapshot(created, entries, lines)  # the row is still pending: add the rest
    session.execute(insert(aplicabilidad_alcance), [
        {"alcance_id": created.id, "apartado": code, **entry}
        for code, entry in entries.items()])
    _write_lines(session, created.id, lines)
    _flush(session)
    return created


def update_draft(session: Session, actor: Actor, scope_id: Any,
                 data: Mapping[str, Any]) -> AlcanceSGC:
    """Change a draft's texts and ``aplicabilidad``; a no-op writes nothing.

    Raises:
        PermissionDenied: The actor may not write the scope.
        NotFound: Unknown version.
        ValidationError: Bad data, or a current or obsolete version (``IMMUTABLE``).
    """
    policy.require(actor, Action.UPDATE, RESOURCE)
    data = _mapping(data)
    fields.reject_unknown(data, DRAFT_WRITABLE)
    found = _locked(session, scope_id)
    if found.estado is not E.borrador:
        raise ValidationError(IMMUTABLE)
    texts = _texts(data)
    stored = _stored(session, found.id)
    entries = _backfilled(stored)
    # The first write of the applicability of a draft with 2015 codes converts it (A23).
    converting = _is_legacy(stored) and bool(data.get(APPLICABILITY))
    wanted = _applied(data, _converted(entries) if converting else entries)
    changes = {key: value for key, value in texts.items() if getattr(found, key) != value}
    changed_entries = {code: entry for code, entry in wanted.items() if entries.get(code) != entry}
    covered, given_lines = _covered(session, data), _lines(data)
    current_lines = lines_of(session, found.id)
    changed_covered = {key: value for key, value in covered.items()
                       if _ids(value, key) != _ids(getattr(found, key), key)}
    changed_lines = {key: value for key, value in given_lines.items()
                     if value != current_lines[key]}
    if (not changes and not changed_entries and not converting and not changed_covered
            and not changed_lines):
        return found
    before = _snapshot(found, entries, current_lines)
    table = aplicabilidad_alcance
    if converting:
        session.execute(delete(table).where(table.c.alcance_id == found.id))
        stored = {}
    for code, entry in changed_entries.items():
        if code in stored:
            session.execute(update(table).where(table.c.alcance_id == found.id,
                                                table.c.apartado == code).values(**entry))
    missing = [code for code in wanted if code not in stored]  # backfilled: stored now
    if missing:
        session.execute(insert(table), [{"alcance_id": found.id, "apartado": code,
                                         **wanted[code]} for code in missing])
    for key, value in changes.items():
        setattr(found, key, value)
    for key, value in changed_covered.items():
        setattr(found, key, value)
    if changed_lines:
        _write_lines(session, found.id, changed_lines)
    stamp_updated(found, actor)
    audit.record(session, actor, "update", found, before=before,
                 after=_snapshot(found, wanted, current_lines | changed_lines))
    _flush(session)
    return found


def approve(session: Session, actor: Actor, scope_id: Any, *, today: date) -> AlcanceSGC:
    """Put a draft in force from ``today``; the current version becomes obsolete that day.

    Administrators only, never on the ``mcp`` channel. The approving person is
    the one linked to the acting user, who may be the draft's author.

    Raises:
        PermissionDenied: The actor may not approve.
        NotFound: Unknown version.
        ValidationError: Not a draft (``NOT_A_DRAFT``), or the acting user has
            no person (``APPROVER_REQUIRED``).
        ValueError: ``today`` is not a ``date`` (a programming error).
        Conflict: The database refused the change (``CONFLICT``).
    """
    if not may_approve(actor):
        raise PermissionDenied()
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError("The approval date must come from the adapter.")
    found = _locked(session, scope_id)
    if found.estado is not E.borrador:
        raise ValidationError(NOT_A_DRAFT)
    approver = people.of_user(session, actor.user_id)  # queries: before any change
    if approver is None:
        raise ValidationError(APPROVER_REQUIRED)
    previous = session.scalars(
        select(AlcanceSGC).where(AlcanceSGC.estado == E.vigente).with_for_update()
        .execution_options(populate_existing=True)).one_or_none()
    if previous is not None:  # first, so the two never hold "vigente" at once
        _change(session, actor, previous, estado=E.obsoleto, fecha_obsolescencia=today)
    _change(session, actor, found, estado=E.vigente, aprobado_por_id=approver,
            fecha_aprobacion=today)
    return found


def delete_draft(session: Session, actor: Actor, scope_id: Any) -> None:
    """Delete a draft and its applicability, keeping both in the audit row.

    Administrators and auditors (the scope's writers), never on the ``mcp`` channel.
    """
    policy.require(actor, Action.UPDATE, RESOURCE)
    if actor.channel == "mcp":
        raise PermissionDenied()  # an agent never deletes (OC4)
    found = _locked(session, scope_id)
    if found.estado is not E.borrador:
        raise ValidationError(ONLY_DRAFTS_DELETED)
    audit.record(session, actor, "delete", found,
                 before=_snapshot(found, applicability_of(session, found.id),
                                  lines_of(session, found.id)))
    table = aplicabilidad_alcance
    session.execute(delete(table).where(table.c.alcance_id == found.id))
    session.execute(delete(alcance_lineas).where(alcance_lineas.c.alcance_id == found.id))
    session.delete(found)  # its links go with it
    _flush(session)


# -- helpers ---------------------------------------------------------------------------

_APPLIES = {"aplica": True, "justificacion": None}  # a requirement a version does not store


def _stored(session: Session, scope_id: int) -> Entries:
    """The applicability rows a version stores, by code (no backfill, no order)."""
    table = aplicabilidad_alcance
    rows = session.execute(select(table.c.apartado, table.c.aplica, table.c.justificacion)
                           .where(table.c.alcance_id == scope_id))
    return {code: {"aplica": aplica, "justificacion": justificacion}
            for code, aplica, justificacion in rows}


def _is_legacy(stored: Entries) -> bool:
    """Whether a version stores a code the 2026 catalogue retired (6.1 or 10.3)."""
    return any(code in stored for code in RETIRED_TITLES)


def _layout(stored: Entries) -> tuple[tuple[str, str], ...]:
    """The catalogue a version reads against: the one it was written under."""
    return LEGACY_CATALOGUE if _is_legacy(stored) else CATALOGUE


def _backfilled(stored: Entries) -> Entries:
    """``stored`` in catalogue order with every missing requirement applying; others last."""
    entries = {code: dict(stored.get(code, _APPLIES)) for code, _ in _layout(stored)}
    return entries | {code: stored[code] for code in sorted(stored) if code not in entries}


def _converted(entries: Entries) -> Entries:
    """The 2026 rows of a version stored with 2015 codes (the mapping of A22).

    Each of 6.1.1 to 6.1.3 takes what 6.1 said. 10.1 applies when both 10.1 and
    10.3 did, keeping any justification either of them stored; otherwise it does
    not apply and keeps the justification of each of the two that did not. Kept
    justifications are joined by a newline, in code order. Every other code is
    kept, and a code the version does not store reads as applying.
    """
    def entry(code: str) -> dict[str, Any]:
        return dict(entries.get(code, _APPLIES))

    parts = [entry("10.1"), entry("10.3")]
    applies = all(part["aplica"] for part in parts)
    reasons = [part["justificacion"] for part in parts
               if part["justificacion"] and (applies or not part["aplica"])]
    merged = {"aplica": applies, "justificacion": "\n".join(reasons) or None}
    def converted(code: str) -> dict[str, Any]:
        if code == "10.1":
            return dict(merged)
        return entry("6.1" if code.startswith("6.1.") else code)

    return {code: converted(code) for code, _ in CATALOGUE}


def _mapping(data: Any) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    return data


def _texts(data: Mapping[str, Any]) -> dict[str, Any]:
    """The given texts, validated; ``declaracion`` is never blank."""
    return {key: fields.text(data, key, required=key == "declaracion", strip=False)
            for key in TEXT_FIELDS if key in data}


def _applied(data: Mapping[str, Any], entries: Entries) -> Entries:
    """``entries`` with ``data``'s ``aplicabilidad`` applied, every rule checked."""
    if APPLICABILITY not in data:
        return entries
    given = data[APPLICABILITY]
    if not isinstance(given, Mapping):
        raise ValidationError(APPLICABILITY_NOT_A_MAPPING)
    unknown = [code for code in given if code not in _TITLES]
    if unknown:
        raise ValidationError(UNKNOWN_REQUIREMENTS.format(codes=", ".join(map(str, unknown))))
    result = dict(entries)
    for code, change in given.items():
        if not isinstance(change, Mapping) or not set(change) <= _ENTRY_KEYS:
            raise ValidationError(ENTRY_NOT_A_MAPPING.format(code=code))
        entry = dict(result[code])
        if "aplica" in change:
            if not isinstance(change["aplica"], bool):
                raise ValidationError(BAD_FLAG.format(code=code))
            entry["aplica"] = change["aplica"]
        if "justificacion" in change:
            reason = change["justificacion"]
            if reason is not None and not isinstance(reason, str):
                raise ValidationError(BAD_JUSTIFICATION.format(code=code))
            # Blank is none; browser CRLF becomes LF so an unchanged edit is a no-op.
            entry["justificacion"] = fields.text({"justificacion": reason}, "justificacion")
        if not entry["aplica"] and entry["justificacion"] is None:
            raise ValidationError(JUSTIFICATION_REQUIRED.format(code=code,
                                                                title=_TITLES[code]))
        result[code] = entry
    return result


def _snapshot(found: AlcanceSGC, entries: Entries,
              lines: Mapping[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Column values plus ``aplicabilidad``, the links and the lines, as stored on audit rows."""
    return audit.snapshot(found) | {
        APPLICABILITY: entries, PROCESSES: found.proceso_ids, DOCUMENTS: found.documento_ids,
        **{key: list(value) for key, value in lines.items()}}


def _ids(records: Any, key: str) -> list[int]:
    """The ids of ``records`` (processes or documents), ascending."""
    return sorted(r.id_proceso if key == PROCESSES else r.id for r in records)


def _linked(session: Session, data: Mapping[str, Any], key: str, model: type, column: Any,
            shape: str, unknown: str) -> list[Any]:
    """The records ``data[key]`` names (``None`` means none), each of which must exist."""
    value = data[key]
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in value):
        raise ValidationError(shape)
    wanted = set(value)
    searchable = [item for item in wanted if people.is_db_id(item)]
    found = {getattr(record, column.key): record for record in session.scalars(
        select(model).where(column.in_(searchable)))} if searchable else {}
    missing = sorted(wanted - found.keys())
    if missing:
        raise ValidationError(unknown.format(ids=", ".join(map(str, missing))))
    return [found[item] for item in sorted(found)]


def _covered(session: Session, data: Mapping[str, Any]) -> dict[str, list[Any]]:
    """The processes and documents ``data`` names, as records, for the keys it gives."""
    result: dict[str, list[Any]] = {}
    if PROCESSES in data:
        result[PROCESSES] = _linked(session, data, PROCESSES, ProcesoOperacion,
                                    ProcesoOperacion.id_proceso, PROCESS_IDS, UNKNOWN_PROCESSES)
    if DOCUMENTS in data:
        result[DOCUMENTS] = _linked(session, data, DOCUMENTS, Document, Document.id,
                                    DOCUMENT_IDS, UNKNOWN_DOCUMENTS)
    return result


def _lines(data: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The lines ``data`` gives, validated, for the keys it gives (``None`` means none)."""
    result: dict[str, list[dict[str, Any]]] = {}
    for key in LINE_KINDS:
        if key not in data:
            continue
        given = data[key]
        if given is None:
            result[key] = []
            continue
        if not isinstance(given, (list, tuple)):
            raise ValidationError(LINES_NOT_A_LIST.format(key=key))
        if len(given) > MAX_LINES:
            raise ValidationError(TOO_MANY_LINES.format(key=key, max=MAX_LINES))
        lines: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in given:
            if not isinstance(item, Mapping) or not set(item) <= {"nombre", "descripcion"}:
                raise ValidationError(LINE_NOT_AN_OBJECT.format(key=key))
            name = item.get("nombre")
            if not isinstance(name, str) or not name.strip():
                raise ValidationError(LINE_NAME_REQUIRED.format(key=key))
            name = name.strip()
            if len(name) > LINE_NAME_MAX:
                raise ValidationError(LINE_TOO_LONG.format(key=key, max=LINE_NAME_MAX))
            if "|" in name:  # the web box reads ``nombre | descripción``
                raise ValidationError(LINE_NAME_SEPARATOR.format(key=key))
            if name.casefold() in seen:
                raise ValidationError(DUPLICATE_LINE.format(key=key, name=name))
            seen.add(name.casefold())
            description = fields.text(
                {"descripcion": item.get("descripcion")}, "descripcion", strip=False)
            if any(char in text for text in (name, description or "") for char in "\r\n"):
                raise ValidationError(LINE_BREAK.format(key=key))  # the web box is one row a line
            lines.append({"nombre": name, "descripcion": description})
        result[key] = lines
    return result


def _write_lines(session: Session, scope_id: int, lines: Mapping[str, list[dict[str, Any]]]) -> None:
    """Replace the lists in ``lines`` (by key) with the given lines, numbered from 1."""
    for key, given in lines.items():
        kind = LINE_KINDS[key]
        session.execute(delete(alcance_lineas).where(alcance_lineas.c.alcance_id == scope_id,
                                                     alcance_lineas.c.tipo == kind))
        if given:
            session.execute(insert(alcance_lineas), [
                {"alcance_id": scope_id, "tipo": kind, "posicion": position, **line}
                for position, line in enumerate(given, start=1)])


def _change(session: Session, actor: Actor, found: AlcanceSGC, **values: Any) -> None:
    """Set ``values`` on a version, then stamp, audit and flush it."""
    before = audit.snapshot(found)
    for key, value in values.items():
        setattr(found, key, value)
    stamp_updated(found, actor)
    audit.record(session, actor, "update", found, before=before)
    _flush(session)


def _load(session: Session, scope_id: Any) -> AlcanceSGC:
    found = session.get(AlcanceSGC, scope_id) if people.is_db_id(scope_id) else None
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _locked(session: Session, scope_id: Any) -> AlcanceSGC:
    """The version loaded afresh with its row locked (``FOR UPDATE``), or ``NotFound``."""
    found = None
    if people.is_db_id(scope_id):
        found = session.scalars(
            select(AlcanceSGC).where(AlcanceSGC.id == scope_id).with_for_update()
            .execution_options(populate_existing=True)).one_or_none()
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _in_state(session: Session, estado: EstadoAlcance) -> AlcanceSGC | None:
    return session.scalars(select(AlcanceSGC).where(AlcanceSGC.estado == estado)).one_or_none()


def _draft(session: Session) -> AlcanceSGC | None:
    return _in_state(session, E.borrador)


def _state(value: Any) -> EstadoAlcance:
    """A filter value given as the member or its name."""
    try:
        return fields.enum_member({"estado": value}, "estado", EstadoAlcance)
    except ValidationError:
        raise ValidationError(BAD_FILTER) from None


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as exc:
        raise Conflict(CONFLICT) from exc
