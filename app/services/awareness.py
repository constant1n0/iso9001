"""Awareness (ISO 9001 7.3): one locked aggregate, including attendance/results.

All roles read and maintain drafts; administrators delete drafts outside MCP.
Closing is web-only for every writer. Objectives in force means exactly estado
activo (not deadline-based): copy id/title, target, unit and direction at close,
only for topic b). There is no objective code in the existing model.

Roles whose responsibilities and authorities the session communicated (5.3,
``role_ids``) are optional and, like its document revisions, change only while
it is a draft. ``role_communication`` gives each holder of a role the latest
closed session citing it that they attended.

The parent row serializes every write, including attendee/result changes, with
fresh relationship reads after locking. Validation finishes before any mutation.
Services flush and audit but never commit; adapters own the transaction.
"""
from calendar import monthrange
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import partial

from sqlalchemy import select

from ..models import (
    AwarenessAttendee, AwarenessMethod, AwarenessResult, AwarenessSession, AwarenessState,
    DocumentRevision, EstadoObjetivo, ObjetivoCalidad, Person, RolResponsabilidad,
)
from . import audit, crud, fields, people, policy, read_confirmations, roles_responsibilities
from .attribution import stamp_created, stamp_updated
from .errors import NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

TOPICS = {
    'topic_a': 'a) La política de la calidad',
    'topic_b': 'b) Los objetivos de la calidad pertinentes',
    'topic_c': 'c) Su contribución a la eficacia del SGC, incluidos los beneficios de una mejora del desempeño',
    'topic_d': 'd) Las implicaciones de no cumplir los requisitos del SGC',
    # Added by the 2026 text; its final lettering is unknown, so it has none.
    'topic_culture': 'Cultura de la calidad y comportamiento ético',
}
TOPIC_REQUIRED = 'Indica al menos un tema de la lista de 7.3.'
ATTENDEES_REQUIRED = 'Indica al menos un asistente.'
EVIDENCE_REQUIRED = 'La evidencia es obligatoria para cerrar la sesión.'
RESULTS_REQUIRED = 'Todos los asistentes deben tener un resultado.'
METHOD_REQUIRED = 'Indica cómo se comprobó la comprensión.'
REINFORCEMENT_REQUIRED = 'Indica una acción de refuerzo cuando el resultado requiere refuerzo.'
REPLACED_ATTENDEE_REASON = 'Asistente retirado al modificar la sesión.'
UNKNOWN_ATTENDEE = 'El resultado debe corresponder a un asistente de la sesión.'
IMMUTABLE = 'Una sesión cerrada no se puede modificar ni eliminar.'


def _boolean(data, key):
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError(f'El campo «{key}» debe ser verdadero o falso.')
    return value


SPEC = crud.Spec(
    model=AwarenessSession, resource=Resource.AWARENESS,
    not_found='Sesión de sensibilización no encontrada.',
    fields=(
        crud.Field('fecha', fields.required_date, required=True),
        crud.Field('presenter_id', partial(fields.integer, required=True), required=True,
                   check=people.check_reference),
        *(crud.Field(key, _boolean) for key in TOPICS),
        crud.Field('evidence', fields.text),
    ),
    order_by=(AwarenessSession.fecha.desc(), AwarenessSession.id.desc()),
)
WRITABLE = SPEC.writable | {'attendee_ids', 'revision_ids', 'role_ids', 'results'}
REQUIRED = frozenset(f.name for f in SPEC.fields if f.required) | {'attendee_ids'}
_ATTENDEE_SPEC = crud.Spec(
    model=AwarenessAttendee, resource=Resource.AWARENESS,
    not_found=UNKNOWN_ATTENDEE,
    fields=(crud.Field('session_id', fields.integer, required=True),
            crud.Field('persona_id', fields.integer, required=True),
            crud.Field('result', lambda data, key: None if data[key] is None else
                       fields.enum_member(data, key, AwarenessResult)),
            crud.Field('method', lambda data, key: None if data[key] is None else
                       fields.enum_member(data, key, AwarenessMethod)),
            crud.Field('reinforcement_action', fields.text)),
    order_by=(AwarenessAttendee.persona_id,),
)

get = partial(crud.get, SPEC)


def _conditions(state=None, presenter_id=None):
    where = []
    if state in AwarenessState.__members__:
        where.append(AwarenessSession.state == AwarenessState[state])
    if people.is_db_id(presenter_id):
        where.append(AwarenessSession.presenter_id == presenter_id)
    return where


def list_(session, actor, *, state=None, presenter_id=None):
    return crud.list_(SPEC, session, actor, _conditions(state, presenter_id))


def list_page(session, actor, *, state=None, presenter_id=None,
              page=1, per_page=crud.DEFAULT_PER_PAGE):
    return crud.list_page(SPEC, session, actor, _conditions(state, presenter_id),
                          page=page, per_page=per_page)


