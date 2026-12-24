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

"""Roles and responsibilities (``RolResponsabilidad``, ISO 9001 clause 5.3) on the CRUD helper.

Serves the JSON register and the role pages. ``rol`` is unique: a duplicate
raises ``Conflict``. A role records its responsibilities, its authorities and
the role it reports to (``reporta_a_id``, decision PR3 of
``process-role-registers``): that role must exist and may be neither the role
itself nor one that already reports to it, directly or not, so the reporting
line never forms a cycle (``ValidationError``). ``holders`` gathers the people
holding a role and its competence requirements.

A role that competence requirements cite cannot be deleted (``Conflict`` with
``IN_USE``), nor one that awareness sessions (``awareness_roles``) or QMS changes
(``cambio_roles``) cite (``CITED_AS_EVIDENCE``), nor one that other roles report
to (``HAS_SUBORDINATES``); the people holding a deleted role simply lose it.
The foreign keys are ``ON DELETE RESTRICT``, which SQLite only enforces on
request, hence the explicit checks;
one added after the check meets the foreign key at the flush, with the same
message when the database names it (PostgreSQL) and ``IN_USE`` otherwise.

Decision D12 of ``quality-hardening`` adds the processes a role is responsible for
(``procesos``, a list of process ids that replaces the current ones; ``rol_procesos``) and
its responsibilities and authorities as ordered list items (``lista_responsabilidades`` and
``lista_autoridades``, lists of texts of at most ``ITEM_MAX`` characters that replace the
current ones; ``rol_elementos``). The old free-text columns ``responsabilidades`` and
``autoridades`` stay as they were, for roles written before the items existed; the screens
show them read-only and so do the service and MCP (decision D3, as ``accion_correctiva``):
a write that sends a value other than the stored one is refused with ``LEGACY_TEXT``,
while repeating it unchanged (line breaks normalised) or omitting it is accepted. Neither table has an audit row of its own: the audit rows of a role carry
the three lists next to the columns. A role that cites processes cannot be deleted
(``HAS_PROCESSES``); its items go with it.

``lock_existing`` is how a new citation of a role checks that it exists: it
takes a key-share lock, so a concurrent delete either waits for the citation
(and then refuses) or has committed first (and the citation is refused).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any

from sqlalchemy import delete as sql_delete
from sqlalchemy import exists, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    CompetenceRequirement, Person, ProcesoOperacion, RolResponsabilidad, awareness_roles,
    cambio_roles, rol_elementos, rol_procesos,
)
from . import audit, competence, crud, fields, people, policy
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, NotFound, ValidationError
from .policy import Action, Resource

ROL_MAX = 50  # mirrors RolResponsabilidad.rol
ITEM_MAX = 500  # mirrors ``rol_elementos.texto``
MAX_ITEMS = 50
PROCESSES, RESPONSIBILITIES, AUTHORITIES = "procesos", "lista_responsabilidades", "lista_autoridades"
ITEM_KINDS = {RESPONSIBILITIES: "responsabilidad", AUTHORITIES: "autoridad"}  # ``rol_elementos.tipo``
LINK_KEYS = (PROCESSES, RESPONSIBILITIES, AUTHORITIES)
LEGACY_TEXT_KEYS = ("responsabilidades", "autoridades")  # read-only free text (D3)
LEGACY_TEXT = (
    "Las responsabilidades y las autoridades en texto libre son un campo heredado y ya no se "
    "modifican: escríbelas como elementos."
)
NOT_A_MAPPING = "Los datos deben ser un objeto con campos."
PROCESS_IDS = "El campo «procesos» debe ser una lista de identificadores de proceso."
UNKNOWN_PROCESSES = "Procesos desconocidos en «procesos»: {ids}."
ITEMS_NOT_A_LIST = "El campo «{key}» debe ser una lista de textos."
ITEM_REQUIRED = "Cada elemento de «{key}» necesita un texto."
ITEM_TOO_LONG = "Un elemento de «{key}» no puede pasar de {max} caracteres."
TOO_MANY_ITEMS = "«{key}» admite como máximo {max} elementos."
HAS_PROCESSES = (
    "No se puede eliminar un rol que tiene procesos asignados; quítalos antes."
)
IN_USE = (
    "No se puede eliminar un rol que citan requisitos de competencia; "
    "elimínalos o asígnalos a otro rol antes."
)
CITED_AS_EVIDENCE = (
    "No se puede eliminar un rol que citan sesiones de sensibilización o cambios del SGC: "
    "quita la cita de las sesiones en borrador y de los cambios que aún se pueden editar; "
    "las sesiones cerradas y los demás cambios la conservan como evidencia."
)
HAS_SUBORDINATES = (
    "No se puede eliminar un rol al que reportan otros roles; "
    "cambia antes a quién reportan."
)
REPORTS_TO_ITSELF = "Un rol no puede reportar a sí mismo."
UNKNOWN_ROLE = "El campo «{key}» no corresponde a ningún rol."  # the id names no stored role
REPORTING_CYCLE = (
    "La línea de reporte no puede formar un ciclo: ese rol ya reporta, "
    "directa o indirectamente, a este."
)


def _role_exists(session: Session, key: str, value: int | None, current: int | None) -> None:
    """A ``crud.Field.check`` refusing a role id that does not exist."""
    if value is None or value == current:
        return
    if not people.is_db_id(value) or session.get(RolResponsabilidad, value) is None:
        raise ValidationError(UNKNOWN_ROLE.format(key=key))


def _top_management(data, key):
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError('El campo «alta_direccion» debe ser verdadero o falso.')
    return value


_TEXT = partial(fields.text, strip=False)

SPEC = crud.Spec(
    model=RolResponsabilidad,
    resource=Resource.ROLES_RESPONSIBILITIES,
    not_found="Rol y responsabilidad no encontrado.",
    fields=(
        crud.Field("rol", partial(fields.text, required=True, max_length=ROL_MAX), required=True),
        crud.Field("compromiso_calidad", fields.boolean),
        crud.Field("alta_direccion", _top_management),
        crud.Field("descripcion_politica_calidad", _TEXT),
        crud.Field("responsabilidades", _TEXT),  # legacy: read-only, see ``_check_legacy_text``
        crud.Field("autoridades", _TEXT),
        crud.Field("reporta_a_id", fields.integer, check=_role_exists),
    ),
    order_by=(RolResponsabilidad.id_rol,),
    conflict="Ya existe un rol con ese nombre.",
)

# The writable columns plus the link lists; the MCP registry mirrors both. The legacy free
# text is accepted only unchanged and is not listed.
WRITABLE_FIELDS = (SPEC.writable - set(LEGACY_TEXT_KEYS)) | set(LINK_KEYS)
REQUIRED_ON_CREATE = frozenset(f.name for f in SPEC.fields if f.required)

get = partial(crud.get, SPEC)
list_page = partial(crud.list_page, SPEC)


@dataclass(frozen=True)
class Holders:
    """Who holds a role and what it requires (clauses 5.3 and 7.2)."""

    personas: list[Person]  # by name then id, inactive people included
    requisitos: list[CompetenceRequirement]  # in the competence register's order


def holders(session: Session, actor: Actor, rol_id: int) -> Holders:
    """The people holding a role and its competence requirements (PR3).

    ``NotFound`` for an unknown role; needs the read grant of roles, people
    and competence.
    """
    found = get(session, actor, rol_id)
    return Holders(
        personas=people.list_(session, actor, rol_id=found.id_rol),
        requisitos=competence.requirements.list_(session, actor, rol_id=found.id_rol),
    )


def items_of(session: Session, rol_id: int) -> dict[str, list[str]]:
    """The responsibilities and the authorities of a role as ordered lists, by list key.

    No policy check: for adapters that already read the role.
    """
    table = rol_elementos
    kinds = {kind: key for key, kind in ITEM_KINDS.items()}
    result: dict[str, list[str]] = {key: [] for key in ITEM_KINDS}
    if not people.is_db_id(rol_id):
        return result
    for kind, text in session.execute(select(table.c.tipo, table.c.texto)
                                      .where(table.c.rol_id == rol_id)
                                      .order_by(table.c.tipo, table.c.posicion)):
        result[kinds[kind]].append(text)
    return result


def for_process(session: Session, actor: Actor, process_id: Any) -> list[RolResponsabilidad]:
    """The roles responsible for a process, by name; read grant of roles."""
    policy.require(actor, Action.READ, SPEC.resource)
    if not people.is_db_id(process_id):
        return []
    return list(session.scalars(select(RolResponsabilidad).where(
        RolResponsabilidad.procesos.any(ProcesoOperacion.id_proceso == process_id))
        .order_by(RolResponsabilidad.rol, RolResponsabilidad.id_rol)))


def create(session: Session, actor: Actor, data: Mapping[str, Any]) -> RolResponsabilidad:
    """Create a role; only ``rol`` is required. A new role has nobody below it: no cycle."""
    policy.require(actor, Action.CREATE, SPEC.resource)
    columns, links = _split(session, data, None)
    fields.require_keys(columns, REQUIRED_ON_CREATE)
    created = RolResponsabilidad(**_clean(session, columns, None), procesos=links.get(
        PROCESSES, []))
    stamp_created(created, actor)
    session.add(created)
    try:
        row = audit.record(session, actor, "create", created)  # flushes to obtain the id
    except IntegrityError as exc:
        raise Conflict(SPEC.conflict) from exc
    items = {key: links.get(key, []) for key in ITEM_KINDS}
    row.after = _snapshot(created, created.proceso_ids, items)  # still pending: set it now
    _write_items(session, created.id_rol, items)
    return created


def update(session: Session, actor: Actor, rol_id: int,
           data: Mapping[str, Any]) -> RolResponsabilidad:
    """Apply the given fields; a new ``reporta_a_id`` may not close a cycle.

    Each link list given replaces the current one.
    """
    policy.require(actor, Action.UPDATE, SPEC.resource)
    # Serialize flag changes with leadership recording, including cached identities.
    found = session.scalar(select(RolResponsabilidad).where(
        RolResponsabilidad.id_rol == rol_id).with_for_update()
        .execution_options(populate_existing=True)) if people.is_db_id(rol_id) else None
    if found is None:
        raise NotFound(SPEC.not_found)
    if isinstance(data, Mapping) and "reporta_a_id" in data and set(data) <= (
            WRITABLE_FIELDS | set(LEGACY_TEXT_KEYS)):
        _check_line(session, found, fields.integer(data, "reporta_a_id"))
    columns, links = _split(session, data, found)
    values = _clean(session, columns, found)
    current_items = items_of(session, found.id_rol)
    before = _snapshot(found, found.proceso_ids, current_items)
    changes = {key: value for key, value in values.items() if getattr(found, key) != value}
    wanted_items = {key: links[key] for key in ITEM_KINDS
                    if key in links and links[key] != current_items[key]}
    new_processes = links.get(PROCESSES)
    if new_processes is not None and [p.id_proceso for p in new_processes] == found.proceso_ids:
        new_processes = None
    if not changes and not wanted_items and new_processes is None:
        return found
    for key, value in changes.items():
        setattr(found, key, value)
    if new_processes is not None:
        found.procesos = new_processes
    stamp_updated(found, actor)
    after = _snapshot(found, found.proceso_ids if new_processes is None
                      else [process.id_proceso for process in new_processes],
                      current_items | wanted_items)
    try:
        audit.record(session, actor, "update", found, before=before, after=after)
        _write_items(session, found.id_rol, wanted_items)
        session.flush()
    except IntegrityError as exc:
        raise Conflict(SPEC.conflict) from exc
    return found


def _check_legacy_text(data: Mapping[str, Any], current: RolResponsabilidad | None) -> None:
    """The legacy free text is read-only: a write may only repeat what is stored."""
    for key in set(LEGACY_TEXT_KEYS) & data.keys():
        sent = fields.text(data, key, strip=False)
        stored = None if current is None else getattr(current, key)
        if stored is not None:
            stored = stored.replace("\r\n", "\n").replace("\r", "\n")
        if sent != stored:
            raise ValidationError(LEGACY_TEXT)


def _split(session: Session, data: Any,
           current: RolResponsabilidad | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The column keys of ``data`` and the clean link lists it gives.

    ``procesos`` becomes the process records (each must exist), the item lists lists of
    trimmed texts.
    """
    if not isinstance(data, Mapping):
        raise ValidationError(NOT_A_MAPPING)
    fields.reject_unknown(data, WRITABLE_FIELDS | set(LEGACY_TEXT_KEYS))
    _check_legacy_text(data, current)
    columns = {key: value for key, value in data.items()
               if key not in LINK_KEYS and key not in LEGACY_TEXT_KEYS}
    links: dict[str, Any] = {key: _items(data[key], key) for key in ITEM_KINDS if key in data}
    if PROCESSES in data:
        links[PROCESSES] = _processes(session, data[PROCESSES])
    return columns, links


