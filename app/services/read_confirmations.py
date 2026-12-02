"""Evidence of reading documents and quality objectives (ISO 9001 5.2, 7.3).

Document readings are append-only, with separate immutable administrator web
annulments. New citations must be in force and unique among non-annulled readings
for that person/revision. The document workflow lock serializes validation with
publication, withdrawal, other readings and annulments. Service validation (not a
new unique constraint) deliberately tolerates legacy duplicates and draft rows.
Objectives keep their existing CRUD behavior. Adapters own the date and commit.
"""
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, datetime
from functools import partial

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..models import (ConfirmacionLectura, DocumentRevision, Person,
                      ReadConfirmationAnnulment, RoleEnum, TipoConfirmacion)
from . import audit, crud, document_revisions, documents, fields, people, policy
from .attribution import stamp_created
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

REVISION_REQUIRED = 'Una confirmación de documento requiere una revisión del documento.'
OBJECTIVES_ONLY = 'Solo una confirmación de documento puede indicar una revisión del documento.'
UNKNOWN_REVISION = 'El campo «document_revision_id» no corresponde a ninguna revisión.'
FUTURE_DATE = 'La fecha de confirmación no puede ser futura.'
IMMUTABLE = 'Las confirmaciones de documento no se modifican ni se eliminan; registra una nueva.'
IN_FORCE = 'Solo se puede confirmar la revisión vigente de un documento en uso.'
DUPLICATE = 'La persona ya ha confirmado esta revisión.'
ALREADY_ANNULLED = 'La confirmación ya está anulada; la anulación no se puede modificar.'


def _check_revision(session, key, value, current=None):
    if value is not None and (not people.is_db_id(value) or session.get(DocumentRevision, value) is None):
        raise ValidationError(UNKNOWN_REVISION)


SPEC = crud.Spec(
    model=ConfirmacionLectura,
    resource=Resource.READ_CONFIRMATIONS,
    not_found='Confirmación de lectura no encontrada.',
    fields=(
        crud.Field('persona_id', partial(fields.integer, required=True), required=True,
                   check=people.check_reference),
        crud.Field('fecha_confirmacion', fields.required_date, required=True),
        crud.Field('tipo', partial(fields.enum_member, enum_cls=TipoConfirmacion), required=True),
        crud.Field('document_revision_id', fields.integer, check=_check_revision),
        crud.Field('notas', partial(fields.text, strip=False)),
    ),
    order_by=(ConfirmacionLectura.fecha_confirmacion.desc(), ConfirmacionLectura.id.desc()),
)

get = partial(crud.get, SPEC)


def delete(session, actor, record_id):
    policy.require(actor, Action.DELETE, SPEC.resource)
    _mutable(session, actor, record_id)
    return crud.delete(SPEC, session, actor, record_id)


def _prepare(session, data, found, *, today):
    if not isinstance(data, Mapping):
        return data  # crud reports the malformed payload
    fields.reject_unknown(data, SPEC.writable)
    # Objectives retain their original field-validation-before-required-keys order.
    if found is None and data.get('tipo') in (TipoConfirmacion.documento, 'documento'):
        fields.require_keys(data, frozenset(f.name for f in SPEC.fields if f.required))
    values = {field.name: field.clean(data, field.name)
              for field in SPEC.fields if field.name in data}
    final = lambda key: values.get(key, getattr(found, key, None))
    _check_revision(session, 'document_revision_id', final('document_revision_id'))
    tipo, revision = final('tipo'), final('document_revision_id')
    if tipo is TipoConfirmacion.documento and revision is None:
        raise ValidationError(REVISION_REQUIRED)
    if tipo is TipoConfirmacion.objetivos and revision is not None:
        raise ValidationError(OBJECTIVES_ONLY)
    confirmed = final('fecha_confirmacion')
    if confirmed is not None and confirmed > today:
        raise ValidationError(FUTURE_DATE)
    if tipo is TipoConfirmacion.documento:
        document = document_revisions.lock_document(
            session, session.get(DocumentRevision, revision).document_id)
        current = document_revisions.in_force(session, document.id)
        if document.withdrawn_at is not None or current is None or current.id != revision:
            raise ValidationError(IN_FORCE)
        # Also recheck activity when an objectives row is converted to a reading.
        person_id = final('persona_id')
        people.check_reference(session, 'persona_id', person_id)
        person = people.lock(session, person_id)
        if not person.activo:
            raise ValidationError('La persona debe estar activa.')
        if session.scalar(select(ConfirmacionLectura.id).where(
                ConfirmacionLectura.persona_id == person_id,
                ConfirmacionLectura.document_revision_id == revision,
                ~ConfirmacionLectura.annulment.has()).limit(1)) is not None:
            raise ValidationError(DUPLICATE)
    return data


def _dated_spec(today):
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError('today must be a date')
    return replace(SPEC, prepare=partial(_prepare, today=today))


