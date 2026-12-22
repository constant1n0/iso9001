"""Requirements of each interested party and whether the QMS addresses them (4.2 c).

A requirement belongs to one interested party and holds its text, whether the
QMS addresses it (``addressed``, always true or false: there is no "undecided")
and one text, ``how_addressed``, that says how it does (a process or an
objective) or why it does not. The register is gated by the interested parties'
resource, so whoever may write a party may write its requirements. A party that
has requirements cannot be deleted (``stakeholders.delete``); delete them first.
Services flush but never commit.
"""

from collections.abc import Mapping
from functools import partial
from typing import Any

from sqlalchemy import false, select
from sqlalchemy.orm import Session

from ..models import ParteInteresada, StakeholderRequirement
from . import crud, fields, people, policy
from .errors import ValidationError
from .policy import Action, Resource
from .quality_objectives import Register

RESOURCE = Resource.INTERESTED_PARTIES
UNKNOWN_PARTY = "El campo «{key}» no corresponde a ninguna parte interesada."


def _decision(data: Mapping[str, Any], key: str) -> bool:
    """A real boolean; the decision is required, so ``None`` is refused too."""
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError(f"El campo «{key}» debe ser verdadero o falso.")
    return value


def _party_exists(session: Session, key: str, value: int, current: int | None) -> None:
    """A ``crud.Field.check`` refusing a party id that does not exist."""
    if value == current:
        return
    if not people.is_db_id(value) or session.get(ParteInteresada, value) is None:
        raise ValidationError(UNKNOWN_PARTY.format(key=key))


SPEC = crud.Spec(
    model=StakeholderRequirement, resource=RESOURCE,
    not_found="Requisito de la parte interesada no encontrado.",
    fields=(
        crud.Field("stakeholder_id", partial(fields.integer, required=True), required=True,
                   check=_party_exists),
        crud.Field("requirement", partial(fields.text, required=True), required=True),
        crud.Field("addressed", _decision, required=True),
        crud.Field("how_addressed", partial(fields.text, required=True), required=True),
    ),
    order_by=(StakeholderRequirement.stakeholder_id, StakeholderRequirement.id),
    conflict="No se pudo guardar el requisito; comprueba que la parte interesada exista.",
)


def _lock_party(session: Session, data: Any) -> None:
    """Share-lock the cited party so it cannot be deleted before the adapter commits."""
    value = data.get("stakeholder_id") if isinstance(data, Mapping) else None
    if people.is_db_id(value):
        session.scalar(select(ParteInteresada).where(ParteInteresada.id_interesado == value)
                       .with_for_update(read=True).execution_options(populate_existing=True))


def _create(session: Session, actor: Any, data: Mapping[str, Any]) -> StakeholderRequirement:
    policy.require(actor, Action.CREATE, RESOURCE)
    _lock_party(session, data)
    return crud.create(SPEC, session, actor, data)


def _update(session: Session, actor: Any, record_id: int,
            data: Mapping[str, Any]) -> StakeholderRequirement:
    policy.require(actor, Action.UPDATE, RESOURCE)
    _lock_party(session, data)
    return crud.update(SPEC, session, actor, record_id, data)


def _delete(session: Session, actor: Any, record_id: int) -> None:
    crud.delete(SPEC, session, actor, record_id)


def _conditions(stakeholder_id: Any = None, addressed: Any = None) -> list[Any]:
    """Filters by party and by whether the QMS addresses the requirement.

    An id that cannot exist matches nothing; ``addressed`` must be a boolean.
    """
    where = []
    if stakeholder_id is not None:
        where.append(StakeholderRequirement.stakeholder_id == stakeholder_id
                     if people.is_db_id(stakeholder_id) else false())
    if addressed is not None:
        where.append(StakeholderRequirement.addressed.is_(
            _decision({"addressed": addressed}, "addressed")))
    return where


def by_party(session: Session, actor: Any, stakeholder_id: int) -> list[StakeholderRequirement]:
    """The requirements of one party in creation order (read grant of the parties)."""
    return items.list_(session, actor, stakeholder_id=stakeholder_id)


items = Register(SPEC, _conditions, _create, _update, _delete)
