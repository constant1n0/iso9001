"""Append-only communication evidence (ISO 9001 7.4, CM2); never sends.

Assumption: dates before the latest occurrence are refused; same-day entries
are allowed and ordered by id. The plan row serializes appends against other
appends, edits and retirement. All validation precedes mutation. Services flush
but never commit: the adapter commits the occurrence and the plan update together.
The chosen next date is also retained on the occurrence as historical evidence.
"""
from collections.abc import Mapping
from datetime import date, datetime
from functools import partial
from typing import Any

from sqlalchemy import false, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    CommunicationChannel, CommunicationLog, CommunicationPlan, Document, DocumentCategory,
    DocumentRevision, Person,
)
from . import audit, communication, crud, document_revisions, fields, people, policy
from .actor import Actor
from .attribution import stamp_created
from .errors import Conflict, ValidationError
from .policy import Action, Resource
from .quality_objectives import Register

RESOURCE = Resource.COMMUNICATION
IMMUTABLE = ('Las comunicaciones registradas no se modifican ni se eliminan; '
             'registra una nueva.')
BACKDATED = 'La comunicación no puede ser anterior a la última registrada.'
RETIRED = 'No se pueden registrar comunicaciones de una entrada retirada.'
NEXT_REQUIRED = 'Indica una nueva próxima fecha posterior a la comunicación.'
UNKNOWN_PLAN = 'El campo «plan_id» no corresponde a ninguna comunicación planificada.'
UNKNOWN_REVISION = 'El campo «policy_revision_id» no corresponde a ninguna revisión.'
POLICY_REQUIRED = 'La revisión citada debe pertenecer a una política de calidad (POLITICA_CALIDAD).'
NOT_IN_FORCE = 'La revisión citada no estaba vigente en la fecha de comunicación.'
LINKS = {'stakeholder_ids': communication.LINKS['stakeholder_ids']}

SPEC = crud.Spec(
    model=CommunicationLog, resource=RESOURCE,
    not_found='Comunicación registrada no encontrada.',
    fields=(
        crud.Field('plan_id', partial(fields.integer, required=True), required=True),
        crud.Field('date', fields.required_date, required=True),
        crud.Field('communicator_id', partial(fields.integer, required=True), required=True),
        crud.Field('channel', partial(fields.enum_member, enum_cls=CommunicationChannel),
                   required=True),
        crud.Field('channel_detail', fields.text),
        crud.Field('audience_text', fields.text),
        crud.Field('summary', fields.text),
        crud.Field('evidence', partial(fields.text, required=True), required=True),
        crud.Field('next_date', fields.required_date, required=True),
        crud.Field('policy_revision_id', fields.integer),
    ),
    order_by=(CommunicationLog.date.desc(), CommunicationLog.id.desc()),
)
WRITABLE = SPEC.writable | LINKS.keys()


def _lock(session: Session, plan_id: int) -> CommunicationPlan:
    """Lock and refresh the plan until the adapter commits or rolls back."""
    if not people.is_db_id(plan_id):
        raise ValidationError(UNKNOWN_PLAN)
    found = session.scalar(select(CommunicationPlan).where(
        CommunicationPlan.id == plan_id).with_for_update()
        .execution_options(populate_existing=True))
    if found is None:
        raise ValidationError(UNKNOWN_PLAN)
    return found


def latest(session: Session, plan_id: int) -> CommunicationLog | None:
    """Latest evidence by occurrence date, then insertion order for same-day ties."""
    return session.scalar(select(CommunicationLog).where(
        CommunicationLog.plan_id == plan_id).order_by(*SPEC.order_by).limit(1))


def _create(session: Session, actor: Actor, data: Mapping[str, Any], *,
            today: date) -> CommunicationLog:
    """Validate, lock and append evidence with an explicit audited plan-date update."""
    policy.require(actor, Action.CREATE, RESOURCE)
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError('today must be a date')
    if not isinstance(data, Mapping):
        raise ValidationError('Los datos deben ser un objeto con campos.')
    fields.require_keys(data, frozenset(f.name for f in SPEC.fields if f.required))
    fields.reject_unknown(data, WRITABLE)
    values = crud._clean(SPEC, session, {k: v for k, v in data.items() if k not in LINKS})
    if values['date'] > today:
        raise ValidationError('La fecha de comunicación no puede ser futura.')
    if values['next_date'] <= values['date']:
        raise ValidationError(NEXT_REQUIRED)
    plan = _lock(session, values['plan_id'])
    if plan.retired:
        raise ValidationError(RETIRED)
    previous = latest(session, plan.id)
    if previous is not None and values['date'] < previous.date:
        raise ValidationError(BACKDATED)
    person_id = values['communicator_id']
    if people.is_db_id(person_id):
        session.scalar(select(Person).where(Person.id == person_id)
                       .with_for_update(read=True).execution_options(populate_existing=True))
    people.check_reference(session, 'communicator_id', person_id)
    _check_policy_revision(session, values.get('policy_revision_id'), values['date'])
    linked = communication.audience_links(session, data, links=LINKS)
    # All target validation precedes the existing atomic plan update/audit path.
    communication.items.update(session, actor, plan.id, {'next_date': values['next_date']})
    created = CommunicationLog(**values, stakeholders=linked.get('stakeholders', []))
    stamp_created(created, actor)
    session.add(created)
    try:
        row = audit.record(session, actor, 'create', created)
        row.after = audit.snapshot(created) | {'stakeholder_ids': created.stakeholder_ids}
        session.flush()
    except IntegrityError as exc:
        raise Conflict() from exc
    return created