COVERAGE_STATES = {'pendiente': 'Pendiente', 'al_dia': 'Al día'}
COVERAGE_REASONS = {
    'sin_sesion': 'Sin sesión',
    'requiere_refuerzo': 'Requiere refuerzo',
    'antiguedad': 'Antigüedad mayor que la periodicidad',
}


@dataclass(frozen=True)
class PersonStatus:
    person: Person
    latest_session: AwarenessSession | None
    result: AwarenessResult | None
    status: str
    reason: str | None


def _cutoff(today, period_months):
    """Subtract calendar months, clamping to the last day of the target month."""
    if type(period_months) is not int or period_months < 1:
        raise ValueError('AWARENESS_PERIOD_MONTHS must be a positive integer.')
    index = today.year * 12 + today.month - 1 - period_months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(today.day, monthrange(year, month + 1)[1]))


def _person_status(person, latest, cutoff):
    row, result = latest if latest else (None, None)
    if row is None:
        reason = 'sin_sesion'
    elif result is AwarenessResult.requiere_refuerzo:
        reason = 'requiere_refuerzo'
    elif row.fecha < cutoff:
        reason = 'antiguedad'
    else:
        reason = None
    return PersonStatus(person, row, result, 'pendiente' if reason else 'al_dia', reason)


def _attendance_history(session, person_ids, *, closed_only=False, rol_id=None):
    query = select(AwarenessSession, AwarenessAttendee.persona_id, AwarenessAttendee.result).join(
        AwarenessAttendee, AwarenessAttendee.session_id == AwarenessSession.id
    ).where(AwarenessAttendee.persona_id.in_(person_ids))
    if closed_only:
        query = query.where(AwarenessSession.state == AwarenessState.cerrada)
    if rol_id is not None:
        query = query.where(AwarenessSession.roles.any(RolResponsabilidad.id_rol == rol_id))
    return session.execute(query.order_by(*SPEC.order_by))


def coverage(session, actor, *, today, period_months=12, status=None, reason=None):
    """Read-only coverage of active people, in the people register's order.

    Adapters pass the local date and AWARENESS_PERIOD_MONTHS from app config.
    Only closed attendance counts, newest session date then highest id wins.
    The exact cutoff date is current; strictly older is pending. Reinforcement
    takes precedence over age when both apply. Unknown filters are ignored.
    """
    policy.require(actor, Action.READ, Resource.AWARENESS)
    cutoff = _cutoff(today, period_months)
    persons = people.list_(session, actor, activo=True)
    latest = {}
    if persons:
        for row, pid, result in _attendance_history(session, [p.id for p in persons], closed_only=True):
            latest.setdefault(pid, (row, result))
    rows = [_person_status(person, latest.get(person.id), cutoff) for person in persons]
    return [row for row in rows
            if (status not in COVERAGE_STATES or row.status == status)
            and (reason not in COVERAGE_REASONS or row.reason == reason)]


def person_status(session, actor, person_id, *, today, period_months=12):
    """One person's status and attendance history, including labelled drafts.

    Inactive people retain their history on their own page but are excluded
    from coverage. A draft never replaces the latest closed attendance.
    """
    policy.require(actor, Action.READ, Resource.AWARENESS)
    person = people.get(session, actor, person_id)
    cutoff = _cutoff(today, period_months)
    history = [(row, result) for row, _, result in _attendance_history(session, [person.id])]
    latest = next(((row, result) for row, result in history
                   if row.state is AwarenessState.cerrada), None)
    return _person_status(person, latest, cutoff), history


@dataclass(frozen=True)
class RoleCommunication:
    """What a person holding a role has been told about it (5.3), by closed session."""

    person: Person
    latest_session: AwarenessSession | None
    result: AwarenessResult | None


def role_communication(session, actor, rol_id, persons):
    """For each of ``persons``, the latest closed session citing the role that they attended.

    The newest session date then the highest id wins, as in the 7.3 coverage;
    drafts and sessions citing other roles never count, and a person with none
    has no session and no result. Rows follow the order of ``persons``. Needs the
    read grant of awareness.
    """
    policy.require(actor, Action.READ, Resource.AWARENESS)
    persons = list(persons)
    latest = {}
    if persons and people.is_db_id(rol_id):
        for row, pid, result in _attendance_history(session, [p.id for p in persons],
                                                    closed_only=True, rol_id=rol_id):
            latest.setdefault(pid, (row, result))
    return [RoleCommunication(person, *latest.get(person.id, (None, None)))
            for person in persons]


