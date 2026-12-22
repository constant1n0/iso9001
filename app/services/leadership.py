"""Append-only leadership evidence (5.1), with separate immutable annulments.

Lock the person against activity/assignment edits, then its roles against flag
changes/deletion. Only current active top management can be cited at insertion;
backdated/repeated evidence remains valid and later changes never rewrite it.
Citations reuse communication's normalized, locked set validator. Services audit
and flush; adapters own the transaction, clock and permission-error rendering.
"""
from collections.abc import Mapping
from datetime import date, datetime
from functools import partial

from sqlalchemy import false, or_, select
from sqlalchemy.exc import IntegrityError

from ..models import (
    LEADERSHIP_LABELS, LEADERSHIP_SUBCLAUSES, CommunicationLog, LeadershipAnnulment, LeadershipEvidence,
    ObjetivoCalidad, Person, RevisionDireccion, RoleEnum, RolResponsabilidad, persona_roles,
)
from . import audit, communication, crud, fields, people, policy
from .attribution import stamp_created
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

RESOURCE = Resource.LEADERSHIP
IMMUTABLE = 'Las evidencias de liderazgo no se modifican ni se eliminan; registra una nueva.'
TOP_REQUIRED = 'La persona debe estar activa y desempeñar un rol de alta dirección.'
ALREADY_ANNULLED = 'La evidencia ya está anulada; la anulación no se puede modificar.'
LINKS = {
    'review_ids': ('reviews', RevisionDireccion, RevisionDireccion.id),
    'communication_ids': ('communications', CommunicationLog, CommunicationLog.id),
    'objective_ids': ('objectives', ObjetivoCalidad, ObjetivoCalidad.id),
}


def clause_label(code):
    """Display text of a stored item code: the item's wording, or the code itself."""
    return LEADERSHIP_LABELS.get(code, code)


def _subclause(data, key):
    value = fields.text(data, key, required=True)
    if value not in LEADERSHIP_SUBCLAUSES:
        raise ValidationError('El apartado debe ser 5.1.1 a–j, 5.1.1 cultura o 5.1.2 a–c.')
    return value


SPEC = crud.Spec(
    model=LeadershipEvidence, resource=RESOURCE,
    not_found='Evidencia de liderazgo no encontrada.',
    fields=(
        crud.Field('date', fields.required_date, required=True),
        crud.Field('person_id', partial(fields.integer, required=True), required=True),
        crud.Field('subclause', _subclause, required=True),
        crud.Field('description', partial(fields.text, required=True), required=True),
        crud.Field('reference', fields.text),
    ),
    order_by=(LeadershipEvidence.date.desc(), LeadershipEvidence.id.desc()),
)
WRITABLE = SPEC.writable | LINKS.keys()
REQUIRED = frozenset(f.name for f in SPEC.fields if f.required)
get = partial(crud.get, SPEC)


def top_management(session, actor):
    policy.require(actor, Action.READ, RESOURCE)
    return list(session.scalars(select(Person).where(
        Person.activo.is_(True), Person.roles.any(RolResponsabilidad.alta_direccion.is_(True)))
        .order_by(Person.nombre, Person.id)))


def filter_people(session, actor):
    """People to filter the register by: current top management and anyone with evidence."""
    policy.require(actor, Action.READ, RESOURCE)
    return list(session.scalars(select(Person).where(or_(
        Person.activo.is_(True) & Person.roles.any(RolResponsabilidad.alta_direccion.is_(True)),
        Person.id.in_(select(LeadershipEvidence.person_id)))).order_by(Person.nombre, Person.id)))


def details(row):
    return {key: getattr(row, key) for key in LINKS} | {
        'annulled': row.annulment is not None,
        'annulment': None if row.annulment is None else audit.snapshot(row.annulment),
    }


def _conditions(session, subclause=None, person_id=None):
    """An unknown subclause is ignored; an explicit person id never broadens the result."""
    where = []
    if subclause in LEADERSHIP_SUBCLAUSES:
        where.append(LeadershipEvidence.subclause == subclause)
    if person_id is not None:
        where.append(LeadershipEvidence.person_id == person_id if people.is_db_id(person_id) else false())
    return where