def _check_policy_revision(session: Session, revision_id: int | None, on: date) -> None:
    """Require a policy in force on that date: effective <= date < obsolete.

    Current status alone never allows a date before publication. Pending states
    and legacy revisions without an effective date cannot establish that interval.
    Lock the document like publish/withdraw, then refresh the revision underneath
    that lock, so a simultaneous transition cannot invalidate the date check.
    """
    if revision_id is None:
        return
    revision = session.get(DocumentRevision, revision_id) if people.is_db_id(revision_id) else None
    if revision is None:
        raise ValidationError(UNKNOWN_REVISION)
    document = document_revisions.lock_document(session, revision.document_id)
    session.refresh(revision)
    if document.category is not DocumentCategory.POLITICA_CALIDAD:
        raise ValidationError(POLICY_REQUIRED)
    if (revision.estado not in document_revisions.FROZEN_STATES
            or revision.effective_from is None or revision.effective_from > on
            or (revision.obsolete_from is not None and on >= revision.obsolete_from)):
        raise ValidationError(NOT_IN_FORCE)


def policy_choices(session: Session, actor: Actor) -> list[tuple[int, str]]:
    """Offer published policy revision identities, including historical revisions.

    This exposes citation labels only, not obsolete text/attachments; document
    revision content keeps its existing role-based access checks.
    """
    policy.require(actor, Action.READ, RESOURCE)
    rows = session.execute(select(DocumentRevision.id, Document.code, DocumentRevision.numero)
        .join(Document, Document.id == DocumentRevision.document_id)
        .where(Document.category == DocumentCategory.POLITICA_CALIDAD,
               DocumentRevision.estado.in_(document_revisions.FROZEN_STATES),
               DocumentRevision.effective_from.is_not(None))
        .order_by(Document.code, DocumentRevision.numero.desc()))
    return [(r.id, f'{r.code} · Revisión {r.numero}') for r in rows]


def disseminations(session: Session, actor: Actor, *, document_id: int | None = None,
                   stakeholder_id: int | None = None) -> list[CommunicationLog]:
    """Policy citations for an authenticated document or actual recipient page."""
    policy.require(actor, Action.READ, RESOURCE)
    query = (select(CommunicationLog).join(DocumentRevision,
             DocumentRevision.id == CommunicationLog.policy_revision_id))
    if document_id is not None:
        query = query.where(DocumentRevision.document_id == document_id)
    if stakeholder_id is not None:
        from ..models import ParteInteresada
        query = query.where(CommunicationLog.stakeholders.any(
            ParteInteresada.id_interesado == stakeholder_id))
    return list(session.scalars(query.order_by(*SPEC.order_by)))


def _immutable_update(session: Session, actor: Actor, record_id: int,
                      data: Mapping[str, Any], *, today: date) -> CommunicationLog:
    """Refuse even no-op edits of existing evidence, like equipment checks."""
    policy.require(actor, Action.UPDATE, RESOURCE)
    crud.get(SPEC, session, actor, record_id)
    raise ValidationError(IMMUTABLE)


def _immutable_delete(session: Session, actor: Actor, record_id: int) -> None:
    """Refuse evidence deletion, including administrators outside MCP."""
    policy.require(actor, Action.DELETE, RESOURCE)
    crud.get(SPEC, session, actor, record_id)
    raise ValidationError(IMMUTABLE)


def _conditions(plan_id: int | None = None, communicator_id: int | None = None,
                date_from: date | None = None, date_to: date | None = None) -> list[Any]:
    """Combine plan, communicator and inclusive date-range filters."""
    where = []
    for key, value in (('plan_id', plan_id), ('communicator_id', communicator_id)):
        if value is not None:
            where.append(getattr(CommunicationLog, key) == value
                         if people.is_db_id(value) else false())
    for key, value, column in (('date_from', date_from, CommunicationLog.date.__ge__),
                                ('date_to', date_to, CommunicationLog.date.__le__)):
        if value is not None:
            where.append(column(fields.required_date({key: value}, key)))
    return where


items = Register(SPEC, _conditions, _create, _immutable_update, _immutable_delete)