def details(row):
    """Stable ordered link ids and result member names for MCP and audit snapshots."""
    return {'attendee_ids': row.attendee_ids, 'revision_ids': row.revision_ids,
            'role_ids': row.role_ids,
            'results': {str(a.persona_id): {
                'result': a.result.name if a.result else None,
                'method': a.method.name if a.method else None,
                'reinforcement_action': a.reinforcement_action,
            } for a in sorted(row.attendees, key=lambda a: a.persona_id)}}


def _snapshot(row):
    return audit.snapshot(row) | details(row)


def require_draft(row):
    if row.state is not AwarenessState.borrador:
        raise ValidationError(IMMUTABLE)


def _lock(session, record_id):
    row = None
    if people.is_db_id(record_id):
        row = session.scalar(select(AwarenessSession).where(AwarenessSession.id == record_id)
                             .with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise NotFound(SPEC.not_found)
    # A waiting writer may already have cached these collections before the lock.
    session.expire(row, ['attendees', 'revisions', 'roles'])
    # Refresh child identities too: callers may retain an attendee object even
    # after its parent's collection is expired while another writer commits.
    list(session.scalars(select(AwarenessAttendee).where(AwarenessAttendee.session_id == row.id)
                         .execution_options(populate_existing=True)))
    require_draft(row)
    return row


def _ids(data, key):
    values = data[key]
    if not isinstance(values, (list, tuple)) or any(type(v) is not int for v in values):
        raise ValidationError(f'El campo «{key}» debe ser una lista de identificadores.')
    return sorted(set(values))


def _clean(session, data, found=None):
    if not isinstance(data, Mapping):
        raise ValidationError('Los datos deben ser un objeto con campos.')
    fields.reject_unknown(data, WRITABLE)
    if found is None:
        fields.require_keys(data, REQUIRED)
    values = {f.name: f.clean(data, f.name) for f in SPEC.fields if f.name in data}
    if 'presenter_id' in values:
        people.check_reference(session, 'presenter_id', values['presenter_id'],
                               getattr(found, 'presenter_id', None))
    if not any(values.get(key, getattr(found, key, False)) for key in TOPICS):
        raise ValidationError(TOPIC_REQUIRED)
    ids = _ids(data, 'attendee_ids') if 'attendee_ids' in data else found.attendee_ids
    if not ids:
        raise ValidationError(ATTENDEES_REQUIRED)
    current = set(found.attendee_ids) if found else set()
    for pid in ids:
        people.check_reference(session, 'attendee_ids', pid, pid if pid in current else None)
    revisions = None
    if 'revision_ids' in data:
        revisions = []
        for rid in _ids(data, 'revision_ids'):
            # Same validation as ConfirmacionLectura: any existing exact revision,
            # not its document and not necessarily its current effective revision.
            read_confirmations._check_revision(session, 'document_revision_id', rid)
            revisions.append(session.get(DocumentRevision, rid))
    roles = None
    if 'role_ids' in data:
        roles = []
        current = set(found.role_ids) if found else set()
        for rid in _ids(data, 'role_ids'):
            # A newly cited role is read under a key-share lock, so a concurrent delete
            # either waits for this write or has already removed it (refused here).
            roles.append(session.get(RolResponsabilidad, rid) if rid in current
                         else roles_responsibilities.lock_existing(session, 'role_ids', rid))
    results = {}
    if 'results' in data:
        if not isinstance(data['results'], Mapping):
            raise ValidationError('El campo «results» debe ser un objeto por asistente.')
        for key, result in data['results'].items():
            if not isinstance(key, str) or key not in {str(pid) for pid in ids}:
                raise ValidationError(UNKNOWN_ATTENDEE)
            if not isinstance(result, Mapping):
                raise ValidationError('El resultado debe ser un objeto con campos.')
            fields.reject_unknown(result, {'result', 'method', 'reinforcement_action'})
            outcome = None if result.get('result') is None else fields.enum_member(
                result, 'result', AwarenessResult)
            method = None if result.get('method') is None else fields.enum_member(
                result, 'method', AwarenessMethod)
            action = fields.text({'reinforcement_action': result.get('reinforcement_action')},
                                 'reinforcement_action')
            if (outcome is None) != (method is None) or (outcome is None and action):
                raise ValidationError(METHOD_REQUIRED)
            if outcome is AwarenessResult.requiere_refuerzo and not action:
                raise ValidationError(REINFORCEMENT_REQUIRED)
            results[int(key)] = dict(result=outcome, method=method, reinforcement_action=action)
    return values, ids, revisions, roles, results


def _attendance(session, actor, row, ids, results):
    """One audited path for replacing attendance and recording comprehension."""
    existing = {a.persona_id: a for a in row.attendees}
    for pid in sorted(set(existing) - set(ids)):
        # Replacing attendance is a parent UPDATE, not a register DELETE;
        # every draft writer may remove an attendee, including MCP writers.
        audit.record(session, actor, 'delete', existing[pid],
                     reason=audit.reason_or(actor, REPLACED_ATTENDEE_REASON))
        session.delete(existing[pid])
    for pid in ids:
        if pid not in existing:
            crud.create(_ATTENDEE_SPEC, session, actor,
                        dict(session_id=row.id, persona_id=pid) | results.get(pid, {}))
        elif pid in results:
            crud.update(_ATTENDEE_SPEC, session, actor, existing[pid].id, results[pid])
    session.flush()
    session.expire(row, ['attendees'])


def create(session, actor, data):
    policy.require(actor, Action.CREATE, Resource.AWARENESS)
    values, ids, revisions, roles, results = _clean(session, data)
    row = AwarenessSession(**values, attendees=[], revisions=revisions or [],
                           roles=roles or [])
    stamp_created(row, actor)
    session.add(row)
    created = audit.record(session, actor, 'create', row)
    # Complete the pending parent audit before child CRUD can flush it. Links
    # have one canonical write path below; the audit records their intended set.
    created.after = audit.snapshot(row) | {
        'attendee_ids': ids, 'revision_ids': row.revision_ids, 'role_ids': row.role_ids,
        'results': {str(pid): {key: value.name if hasattr(value, 'name') else value
                    for key, value in results.get(pid, dict(result=None, method=None,
                        reinforcement_action=None)).items()} for pid in ids},
    }
    _attendance(session, actor, row, ids, results)
    session.flush()
    return row


def update(session, actor, record_id, data):
    policy.require(actor, Action.UPDATE, Resource.AWARENESS)
    row = _lock(session, record_id)
    values, ids, revisions, roles, results = _clean(session, data, row)
    before = _snapshot(row)
    # Capture the intended aggregate before any writes, including child audit rows.
    intended = details(row)
    intended['attendee_ids'] = ids
    intended['revision_ids'] = row.revision_ids if revisions is None else [r.id for r in revisions]
    intended['role_ids'] = row.role_ids if roles is None else sorted(r.id_rol for r in roles)
    intended['results'] = {str(pid): intended['results'].get(str(pid), {
        'result': None, 'method': None, 'reinforcement_action': None}) for pid in ids}
    for pid, result in results.items():
        intended['results'][str(pid)] = {k: v.name if hasattr(v, 'name') else v for k, v in result.items()}
    if all(getattr(row, k) == v for k, v in values.items()) and intended == details(row):
        return row
    # Audit before a child write can autoflush changes to the parent.
    for key, value in values.items():
        setattr(row, key, value)
    if revisions is not None:
        row.revisions = revisions
    if roles is not None:
        row.roles = roles
    stamp_updated(row, actor)
    audit.record(session, actor, 'update', row, before=before,
                 after=audit.snapshot(row) | intended)
    _attendance(session, actor, row, ids, results)
    session.flush()
    return row


def close(session, actor, record_id):
    policy.require(actor, Action.UPDATE, Resource.AWARENESS)
    if actor.channel != 'web':
        raise PermissionDenied()
    row = _lock(session, record_id)
    if not row.evidence or not row.evidence.strip():
        raise ValidationError(EVIDENCE_REQUIRED)
    if not row.attendees:
        raise ValidationError(ATTENDEES_REQUIRED)
    if any(a.result is None or a.method is None for a in row.attendees):
        raise ValidationError(RESULTS_REQUIRED)
    if any(a.result is AwarenessResult.requiere_refuerzo and not
           (a.reinforcement_action or '').strip() for a in row.attendees):
        raise ValidationError(REINFORCEMENT_REQUIRED)
    snapshot = []
    if row.topic_b:
        # One statement yields a coherent set of copied scalar values at close.
        objectives = session.scalars(select(ObjetivoCalidad).where(
            ObjetivoCalidad.estado == EstadoObjetivo.activo).order_by(ObjetivoCalidad.id)
            .execution_options(populate_existing=True))
        snapshot = [dict(id=o.id, titulo=o.titulo, meta=str(o.meta), unidad=o.unidad,
                         sentido=o.sentido.name) for o in objectives]
    before = _snapshot(row)
    row.state = AwarenessState.cerrada
    row.objectives_snapshot = snapshot
    stamp_updated(row, actor)
    audit.record(session, actor, 'update', row, before=before, after=_snapshot(row))
    session.flush()
    return row


def delete(session, actor, record_id):
    policy.require(actor, Action.DELETE, Resource.AWARENESS)
    row = _lock(session, record_id)
    before = _snapshot(row)
    _attendance(session, actor, row, [], {})
    row.revisions = []
    row.roles = []
    audit.record(session, actor, 'delete', row, before=before)
    session.delete(row)
    session.flush()