def _clean(session: Session, columns: Mapping[str, Any], found: Any) -> dict[str, Any]:
    """The validated column values (the spec's validators, then their database checks)."""
    values = {f.name: f.clean(columns, f.name) for f in SPEC.fields if f.name in columns}
    for f in SPEC.fields:
        if f.check is not None and f.name in values:
            f.check(session, f.name, values[f.name], None if found is None
                    else getattr(found, f.name))
    return values


def _items(value: Any, key: str) -> list[str]:
    """The texts of one item list (``None`` means none), trimmed; blank ones are refused."""
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or not all(isinstance(item, str) for item in value):
        raise ValidationError(ITEMS_NOT_A_LIST.format(key=key))
    if len(value) > MAX_ITEMS:
        raise ValidationError(TOO_MANY_ITEMS.format(key=key, max=MAX_ITEMS))
    texts = [item.strip() for item in value]
    if not all(texts):
        raise ValidationError(ITEM_REQUIRED.format(key=key))
    if any(len(text) > ITEM_MAX for text in texts):
        raise ValidationError(ITEM_TOO_LONG.format(key=key, max=ITEM_MAX))
    return texts


def _processes(session: Session, value: Any) -> list[ProcesoOperacion]:
    """The processes named by ``value`` (``None`` means none), by name; each must exist."""
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in value):
        raise ValidationError(PROCESS_IDS)
    wanted = set(value)
    searchable = [item for item in wanted if people.is_db_id(item)]
    found = list(session.scalars(
        select(ProcesoOperacion).where(ProcesoOperacion.id_proceso.in_(searchable))
        .order_by(ProcesoOperacion.proceso, ProcesoOperacion.id_proceso))) if searchable else []
    missing = sorted(wanted - {process.id_proceso for process in found})
    if missing:
        raise ValidationError(UNKNOWN_PROCESSES.format(ids=", ".join(map(str, missing))))
    return found