def create(session, actor, data, *, today):
    policy.require(actor, Action.CREATE, SPEC.resource)
    return crud.create(_dated_spec(today), session, actor, data)


def update(session, actor, record_id, data, *, today):
    policy.require(actor, Action.UPDATE, SPEC.resource)
    _mutable(session, actor, record_id)
    return crud.update(_dated_spec(today), session, actor, record_id, data)


def _mutable(session, actor, record_id):
    # The caller authorized UPDATE/DELETE. Do not require READ here: write-only
    # MCP tokens can still update objectives, as before this change.
    row = session.scalar(select(ConfirmacionLectura).where(ConfirmacionLectura.id == record_id)
                         .with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise NotFound(SPEC.not_found)
    if row.tipo is TipoConfirmacion.documento:
        raise ValidationError(IMMUTABLE)


def _conditions(session, persona_id=None, tipo=None, document_revision_id=None):
    where = []
    for key, value, model in (('persona_id', persona_id, Person),
                              ('document_revision_id', document_revision_id, DocumentRevision)):
        if people.is_db_id(value) and session.get(model, value) is not None:
            where.append(getattr(ConfirmacionLectura, key) == value)
    if isinstance(tipo, TipoConfirmacion):
        where.append(ConfirmacionLectura.tipo == tipo)
    elif isinstance(tipo, str) and tipo in TipoConfirmacion.__members__:
        where.append(ConfirmacionLectura.tipo == TipoConfirmacion[tipo])
    return where


def list_(session, actor, *, persona_id=None, tipo=None, document_revision_id=None):
    policy.require(actor, Action.READ, SPEC.resource)
    return crud.list_(SPEC, session, actor, _conditions(session, persona_id, tipo, document_revision_id))


def list_page(session, actor, *, persona_id=None, tipo=None, document_revision_id=None,
              page=1, per_page=crud.DEFAULT_PER_PAGE):
    policy.require(actor, Action.READ, SPEC.resource)
    return crud.list_page(SPEC, session, actor, _conditions(session, persona_id, tipo, document_revision_id),
                          page=page, per_page=per_page)


def details(row):
    # Annulments apply only to document readings; preserve objectives' MCP shape.
    if row.tipo is not TipoConfirmacion.documento:
        return {}
    return {'annulled': row.annulment is not None,
            'annulment': None if row.annulment is None else audit.snapshot(row.annulment)}


def annul(session, actor, record_id, reason):
    policy.require(actor, Action.UPDATE, SPEC.resource)
    if actor.role is not RoleEnum.ADMINISTRADOR or actor.channel != 'web':
        raise PermissionDenied()
    row = get(session, actor, record_id)
    if row.tipo is not TipoConfirmacion.documento:
        raise ValidationError('Solo se pueden anular confirmaciones de documento.')
    # Same lock order as insertion, so annulment and duplicate checks serialize.
    document_revisions.lock_document(session, session.get(DocumentRevision, row.document_revision_id).document_id)
    row = session.scalar(select(ConfirmacionLectura).where(ConfirmacionLectura.id == record_id)
                         .with_for_update().execution_options(populate_existing=True))
    session.expire(row, ['annulment'])
    if row.annulment is not None:
        raise ValidationError(ALREADY_ANNULLED)
    reason = fields.text({'reason': reason}, 'reason', required=True)
    decision = ReadConfirmationAnnulment(confirmation_id=row.id, reason=reason)
    stamp_created(decision, actor)
    session.add(decision)
    try:
        audit.record(session, actor, 'create', decision)
        session.flush()
    except IntegrityError as exc:
        raise Conflict(ALREADY_ANNULLED) from exc
    return decision


def person_status(session, actor, person_id):
    """Live status of every required document the caller may read; never draft metadata."""
    policy.require(actor, Action.READ, SPEC.resource)
    people.get(session, actor, person_id)
    required = [row for row in documents.list_(session, actor) if row.requires_read_confirmation]
    effective = document_revisions.effective(session, actor, (row.id for row in required))
    confirmed = set(session.scalars(select(ConfirmacionLectura.document_revision_id).where(
        ConfirmacionLectura.persona_id == person_id,
        ConfirmacionLectura.tipo == TipoConfirmacion.documento,
        ~ConfirmacionLectura.annulment.has())))
    return [{'document_id': row.id, 'code': row.code, 'title': row.title,
             'document_revision_id': revision.id if revision else None,
             'revision_number': revision.numero if revision else None,
             'confirmed': bool(revision and row.withdrawn_at is None and revision.id in confirmed)}
            for row in required for revision in [effective.get(row.id)]]


def current_readers(session, actor, document_id):
    policy.require(actor, Action.READ, SPEC.resource)
    revision = document_revisions.effective(session, actor, [document_id]).get(document_id)
    if revision is None:
        return []
    return list(session.scalars(select(ConfirmacionLectura).where(
        ConfirmacionLectura.document_revision_id == revision.id,
        ~ConfirmacionLectura.annulment.has()).order_by(*SPEC.order_by)))
