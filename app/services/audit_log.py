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

"""Read-only view of the append-only audit log (ISO 9001 7.5.3).

The screen lists and shows rows written by ``services.audit``; nothing here
writes. Filters use indexed columns only. Decision D2: rows of ``api_tokens``
are visible only to a viewer who may read ``Resource.API_TOKENS``, in every
query (list, count, filter options, single entry); rows of
``configuracion_organizacion`` likewise only to a viewer who may read
``Resource.SETTINGS`` (administrators in the web, D1 of ``company-settings``),
so neither an auditor nor an agent reads the settings through the log.
Decision D3: keys that
``audit.is_sensitive`` flags are dropped again at display time, at any depth.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Any, NamedTuple

from sqlalchemy import false, func, select
from sqlalchemy.orm import Session

from ..models import AuditLog
from . import audit, crud, policy
from .actor import Actor
from .errors import NotFound
from .policy import Action, Resource

NOT_FOUND = "Entrada del registro de auditoría no encontrada."
TOKEN_TABLE = "api_tokens"
SETTINGS_TABLE = "configuracion_organizacion"
# Registers whose entries only a viewer who may read their resource sees.
_RESTRICTED = {TOKEN_TABLE: Resource.API_TOKENS, SETTINGS_TABLE: Resource.SETTINGS}
_MAX_ENTITY_ID = 2**63 - 1  # BigInteger column
_MAX_USER_ID = 2**31 - 1  # Integer column
_EMPTY = "—"


class Change(NamedTuple):
    """One key of an entry. A side that is ``None`` was not stored for the action."""

    key: str
    before: str | None
    after: str | None


def _require_read(actor: Actor) -> None:
    policy.require(actor, Action.READ, Resource.AUDIT_LOG)


def _visible(actor: Actor) -> list[Any]:
    """Conditions hiding the rows of restricted registers the viewer may not read (D2)."""
    hidden = sorted(table for table, resource in _RESTRICTED.items()
                    if not policy.can(actor, Action.READ, resource))
    return [AuditLog.entity_type.not_in(hidden)] if hidden else []


def _id_condition(column: Any, value: int | None, upper: int) -> Any:
    """Equality on ``column``; an id no row can have matches nothing (no overflow)."""
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= upper:
        return column == value
    return false()


def _day_start(day: date, tz: tzinfo) -> datetime | None:
    """First instant of ``day`` in ``tz``, in UTC; ``None`` when out of range."""
    try:
        return datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc)
    except (OverflowError, ValueError):
        return None


def _conditions(actor: Actor, entity_type, entity_id, actor_user_id, action,
                date_from, date_to, tz: tzinfo) -> list[Any]:
    where = _visible(actor)
    if entity_type:
        where.append(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        where.append(_id_condition(AuditLog.entity_id, entity_id, _MAX_ENTITY_ID))
    if actor_user_id is not None:
        where.append(_id_condition(AuditLog.actor_user_id, actor_user_id, _MAX_USER_ID))
    if action in audit.ACTIONS:
        where.append(AuditLog.action == action)
    if date_from is not None and (start := _day_start(date_from, tz)) is not None:
        where.append(AuditLog.occurred_at >= start)
    if date_to is not None:
        # The next local midnight, not 24 hours later: daylight saving days last 23 or 25.
        try:
            end = _day_start(date_to + timedelta(days=1), tz)
        except OverflowError:
            end = None  # the last representable day: no upper bound is needed
        if end is not None:
            where.append(AuditLog.occurred_at < end)
    return where


def list_page(session: Session, actor: Actor, *, entity_type: str | None = None,
              entity_id: int | None = None, actor_user_id: int | None = None,
              action: str | None = None, date_from: date | None = None,
              date_to: date | None = None, tz: tzinfo = timezone.utc,
              page: int = 1, per_page: int = crud.DEFAULT_PER_PAGE,
              ) -> tuple[list[AuditLog], int]:
    """One page of entries, newest first, and the total matching the filters.

    ``date_from`` and ``date_to`` are inclusive days in ``tz``. An unknown action
    is ignored; an id no row can have (zero, negative, too large) matches nothing.
    """
    _require_read(actor)
    page, per_page = crud.page_bounds(page, per_page)
    where = _conditions(actor, entity_type, entity_id, actor_user_id, action,
                        date_from, date_to, tz)
    total = session.scalar(select(func.count()).select_from(AuditLog).where(*where))
    query = (
        select(AuditLog).where(*where)
        .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
        .limit(per_page).offset((page - 1) * per_page)
    )
    return list(session.scalars(query)), total


def get(session: Session, actor: Actor, entry_id: int) -> AuditLog:
    """The entry, or ``NotFound`` when it does not exist or is hidden from ``actor``."""
    _require_read(actor)
    found = session.scalar(select(AuditLog).where(AuditLog.id == entry_id, *_visible(actor)))
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def entity_types(session: Session, actor: Actor) -> list[str]:
    """Registers (table names) that have entries visible to ``actor``, sorted."""
    _require_read(actor)
    query = select(AuditLog.entity_type).where(*_visible(actor)).distinct().order_by(AuditLog.entity_type)
    return list(session.scalars(query))


def actors(session: Session, actor: Actor) -> list[tuple[int, str]]:
    """``(user id, latest label)`` of every user with visible entries, by label.

    The latest label is the one of the user's row with the latest moment (the greatest id
    breaks a tie), the order the list uses, so an imported or backdated row added later
    does not win.
    """
    _require_read(actor)
    rank = func.row_number().over(
        partition_by=AuditLog.actor_user_id,
        order_by=(AuditLog.occurred_at.desc(), AuditLog.id.desc()),
    ).label("rank")
    ranked = (
        select(AuditLog.actor_user_id, AuditLog.actor_label, rank)
        .where(AuditLog.actor_user_id.is_not(None), *_visible(actor))
        .subquery()
    )
    query = select(ranked.c.actor_user_id, ranked.c.actor_label).where(ranked.c.rank == 1)
    return sorted(((user, label) for user, label in session.execute(query)),
                  key=lambda pair: (pair[1].lower(), pair[0]))


def _scrub(value: Any) -> Any:
    """``value`` without sensitive keys at any depth (D3)."""
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()
                if not (isinstance(k, str) and audit.is_sensitive(k))}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _format(value: Any) -> str:
    """Readable text for a stored value; the template escapes it."""
    if value is None or value == [] or value == {}:
        return _EMPTY
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, list) and all(not isinstance(v, (dict, list)) for v in value):
        return ", ".join(_format(v) for v in value)
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2, default=str)
    return str(value)


def changes(entry: AuditLog) -> list[Change]:
    """Keys of ``entry`` for display, redacted again (D3).

    An update gives each changed key with both sides; a create gives the
    ``after`` snapshot, a delete the ``before`` snapshot.
    """
    before = _scrub(entry.before) if isinstance(entry.before, dict) else {}
    after = _scrub(entry.after) if isinstance(entry.after, dict) else {}
    if entry.action == "create":
        before = {}
    elif entry.action == "delete":
        after = {}
    return [
        Change(
            key,
            _format(before[key]) if key in before else None,
            _format(after[key]) if key in after else None,
        )
        for key in sorted(before.keys() | after.keys())
    ]