def _write_items(session: Session, rol_id: int, lists: Mapping[str, list[str]]) -> None:
    """Replace the item lists in ``lists`` (by key) with the given texts, numbered from 1."""
    for key, texts in lists.items():
        kind = ITEM_KINDS[key]
        session.execute(sql_delete(rol_elementos).where(rol_elementos.c.rol_id == rol_id,
                                                    rol_elementos.c.tipo == kind))
        if texts:
            session.execute(insert(rol_elementos), [
                {"rol_id": rol_id, "tipo": kind, "posicion": position, "texto": text}
                for position, text in enumerate(texts, start=1)])


def _snapshot(found: RolResponsabilidad, process_ids: list[int],
              items: Mapping[str, list[str]]) -> dict[str, Any]:
    """Column values plus the three lists, as stored on the role's audit rows."""
    return audit.snapshot(found) | {PROCESSES: sorted(process_ids),
                                    RESPONSIBILITIES: list(items[RESPONSIBILITIES]),
                                    AUTHORITIES: list(items[AUTHORITIES])}


def _check_line(session: Session, found: RolResponsabilidad, manager: int | None) -> None:
    """Refuse a manager that is the role itself or already reports to it.

    Walks up from ``manager`` to the top of its line; an unknown manager ends
    the walk and is refused by the field check.
    """
    if manager is None or manager == found.reporta_a_id:
        return
    if manager == found.id_rol:
        raise ValidationError(REPORTS_TO_ITSELF)
    seen: set[int] = set()
    step: int | None = manager
    while step is not None and step not in seen and people.is_db_id(step):
        if step == found.id_rol:
            raise ValidationError(REPORTING_CYCLE)
        seen.add(step)
        step = session.scalar(select(RolResponsabilidad.reporta_a_id)
                              .where(RolResponsabilidad.id_rol == step))


