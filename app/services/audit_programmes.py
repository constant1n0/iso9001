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

"""Yearly internal audit programmes (``ProgramaAuditoria``, ISO 9001 clause 9.2.2).

Decisions AP1 and AP7 of ``audit-programme``. Programmes share the ``AUDITS``
policy resource: administrators and auditors read, create and update,
administrators delete, and the ``mcp`` channel never deletes. One programme
per year (2000-2100), with objectives and scope; it starts as ``borrador``.

- ``approve`` is for administrators only and never on the ``mcp`` channel: it
  moves a draft to ``aprobado`` with the adapter's date and an active approving
  person.
- The year of an approved programme never changes, nor does that of a draft
  that already has audits (each audit's date falls in its programme's year,
  see ``audits``).
- A programme with audits cannot be deleted (``Conflict``).

The processes a programme covers (ISO 9001 9.2.2 a, decision D6 of ``quality-hardening``) are
its lines (``ProgramaProceso``): one per process, with the audit frequency, the method and why the
process matters (``importancia``, up to 1000 characters). Lines follow the programme's own edit
rules, and the only thing an approved programme locks is its year, so they stay editable in both
states. ``add_line``, ``update_line`` and ``remove_line`` write them one at a time (policy
``UPDATE`` of ``AUDITS``; the programme row is locked first, each line has its own audit row), and
the ``lineas`` field of ``create`` and ``update`` replaces the whole set, keyed by process id, for
the MCP tools. ``coverage`` reads, for each line, the audits of the programme that cite its
process. Deleting a programme deletes its lines first.

Like every service this module flushes and never commits, writes an audit row
next to each change, and an update that changes nothing writes nothing.
Programme rows are locked (``FOR UPDATE``) before they change.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from functools import partial
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    Auditoria, EstadoAuditoriaEnum, EstadoProgramaAuditoria, FrecuenciaAuditoria, MetodoAuditoria, ProcesoOperacion,
    ProgramaAuditoria, ProgramaProceso, RoleEnum, auditoria_procesos,
)
from . import audit, crud, fields, people, policy
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

ANIO_MIN, ANIO_MAX = 2000, 2100  # mirrors ``ck_programas_auditoria_anio``
LINES = "lineas"  # the MCP field that replaces the programme's lines, keyed by process id
WRITABLE_FIELDS = frozenset({"anio", "objetivos", "alcance", LINES})
REQUIRED_ON_CREATE = frozenset({"anio", "objetivos", "alcance"})
IMPORTANCIA_MAX = 1000  # mirrors ProgramaProceso.importancia
APPROVE_ROLES = frozenset({RoleEnum.ADMINISTRADOR})

NOT_FOUND = "Programa de auditoría no encontrado."
NOT_A_MAPPING = "Los datos deben ser un objeto con campos."
YEAR_RANGE = f"El año del programa debe ser un número entre {ANIO_MIN} y {ANIO_MAX}."
YEAR_LOCKED = "El año de un programa aprobado no se puede cambiar."
YEAR_HAS_AUDITS = "No se puede cambiar el año de un programa que ya tiene auditorías."
HAS_AUDITS = "No se puede eliminar un programa que tiene auditorías; quítalas antes."
NOT_DRAFT = "Solo se puede aprobar un programa en borrador."
APPROVER_REQUIRED = "Indica la persona que aprueba el programa."
DUPLICATE = "Ya existe un programa de auditoría para ese año."
LINE_NOT_FOUND = "Proceso del programa no encontrado."
REPLACED_LINE_REASON = "Proceso retirado al modificar el programa."
UNKNOWN_PROCESS = "El campo «proceso_id» no corresponde a ningún proceso."
LINE_DUPLICATE = "Ese proceso ya está en el programa."
LINE_PROCESS_FIXED = "El proceso de una línea no se puede cambiar: quita la línea y añade otra."
LINES_SHAPE = (
    "El campo «lineas» debe ser un objeto cuyas claves son identificadores de proceso y cuyos "
    "valores son objetos con «frecuencia», «metodo» e «importancia»."
)
APPROVE_CONFLICT = (
    "No se ha podido aprobar el programa porque sus datos han cambiado entretanto; "
    "vuelve a intentarlo."
)

_READS = crud.Spec(
    model=ProgramaAuditoria,
    resource=Resource.AUDITS,
    not_found=NOT_FOUND,
    fields=(),  # writes are bespoke (see ``WRITABLE_FIELDS``)
    order_by=(ProgramaAuditoria.anio.desc(), ProgramaAuditoria.id.desc()),
)

get = partial(crud.get, _READS)


def _conditions(anio: int | None, estado: EstadoProgramaAuditoria | None) -> list[Any]:
    """The filters shared by ``list_`` and ``list_page``; they combine with AND."""
    where: list[Any] = []
    if anio is not None:
        where.append(ProgramaAuditoria.anio == anio)
    if estado is not None:
        where.append(ProgramaAuditoria.estado == estado)
    return where


def list_(
    session: Session,
    actor: Actor,
    *,
    anio: int | None = None,
    estado: EstadoProgramaAuditoria | None = None,
) -> list[ProgramaAuditoria]:
    """Programmes, newest year first."""
    return crud.list_(_READS, session, actor, _conditions(anio, estado))


def list_page(
    session: Session,
    actor: Actor,
    *,
    anio: int | None = None,
    estado: EstadoProgramaAuditoria | None = None,
    page: int = 1,
    per_page: int = crud.DEFAULT_PER_PAGE,
) -> tuple[list[ProgramaAuditoria], int]:
    """One page in the ``list_`` order plus the total matching the same filters."""
    return crud.list_page(_READS, session, actor, _conditions(anio, estado),
                          page=page, per_page=per_page)


def lock(session: Session, programme_id: int) -> ProgramaAuditoria:
    """Load a programme afresh with its row locked (``FOR UPDATE``), or raise ``NotFound``.

    The lock lasts until the adapter ends the transaction; SQLite ignores it.
    """
    found = None
    if people.is_db_id(programme_id):
        found = session.scalars(
            select(ProgramaAuditoria).where(ProgramaAuditoria.id == programme_id)
            .with_for_update().execution_options(populate_existing=True)
        ).one_or_none()
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def create(session: Session, actor: Actor, data: Mapping[str, Any]) -> ProgramaAuditoria:
    """Create a draft programme; year, objectives and scope are required.

    ``lineas`` may give its first lines (see the module docstring).
    """
    policy.require(actor, Action.CREATE, Resource.AUDITS)
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.require_keys(data, REQUIRED_ON_CREATE)
    values = _clean(data)
    wanted = _wanted_lines(data)
    _ensure_year_free(session, values["anio"])
    created = ProgramaAuditoria(estado=EstadoProgramaAuditoria.borrador, **values)
    stamp_created(created, actor)
    session.add(created)
    try:
        audit.record(session, actor, "create", created)  # flushes to obtain the id
    except IntegrityError as exc:  # a concurrent programme for the same year
        raise Conflict(DUPLICATE) from exc
    if wanted:
        _replace_lines(session, actor, created, wanted)
    return created


def update(
    session: Session, actor: Actor, programme_id: int, data: Mapping[str, Any]
) -> ProgramaAuditoria:
    """Apply the given fields; the year is locked once approved or once it has audits.

    ``lineas`` replaces the programme's lines (see the module docstring); both states accept it.
    """
    policy.require(actor, Action.UPDATE, Resource.AUDITS)
    found = lock(session, programme_id)
    values = _clean(data)
    wanted = _wanted_lines(data)
    changes = {key: value for key, value in values.items() if getattr(found, key) != value}
    if not changes and wanted is None:
        return found
    if "anio" in changes:
        if found.estado is EstadoProgramaAuditoria.aprobado:
            raise ValidationError(YEAR_LOCKED)
        if _has_audits(session, found.id):
            raise ValidationError(YEAR_HAS_AUDITS)
        _ensure_year_free(session, changes["anio"], own_id=found.id)
    if changes:
        _change(session, actor, found, DUPLICATE, **changes)
    if wanted is not None:
        _replace_lines(session, actor, found, wanted)
    return found


def delete(session: Session, actor: Actor, programme_id: int) -> None:
    """Hard-delete a programme without audits, keeping its full snapshot in the audit log.

    Its lines go first, each with its own audit row. An audit committed after the check meets
    the foreign key at the flush.
    """
    policy.require(actor, Action.DELETE, Resource.AUDITS)
    found = lock(session, programme_id)
    if _has_audits(session, found.id):
        raise Conflict(HAS_AUDITS)
    for line in _lines(session, found.id):
        _remove_line(session, actor, line)
    audit.record(session, actor, "delete", found)
    session.delete(found)
    _flush(session, HAS_AUDITS)


def approve(
    session: Session, actor: Actor, programme_id: int, *, aprobado_por_id: int | None,
    today: date,
) -> ProgramaAuditoria:
    """Approve a draft programme; administrators only, never through the ``mcp`` channel.

    Args:
        aprobado_por_id: The approving person (an active ``personas`` id).
        today: The approval date to record (the adapter's local date).

    Raises:
        PermissionDenied: The actor may not approve programmes.
        NotFound: Unknown programme.
        ValidationError: The programme is not a draft, or the approving
            person is missing, unknown or inactive.
        ValueError: ``today`` is not a ``date`` (a programming error).
        Conflict: The database refused the approval, e.g. the approving
            person was deleted meanwhile (``APPROVE_CONFLICT``).
    """
    policy.require(actor, Action.UPDATE, Resource.AUDITS)
    if actor.role not in APPROVE_ROLES or actor.channel == "mcp":
        raise PermissionDenied()
    found = lock(session, programme_id)
    if found.estado is not EstadoProgramaAuditoria.borrador:
        raise ValidationError(NOT_DRAFT)
    approver = people.reference(session, {"aprobado_por_id": aprobado_por_id}, "aprobado_por_id")
    if approver is None:
        raise ValidationError(APPROVER_REQUIRED)
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError("The approval date must come from the adapter.")
    _change(session, actor, found, APPROVE_CONFLICT, estado=EstadoProgramaAuditoria.aprobado,
            aprobado_en=today, aprobado_por_id=approver)
    return found


def _clean(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the keys present in ``data`` and return the normalized values."""
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.reject_unknown(data, WRITABLE_FIELDS)
    values: dict[str, Any] = {}
    if "anio" in data:
        anio = data["anio"]
        if not isinstance(anio, int) or isinstance(anio, bool) or not ANIO_MIN <= anio <= ANIO_MAX:
            raise ValidationError(YEAR_RANGE)
        values["anio"] = anio
    for key in ("objetivos", "alcance"):
        if key in data:
            values[key] = fields.text(data, key, required=True)
    return values


def _process_exists(session: Session, key: str, value: int, current: int | None) -> None:
    """A ``crud.Field.check``: the process exists; it is read under a key-share lock."""
    if value == current:
        return
    if not people.is_db_id(value):
        raise ValidationError(UNKNOWN_PROCESS)
    crud.lock_cited(session, ProcesoOperacion.id_proceso, value, UNKNOWN_PROCESS)


def _member(enum_cls: type) -> Any:
    """A ``crud.Field`` validator for a required member of ``enum_cls`` (or its name)."""
    return lambda data, key: fields.enum_member(data, key, enum_cls)


LINE_SPEC = crud.Spec(
    model=ProgramaProceso,
    resource=Resource.AUDITS,
    not_found=LINE_NOT_FOUND,
    fields=(
        crud.Field("programa_id", partial(fields.integer, required=True), required=True),
        crud.Field("proceso_id", partial(fields.integer, required=True), required=True,
                   check=_process_exists),
        crud.Field("frecuencia", _member(FrecuenciaAuditoria), required=True),
        crud.Field("metodo", _member(MetodoAuditoria), required=True),
        crud.Field("importancia",
                   partial(fields.text, required=True, max_length=IMPORTANCIA_MAX),
                   required=True),
    ),
    order_by=(ProgramaProceso.id,),
    conflict=LINE_DUPLICATE,
)
LINE_FIELDS = frozenset({"proceso_id", "frecuencia", "metodo", "importancia"})


@dataclass(frozen=True)
class LineCoverage:
    """A planned process line, its process and the programme's audits that cite the process."""

    linea: ProgramaProceso
    proceso: ProcesoOperacion
    auditorias: list[Auditoria]


def _lines(session: Session, programme_id: int) -> list[ProgramaProceso]:
    """The programme's lines in creation order (no policy check: the caller read the programme)."""
    return list(session.scalars(
        select(ProgramaProceso).where(ProgramaProceso.programa_id == programme_id)
        .order_by(ProgramaProceso.id)))


def lines_of(session: Session, programme_id: int) -> list[ProgramaProceso]:
    """The lines of a programme the caller has already read, in creation order."""
    return _lines(session, programme_id)


def coverage(session: Session, actor: Actor, programme_id: int) -> list[LineCoverage]:
    """Each line of the programme with the audits of the programme that cite its process.

    Lines are ordered by process name; audits by date. A cancelled audit covers nothing, and
    a line with no audits is not covered yet. Read grant of ``AUDITS``; ``NotFound`` for an
    unknown programme.
    """
    get(session, actor, programme_id)
    rows = session.execute(
        select(ProgramaProceso, ProcesoOperacion)
        .join(ProcesoOperacion, ProcesoOperacion.id_proceso == ProgramaProceso.proceso_id)
        .where(ProgramaProceso.programa_id == programme_id)
    ).all()
    audits_by_process: dict[int, list[Auditoria]] = {}
    for process_id, found in session.execute(
        select(auditoria_procesos.c.proceso_id, Auditoria)
        .join(Auditoria, Auditoria.id == auditoria_procesos.c.auditoria_id)
        .where(Auditoria.programa_id == programme_id,
               Auditoria.estado != EstadoAuditoriaEnum.CANCELADA)
        .order_by(Auditoria.fecha, Auditoria.id)
    ):
        audits_by_process.setdefault(process_id, []).append(found)
    covered = [LineCoverage(line, process, audits_by_process.get(process.id_proceso, []))
               for line, process in rows]
    return sorted(covered, key=lambda c: (c.proceso.proceso.casefold(), c.linea.id))


def _line(session: Session, programme_id: int, line_id: int) -> ProgramaProceso:
    """The line, or ``NotFound`` when it belongs to another programme."""
    found = session.get(ProgramaProceso, line_id) if people.is_db_id(line_id) else None
    if found is None or found.programa_id != programme_id:
        raise NotFound(LINE_NOT_FOUND)
    return found


def get_line(session: Session, actor: Actor, programme_id: int, line_id: int) -> ProgramaProceso:
    """One line of a programme, or ``NotFound``."""
    get(session, actor, programme_id)
    return _line(session, programme_id, line_id)


def add_line(session: Session, actor: Actor, programme_id: int,
             data: Mapping[str, Any]) -> ProgramaProceso:
    """Add a process to the programme; process, frequency, method and importance are required.

    A process the programme already has is a ``Conflict`` (``LINE_DUPLICATE``).
    """
    policy.require(actor, Action.UPDATE, Resource.AUDITS)
    found = lock(session, programme_id)
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.reject_unknown(data, LINE_FIELDS)
    process_id = data.get("proceso_id")
    if people.is_db_id(process_id) and session.scalar(select(exists().where(
            ProgramaProceso.programa_id == found.id, ProgramaProceso.proceso_id == process_id))):
        raise Conflict(LINE_DUPLICATE)
    return crud.create(LINE_SPEC, session, actor, dict(data) | {"programa_id": found.id})


def update_line(session: Session, actor: Actor, programme_id: int, line_id: int,
                data: Mapping[str, Any]) -> ProgramaProceso:
    """Change the frequency, method or importance of a line; its process never changes."""
    policy.require(actor, Action.UPDATE, Resource.AUDITS)
    lock(session, programme_id)
    line = _line(session, programme_id, line_id)
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.reject_unknown(data, LINE_FIELDS)
    if "proceso_id" in data and data["proceso_id"] != line.proceso_id:
        raise ValidationError(LINE_PROCESS_FIXED)
    return crud.update(LINE_SPEC, session, actor, line.id,
                       {key: value for key, value in data.items() if key != "proceso_id"})


def remove_line(session: Session, actor: Actor, programme_id: int, line_id: int) -> None:
    """Remove a process from the programme, keeping its snapshot in the audit log."""
    policy.require(actor, Action.UPDATE, Resource.AUDITS)
    lock(session, programme_id)
    _remove_line(session, actor, _line(session, programme_id, line_id))


def _remove_line(session: Session, actor: Actor, line: ProgramaProceso,
                 reason: str | None = None) -> None:
    """Delete one line; ``reason`` defaults to the actor's (a delete needs one)."""
    audit.record(session, actor, "delete", line, reason=reason)
    session.delete(line)
    _flush(session, LINE_NOT_FOUND)


def _wanted_lines(data: Mapping[str, Any]) -> dict[int, dict[str, Any]] | None:
    """The lines ``data["lineas"]`` asks for, by process id; ``None`` when it is absent.

    A value is a mapping of some of ``frecuencia``, ``metodo`` and ``importancia``; the
    values themselves are validated when each line is written.
    """
    if not isinstance(data, Mapping) or LINES not in data:
        return None
    given = data[LINES]
    if given is None:
        return {}
    if not isinstance(given, Mapping):
        raise ValidationError(LINES_SHAPE)
    wanted: dict[int, dict[str, Any]] = {}
    for key, value in given.items():
        text_key = key if isinstance(key, str) else str(key) if isinstance(key, int) else ""
        if not text_key.isascii() or not text_key.isdigit() or not isinstance(value, Mapping):
            raise ValidationError(LINES_SHAPE)
        process_id = int(text_key)
        # "01" and "1", or 1 and "1", would name one process twice and one value would be lost.
        if str(process_id) != text_key or process_id in wanted:
            raise ValidationError(LINES_SHAPE)
        fields.reject_unknown(value, LINE_FIELDS - {"proceso_id"})
        wanted[process_id] = dict(value)
    return wanted


def _replace_lines(session: Session, actor: Actor, programme: ProgramaAuditoria,
                   wanted: dict[int, dict[str, Any]]) -> None:
    """Make the programme's lines the ones in ``wanted``: add, change and remove as needed."""
    current = {line.proceso_id: line for line in _lines(session, programme.id)}
    for process_id, line in current.items():
        if process_id not in wanted:
            _remove_line(session, actor, line, audit.reason_or(actor, REPLACED_LINE_REASON))
    for process_id in sorted(wanted):
        if process_id in current:
            crud.update(LINE_SPEC, session, actor, current[process_id].id, wanted[process_id])
        else:
            crud.create(LINE_SPEC, session, actor,
                        wanted[process_id] | {"programa_id": programme.id, "proceso_id": process_id})


def _change(session: Session, actor: Actor, found: ProgramaAuditoria, conflict: str,
            **changes: Any) -> None:
    """Apply ``changes`` with stamps and an audit row; ``conflict`` names a refused flush."""
    before = audit.snapshot(found)
    for key, value in changes.items():
        setattr(found, key, value)
    stamp_updated(found, actor)
    audit.record(session, actor, "update", found, before=before)
    _flush(session, conflict)


def _ensure_year_free(session: Session, anio: int, own_id: int | None = None) -> None:
    query = select(ProgramaAuditoria.id).where(ProgramaAuditoria.anio == anio)
    if own_id is not None:
        query = query.where(ProgramaAuditoria.id != own_id)
    if session.scalar(query) is not None:
        raise Conflict(f"Ya existe un programa de auditoría para {anio}.")


def _has_audits(session: Session, programme_id: int) -> bool:
    return bool(session.scalar(select(exists().where(Auditoria.programa_id == programme_id))))


def _flush(session: Session, message: str | None) -> None:
    try:
        session.flush()
    except IntegrityError as exc:
        raise Conflict(message) from exc