def list_(session, actor, *, subclause=None, person_id=None):
    policy.require(actor, Action.READ, RESOURCE)
    return crud.list_(SPEC, session, actor, _conditions(session, subclause, person_id))


def list_page(session, actor, *, subclause=None, person_id=None, page=1,
              per_page=crud.DEFAULT_PER_PAGE):
    policy.require(actor, Action.READ, RESOURCE)
    return crud.list_page(SPEC, session, actor, _conditions(session, subclause, person_id),
                          page=page, per_page=per_page)


def _top_person(session, person_id):
    try:
        person = people.lock(session, person_id)
    except NotFound as exc:
        raise ValidationError('El campo «person_id» no corresponde a ninguna persona.') from exc
    # Person lock prevents its role assignments changing underneath this query.
    roles = list(session.scalars(select(RolResponsabilidad).join(
        persona_roles, persona_roles.c.rol_id == RolResponsabilidad.id_rol)
        .where(persona_roles.c.persona_id == person.id)
        .order_by(RolResponsabilidad.id_rol).with_for_update(read=True, of=RolResponsabilidad)
        .execution_options(populate_existing=True)))
    if not person.activo or not any(role.alta_direccion for role in roles):
        raise ValidationError(TOP_REQUIRED)


def create(session, actor, data, *, today):
    policy.require(actor, Action.CREATE, RESOURCE)
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError('today must be a date')
    if not isinstance(data, Mapping):
        raise ValidationError('Los datos deben ser un objeto con campos.')
    fields.reject_unknown(data, WRITABLE)
    fields.require_keys(data, REQUIRED)
    values = crud._clean(SPEC, session, {k: v for k, v in data.items() if k not in LINKS})
    if values['date'] > today:
        raise ValidationError('La fecha de evidencia no puede ser futura.')
    _top_person(session, values['person_id'])
    linked = communication.audience_links(session, data, links=LINKS)
    row = LeadershipEvidence(**values, annulment=None,
                             **({relation: [] for relation, _, _ in LINKS.values()} | linked))
    stamp_created(row, actor)
    session.add(row)
    try:
        logged = audit.record(session, actor, 'create', row)
        logged.after = audit.snapshot(row) | details(row)
        session.flush()
    except IntegrityError as exc:
        raise Conflict() from exc
    return row


def update(session, actor, record_id, data, *, today):
    policy.require(actor, Action.UPDATE, RESOURCE)
    get(session, actor, record_id)
    raise ValidationError(IMMUTABLE)


def delete(session, actor, record_id):
    policy.require(actor, Action.DELETE, RESOURCE)
    get(session, actor, record_id)
    raise ValidationError(IMMUTABLE)


def annul(session, actor, record_id, reason):
    policy.require(actor, Action.UPDATE, RESOURCE)
    if actor.role is not RoleEnum.ADMINISTRADOR or actor.channel != 'web':
        raise PermissionDenied()
    row = session.scalar(select(LeadershipEvidence).where(LeadershipEvidence.id == record_id)
                         .with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise NotFound(SPEC.not_found)
    session.expire(row, ['annulment'])
    if row.annulment is not None:
        raise ValidationError(ALREADY_ANNULLED)
    reason = fields.text({'reason': reason}, 'reason', required=True)
    decision = LeadershipAnnulment(evidence_id=row.id, reason=reason)
    stamp_created(decision, actor)
    session.add(decision)
    try:
        audit.record(session, actor, 'create', decision)
        session.flush()
    except IntegrityError as exc:
        raise Conflict(ALREADY_ANNULLED) from exc
    return decision


def coverage(session, actor):
    """Every code in LEADERSHIP_SUBCLAUSES; latest by evidence date, then insertion id."""
    by_clause = {code: [] for code in LEADERSHIP_SUBCLAUSES}
    for row in list_(session, actor):
        if row.annulment is None:
            by_clause[row.subclause].append(row)
    return [(code, len(found), found[0] if found else None)
            for code, found in by_clause.items()]