def _in_use(session: Session, rol_id: int) -> bool:
    """Whether a competence requirement cites the role."""
    if not people.is_db_id(rol_id):  # no stored id can match
        return False
    return bool(session.scalar(
        select(exists().where(CompetenceRequirement.rol_id == rol_id))
    ))


def lock_existing(session: Session, key: str, rol_id: Any) -> RolResponsabilidad:
    """The role ``rol_id`` read afresh under a key-share lock, for a new citation of it.

    Raises ``ValidationError`` with ``UNKNOWN_ROLE``, as ``_role_exists`` does, when
    no such role is stored, also when a concurrent delete has just committed.
    """
    message = UNKNOWN_ROLE.format(key=key)
    if not people.is_db_id(rol_id):
        raise ValidationError(message)
    return crud.lock_cited(session, RolResponsabilidad.id_rol, rol_id, message)


def cited_by_records(session: Session, rol_id: int) -> bool:
    """Whether an awareness session or a QMS change cites the role, whoever may read them."""
    if not people.is_db_id(rol_id):
        return False
    return any(session.scalar(select(exists().where(table.c.rol_id == rol_id)))
               for table in (awareness_roles, cambio_roles))


def _has_subordinates(session: Session, rol_id: int) -> bool:
    """Whether another role reports to the role."""
    return bool(session.scalar(
        select(exists().where(RolResponsabilidad.reporta_a_id == rol_id))
    ))


