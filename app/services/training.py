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

"""Training records (``Capacitacion``) on the generic CRUD helper.

Validation mirrors ``CapacitacionForm``; every role may use the register.
``persona_id`` cites the person trained (``personas``, see
``people.check_reference``); ``personal`` keeps the legacy free-text name.
``personal`` is required unless a person is cited: a write that leaves it
blank takes the person's name (``people.fill_name``). Its field is therefore
not flagged ``required`` in ``SPEC`` (which the MCP registry mirrors); the
``prepare`` hook requires it on create once the person's name is filled in.

The final evaluation (ISO 9001 7.2, decision D16 of ``quality-hardening``) is structured:
``evaluacion_resultado`` (a member of ``ResultadoEvaluacionCapacitacion`` or its name;
``pendiente`` unless given), ``fecha_evaluacion``, ``evaluador_id`` (a person, active when newly
chosen) and ``evaluacion_comentario``. A result other than ``pendiente`` needs the date and the
evaluator; the date is never before the training's and never after ``today``, the adapter's
local date (a date already stored is kept as it is, so a write that leaves it alone may omit
``today``). The old free text ``evaluacion_final`` is read-only: a write may repeat the stored
value (or leave it blank on a record without one) and changes nothing; any other value is
refused with ``LEGACY_FINAL_EVALUATION``. Stored values are kept.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from functools import partial
from typing import Any

from sqlalchemy.orm import Session

from ..models import Capacitacion, ResultadoEvaluacionCapacitacion
from . import crud, fields, people, policy
from .actor import Actor
from .errors import NotFound, ValidationError
from .policy import Action, Resource

TEMA_MAX = 100  # mirrors Capacitacion.tema and the web form
PERSONAL_MAX = 100  # mirrors Capacitacion.personal and the web form
# Required on create; ``personal`` may come from the cited person instead.
REQUIRED_ON_CREATE = frozenset({"tema", "fecha", "personal"})

LEGACY_FINAL_EVALUATION = (
    "La evaluación final en texto libre es un campo heredado y ya no se modifica: "
    "registre el resultado, la fecha y el evaluador de la evaluación."
)
EVALUATION_INCOMPLETE = (
    "Un resultado de la evaluación distinto de «pendiente» necesita la fecha de evaluación "
    "y el evaluador."
)
EVALUATION_FUTURE = "La fecha de evaluación no puede ser posterior a hoy."
EVALUATION_BEFORE_TRAINING = (
    "La fecha de evaluación no puede ser anterior a la fecha de la capacitación."
)
EVALUATION_DATE = "El campo «fecha_evaluacion» debe ser una fecha."
_EVALUATION_KEYS = ("evaluacion_resultado", "fecha_evaluacion", "evaluador_id")


def _optional_date(data: Mapping[str, Any], key: str) -> date | None:
    """A real ``date`` (not a ``datetime`` or text), or ``None``."""
    value = data[key]
    if value is not None and (not isinstance(value, date) or isinstance(value, datetime)):
        raise ValidationError(EVALUATION_DATE)
    return value


def _prepare(session: Session, data: Any, found: Capacitacion | None) -> Any:
    """Fill a blank ``personal`` from the cited person, then require it on create.

    The legacy ``evaluacion_final`` may only repeat what is stored, and is then dropped:
    it is never part of the values written.
    """
    data = people.fill_name(session, data, found, link="persona_id", text="personal",
                            max_length=PERSONAL_MAX)
    if isinstance(data, Mapping) and "evaluacion_final" in data:
        sent = fields.text(data, "evaluacion_final", strip=False)
        stored = None if found is None else found.evaluacion_final
        if sent != stored:
            raise ValidationError(LEGACY_FINAL_EVALUATION)
        data = {key: value for key, value in data.items() if key != "evaluacion_final"}
    if found is None and isinstance(data, Mapping):
        fields.require_keys(data, REQUIRED_ON_CREATE)
    return data


SPEC = crud.Spec(
    model=Capacitacion,
    resource=Resource.TRAINING,
    not_found="Capacitación no encontrada.",
    fields=(
        crud.Field("tema", partial(fields.text, required=True, max_length=TEMA_MAX), required=True),
        crud.Field("fecha", fields.required_date, required=True),
        # Not ``required``: a cited person can supply it (see ``_prepare``).
        crud.Field("personal", partial(fields.text, required=True, max_length=PERSONAL_MAX)),
        crud.Field("duracion_horas", partial(fields.integer, minimum=0)),
        # Legacy text: accepted only unchanged, never written (see ``_prepare``).
        crud.Field("evaluacion_final", partial(fields.text, strip=False)),
        crud.Field("persona_id", fields.integer, check=people.check_reference),
        crud.Field("evaluacion_resultado",
                   partial(fields.enum_member, enum_cls=ResultadoEvaluacionCapacitacion)),
        crud.Field("fecha_evaluacion", _optional_date),
        crud.Field("evaluador_id", fields.integer, check=people.check_reference),
        crud.Field("evaluacion_comentario", partial(fields.text, strip=False)),
    ),
    order_by=(Capacitacion.fecha.desc(), Capacitacion.id.desc()),
    prepare=_prepare,
)

# What the MCP tools write: the legacy text is returned in records but never written.
WRITABLE_FIELDS = SPEC.writable - {"evaluacion_final"}

get = partial(crud.get, SPEC)
delete = partial(crud.delete, SPEC)


def _check_evaluation(data: Any, found: Capacitacion | None, today: date | None) -> None:
    """Run the evaluation rules on the record as ``data`` would leave it.

    It runs ahead of ``crud``, so a refused write changes nothing. Malformed data (not a
    mapping, unknown or missing keys) is left to ``crud``, which refuses it with its usual
    message; invalid values fail here as they would there.
    """
    if not isinstance(data, Mapping) or not set(data) <= SPEC.writable:
        return
    if found is None and "fecha" not in data:
        return
    clean = {f.name: f.clean(data, f.name) for f in SPEC.fields
             if f.name in data and f.name in (*_EVALUATION_KEYS, "fecha")}
    held = {"evaluacion_resultado": ResultadoEvaluacionCapacitacion.pendiente,
            "fecha_evaluacion": None, "evaluador_id": None}
    if found is not None:
        held = {key: getattr(found, key) for key in held} | {"fecha": found.fecha}
    state = held | clean
    evaluated_on = state["fecha_evaluacion"]
    if state["evaluacion_resultado"] is not ResultadoEvaluacionCapacitacion.pendiente and (
        evaluated_on is None or state["evaluador_id"] is None
    ):
        raise ValidationError(EVALUATION_INCOMPLETE)
    if evaluated_on is None:
        return
    if evaluated_on < state["fecha"]:
        raise ValidationError(EVALUATION_BEFORE_TRAINING)
    if evaluated_on != held["fecha_evaluacion"]:
        if not isinstance(today, date) or isinstance(today, datetime):
            raise ValueError("today must be a date")  # a programming error, not user input
        if evaluated_on > today:
            raise ValidationError(EVALUATION_FUTURE)


def create(session: Session, actor: Actor, data: Mapping[str, Any], *,
           today: date | None = None) -> Capacitacion:
    """Create a record; ``today`` is needed when ``fecha_evaluacion`` is given."""
    policy.require(actor, Action.CREATE, Resource.TRAINING)
    _check_evaluation(_without_legacy(data), None, today)
    return crud.create(SPEC, session, actor, data)


def update(session: Session, actor: Actor, record_id: int, data: Mapping[str, Any], *,
           today: date | None = None) -> Capacitacion:
    """Apply the given fields; a call that changes nothing writes nothing."""
    policy.require(actor, Action.UPDATE, Resource.TRAINING)
    found = session.get(Capacitacion, record_id)
    if found is None:
        raise NotFound(SPEC.not_found)
    _check_evaluation(_without_legacy(data), found, today)
    return crud.update(SPEC, session, actor, record_id, data)


def _without_legacy(data: Any) -> Any:
    """``data`` without the legacy text, which ``prepare`` refuses or drops itself."""
    if isinstance(data, Mapping) and "evaluacion_final" in data:
        return {key: value for key, value in data.items() if key != "evaluacion_final"}
    return data


def _conditions(tema: str | None, fecha: date | None, personal: str | None) -> list[Any]:
    """The filters shared by ``list_`` and ``list_page``; they combine with AND."""
    where: list[Any] = []
    if tema:
        where.append(Capacitacion.tema.ilike(f"%{tema}%"))
    if fecha:
        where.append(Capacitacion.fecha == fecha)
    if personal:
        where.append(Capacitacion.personal.ilike(f"%{personal}%"))
    return where


def list_(
    session: Session,
    actor: Actor,
    *,
    tema: str | None = None,
    fecha: date | None = None,
    personal: str | None = None,
) -> list[Capacitacion]:
    """Training records, newest first; filters combine with AND."""
    return crud.list_(SPEC, session, actor, _conditions(tema, fecha, personal))


def list_page(
    session: Session,
    actor: Actor,
    *,
    tema: str | None = None,
    fecha: date | None = None,
    personal: str | None = None,
    page: int = 1,
    per_page: int = crud.DEFAULT_PER_PAGE,
) -> tuple[list[Capacitacion], int]:
    """One page in the ``list_`` order plus the total matching the same filters."""
    return crud.list_page(SPEC, session, actor, _conditions(tema, fecha, personal),
                          page=page, per_page=per_page)