def _has_processes(session: Session, rol_id: int) -> bool:
    """Whether the role cites processes."""
    return bool(session.scalar(select(exists().where(rol_procesos.c.rol_id == rol_id))))


def delete(session: Session, actor: Actor, rol_id: int) -> None:
    """Hard-delete a role nothing cites; ``Conflict`` with ``IN_USE``,
    ``CITED_AS_EVIDENCE``, ``HAS_SUBORDINATES`` or ``HAS_PROCESSES``, checked in that order.

    A citation or a subordinate added after the checks meets its foreign
    key at the flush: ``HAS_SUBORDINATES``, ``HAS_PROCESSES`` or ``CITED_AS_EVIDENCE`` when the
    database names that key, ``IN_USE`` otherwise. The items go with the role and stay in its
    audit snapshot.
    """
    policy.require(actor, Action.DELETE, Resource.ROLES_RESPONSIBILITIES)
    if not people.is_db_id(rol_id):  # same answer as an id nothing stores
        raise NotFound(SPEC.not_found)
    found = session.scalar(select(RolResponsabilidad).where(RolResponsabilidad.id_rol == rol_id)
                           .with_for_update().execution_options(populate_existing=True))
    if found is None:
        raise NotFound(SPEC.not_found)
    if _in_use(session, rol_id):
        raise Conflict(IN_USE)
    if cited_by_records(session, rol_id):
        raise Conflict(CITED_AS_EVIDENCE)
    if _has_subordinates(session, rol_id):
        raise Conflict(HAS_SUBORDINATES)
    if _has_processes(session, rol_id):
        raise Conflict(HAS_PROCESSES)
    audit.record(session, actor, "delete", found,
                 before=_snapshot(found, found.proceso_ids, items_of(session, rol_id)))
    session.execute(sql_delete(rol_elementos).where(rol_elementos.c.rol_id == rol_id))
    session.delete(found)
    try:
        session.flush()
    except IntegrityError as exc:
        violated = _violated_constraint(exc)
        message = (HAS_SUBORDINATES if violated == REPORTS_TO_FK
                   else HAS_PROCESSES if violated in PROCESS_FKS
                   else CITED_AS_EVIDENCE if violated in CITATION_FKS else IN_USE)
        raise Conflict(message) from exc


# The reporting line's foreign key, as the model declares it.
(REPORTS_TO_FK,) = {fk.constraint.name for fk in RolResponsabilidad.__table__.foreign_keys
                    if fk.column.table is RolResponsabilidad.__table__}


# The foreign keys of the processes a role cites.
PROCESS_FKS = {fk.constraint.name for fk in rol_procesos.foreign_keys
               if fk.column.table is RolResponsabilidad.__table__}


# The foreign keys of the tables that cite a role as evidence, as the models name them.
CITATION_FKS = {fk.constraint.name for table in (awareness_roles, cambio_roles)
                for fk in table.foreign_keys if fk.column.table is RolResponsabilidad.__table__}


def _violated_constraint(exc: BaseException | None) -> str | None:
    """The constraint the database names in ``exc`` (psycopg2 ``diag``), if any."""
    if not isinstance(exc, IntegrityError):
        return None
    return getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
