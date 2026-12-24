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

"""Improvement register and web-only lifecycle (ISO 9001:2026 clause 10.1; 10.1 and 10.3 in 2015).

All roles may create and edit under the existing open-register policy. Only
transitions write lifecycle columns. Dates come from the adapter; writes lock
the record, validate before mutation, stamp and audit, flush, and never commit.

Decision D18 of ``quality-hardening``: ``propose`` creates, in one step, the improvement linked to
one of its source records (``MEJORA_LINKS``): the description is the source's own text, the origin
and the link are set, the identification date is ``today`` and the owner is the acting user's person
when there is one and it is active. It needs the create grant of improvements and the read grant of
the source, and refuses a source in a state where an improvement makes no sense (``CLOSED_SOURCES``:
cancelled nonconformities, review actions and objectives, discarded opportunities); ``may_propose``
tells the screens. ``trend`` and ``trend_of`` count the improvements implemented by year and
quarter with their reviewed effectiveness (``trend_of`` is the part the management review uses).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from functools import partial
from typing import Any

from sqlalchemy import Integer, case, cast, false, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    MEJORA_LINKS, AccionRevision, Auditoria, EstadoAuditoriaEnum, EficaciaMejora, EstadoAccionRevision, EstadoMejora,
    EstadoNoConformidad, EstadoObjetivo, EstadoOportunidad, HallazgoAuditoria, Mejora,
    NoConformidad, ObjetivoCalidad, Oportunidad, OrigenMejora, Person,
)
from . import audit, crud, fields, people, policy
from .actor import Actor
from .attribution import stamp_updated
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

RESOURCE = Resource.IMPROVEMENTS
IDENTIFIED_IN_FUTURE = 'La fecha de identificación no puede ser futura.'
REVIEWER_IS_OWNER = 'La persona que revisa la eficacia no puede ser la responsable de la mejora.'
_LINK_TARGETS = {
    'no_conformidad_id': (NoConformidad, 'ninguna no conformidad'),
    'hallazgo_id': (HallazgoAuditoria, 'ningún hallazgo de auditoría'),
    'accion_revision_id': (AccionRevision, 'ninguna acción de revisión por la dirección'),
    'oportunidad_id': (Oportunidad, 'ninguna oportunidad'),
    'objetivo_id': (ObjetivoCalidad, 'ningún objetivo de calidad'),
}
# D18: the states of a source in which no improvement is proposed from it, by link column.
CLOSED_SOURCES = {
    'no_conformidad_id': (EstadoNoConformidad.cancelada,),
    'accion_revision_id': (EstadoAccionRevision.cancelada,),
    'oportunidad_id': (EstadoOportunidad.descartada,),
    'objetivo_id': (EstadoObjetivo.cancelado,),
}
AUDIT_CANCELLED = 'No se propone una mejora a partir de un hallazgo de una auditoría cancelada.'
SOURCE_CLOSED = 'No se propone una mejora a partir de un registro en estado «{estado}».'
NOT_A_SOURCE = 'El origen «{column}» no admite proponer una mejora.'
SPEC = crud.Spec(
    model=Mejora,
    resource=RESOURCE,
    not_found='Mejora no encontrada.',
    fields=(
        crud.Field('descripcion', partial(fields.text, required=True, strip=False), required=True),
        crud.Field('responsable_id', fields.integer, check=people.check_reference),
        crud.Field('origen', partial(fields.enum_member, enum_cls=OrigenMejora)),
        *(crud.Field(column, fields.integer) for column in MEJORA_LINKS),
        crud.Field('fecha_identificacion', fields.required_date, required=True),
        crud.Field('beneficio', partial(fields.text, strip=False)),
    ),
    order_by=(Mejora.id_mejora,),
)
get = partial(crud.get, SPEC)
delete = partial(crud.delete, SPEC)


def _today(value: Any) -> date:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError('today must be a date')
    return value


def _locked(session: Session, record_id: Any) -> Mejora:
    found = session.scalars(select(Mejora).where(Mejora.id_mejora == record_id)
                            .with_for_update().execution_options(populate_existing=True)
                            ).one_or_none() if people.is_db_id(record_id) else None
    if found is None:
        raise NotFound(SPEC.not_found)
    return found


def _check_link(session: Session, column: str, value: int) -> None:
    """A newly chosen link must name an existing record of its declared kind."""
    model, nothing = _LINK_TARGETS[column]
    found = session.get(model, value) if people.is_db_id(value) else None
    if found is None:
        raise ValidationError(f'El campo «{column}» no corresponde a {nothing}.')


def _check(session: Session, data: Mapping[str, Any], found: Mejora | None, today: date) -> None:
    if not isinstance(data, Mapping):
        raise ValidationError('Los datos deben ser un objeto con campos.')
    fields.reject_unknown(data, SPEC.writable)
    values = {f.name: f.clean(data, f.name) for f in SPEC.fields if f.name in data}

    def final(key: str) -> Any:
        return values.get(key, getattr(found, key, None))

    if 'fecha_identificacion' in values and values['fecha_identificacion'] > today:
        raise ValidationError(IDENTIFIED_IN_FUTURE)
    origin = final('origen') or OrigenMejora.otro
    for column, (needed, _) in MEJORA_LINKS.items():
        if final(column) is not None and origin is not needed:
            if column in values:
                raise ValidationError(
                    f'El campo «{column}» solo se admite con el origen «{needed.value}».')
            raise ValidationError(
                f'La mejora sigue vinculada a su origen «{needed.value}» por «{column}»; '
                'quita antes ese vínculo para cambiar el origen.')
        if values.get(column) is not None and values[column] != getattr(found, column, None):
            _check_link(session, column, values[column])
    if found is not None and found.revisor_eficacia_id is not None:
        if final('responsable_id') == found.revisor_eficacia_id:
            raise ValidationError(REVIEWER_IS_OWNER)


def create(session: Session, actor: Actor, data: Mapping[str, Any], *, today: date) -> Mejora:
    """Propose an improvement; only description and identification date are required."""
    policy.require(actor, Action.CREATE, RESOURCE)
    _check(session, data, None, _today(today))
    return crud.create(SPEC, session, actor, data)


def update(session: Session, actor: Actor, record_id: int, data: Mapping[str, Any], *,
           today: date) -> Mejora:
    """Edit ordinary fields; a no-op leaves attribution and audit history unchanged."""
    policy.require(actor, Action.UPDATE, RESOURCE)
    # Unknown fields are rejected before loading a record, as in qms_changes.
    if isinstance(data, Mapping):
        fields.reject_unknown(data, SPEC.writable)
    found = _locked(session, record_id)
    _check(session, data, found, _today(today))
    return crud.update(SPEC, session, actor, record_id, data)


def _sources() -> dict[str, tuple[Any, str]]:
    """The loader (it checks the read grant) and the text field of each source, by column."""
    from . import audit_findings, management_reviews, nonconformities, quality_objectives, risks

    return {
        'no_conformidad_id': (nonconformities.get, 'descripcion'),
        'hallazgo_id': (audit_findings.get, 'descripcion'),
        'accion_revision_id': (management_reviews.actions.get, 'descripcion'),
        'oportunidad_id': (risks.opportunities.get, 'titulo'),
        'objetivo_id': (quality_objectives.objectives.get, 'titulo'),
    }


def _finding_of_cancelled_audit(session: Session | None, column: str, source: Any) -> bool:
    """Whether ``source`` is a finding of a cancelled audit (needs ``session`` to look it up)."""
    if column != 'hallazgo_id' or session is None or source is None:
        return False
    audit_state = session.scalar(select(Auditoria.estado).where(
        Auditoria.id == source.auditoria_id))
    return audit_state is EstadoAuditoriaEnum.CANCELADA


def may_propose(actor: Actor, column: str, source: Any, *, session: Session | None = None) -> bool:
    """Whether ``actor`` may propose an improvement from ``source`` (a record of ``column``).

    A finding of a cancelled audit is only refused when ``session`` is given to look the audit up.
    """
    return (column in MEJORA_LINKS and policy.can(actor, Action.CREATE, RESOURCE)
            and getattr(source, 'estado', None) not in CLOSED_SOURCES.get(column, ())
            and not _finding_of_cancelled_audit(session, column, source))


def open_for(session: Session, column: str, source_id: int) -> Mejora | None:
    """The improvement that already cites this source and is still open, if any.

    Open means neither cancelled nor effectiveness-reviewed. No policy check: ``propose`` makes
    them. The lowest id wins.
    """
    if column not in MEJORA_LINKS:
        return None
    return session.scalars(select(Mejora).where(
        getattr(Mejora, column) == source_id,
        Mejora.estado.not_in((EstadoMejora.cancelada, EstadoMejora.eficacia_revisada)))
        .order_by(Mejora.id_mejora).limit(1)).first()


def propose(session: Session, actor: Actor, column: str, source_id: int, *,
            today: date) -> Mejora:
    """Create the improvement that cites a source record, prefilled from it (D18).

    When an open improvement already cites the source (a double click), that one is returned
    instead of a duplicate; ``open_for`` tells the two cases apart before the call.

    Raises:
        PermissionDenied: Without the create grant of improvements or the read grant of the source.
        NotFound: Unknown source.
        ValidationError: ``column`` is not a source, or the source is cancelled or discarded.
    """
    policy.require(actor, Action.CREATE, RESOURCE)
    if column not in MEJORA_LINKS:
        raise ValidationError(NOT_A_SOURCE.format(column=column))
    load, text = _sources()[column]
    source = load(session, actor, source_id)
    # Lock the source row so two overlapping proposals serialize on the open-improvement check.
    model = _LINK_TARGETS[column][0]
    source = session.scalars(select(model).where(model.id == source.id).with_for_update()
                             .execution_options(populate_existing=True)).one()
    if _finding_of_cancelled_audit(session, column, source):
        raise ValidationError(AUDIT_CANCELLED)
    if not may_propose(actor, column, source):
        raise ValidationError(SOURCE_CLOSED.format(estado=source.estado.value.lower()))
    existing = open_for(session, column, source_id)
    if existing is not None:
        return existing
    data: dict[str, Any] = {
        'descripcion': getattr(source, text), 'origen': MEJORA_LINKS[column][0],
        column: source.id, 'fecha_identificacion': _today(today)}
    owner = people.of_user(session, actor.user_id)
    person = session.get(Person, owner) if owner is not None else None
    if person is not None and person.activo:
        data['responsable_id'] = person.id
    return create(session, actor, data, today=today)


def trend(session: Session, actor: Actor) -> dict[str, list[dict[str, Any]]]:
    """The effectiveness trend of every implemented improvement (read grant); see ``trend_of``."""
    policy.require(actor, Action.READ, RESOURCE)
    return trend_of(session)


def trend_of(session: Session, *, until: date | None = None,
             quarters: int | None = None) -> dict[str, list[dict[str, Any]]]:
    """Implemented improvements by quarter and year, from the day each was implemented.

    ``trimestres`` and ``anios`` (ascending) count ``implantadas``, the ``eficaces`` and
    ``no_eficaces`` reviews, the ``pendientes`` of review (still ``implantada``) and the
    ``tasa_eficacia``: the percentage of effective ones among the reviewed, one decimal, ``None``
    without reviews. ``until`` leaves out later implementations and ``quarters`` keeps only the
    last quarters (the yearly totals still cover the whole of every year shown). Counted in the database by month and folded into quarters here (SQLite has no
    quarter to extract). No policy check: for the management review.
    """
    day = Mejora.fecha_implementacion
    year, month = (cast(func.extract(part, day), Integer) for part in ('year', 'month'))
    query = (select(
        year, month, func.count(),
        func.sum(case((Mejora.eficacia == EficaciaMejora.eficaz, 1), else_=0)),
        func.sum(case((Mejora.eficacia == EficaciaMejora.no_eficaz, 1), else_=0)),
        func.sum(case((Mejora.estado == EstadoMejora.implantada, 1), else_=0)))
        .where(day.is_not(None)).group_by(year, month))
    if until is not None:
        query = query.where(day <= until)
    by_quarter: dict[tuple[int, int], list[int]] = {}
    for y, m, total, effective, ineffective, pending in session.execute(query):
        figures = by_quarter.setdefault((y, (m - 1) // 3 + 1), [0, 0, 0, 0])
        for position, value in enumerate((total, effective, ineffective, pending)):
            figures[position] += int(value or 0)
    keys = sorted(by_quarter)[-quarters:] if quarters else sorted(by_quarter)
    # Yearly totals cover every quarter of a year shown, not only the retained ones.
    shown_years = {y for y, _ in keys}
    by_year: dict[int, list[int]] = {}
    for (y, q), figures in by_quarter.items():
        if y in shown_years:
            yearly = by_year.setdefault(y, [0, 0, 0, 0])
            for position, value in enumerate(figures):
                yearly[position] += value

    def row(figures: list[int], **period: int) -> dict[str, Any]:
        total, effective, ineffective, pending = figures
        reviewed = effective + ineffective
        return {**period, 'implantadas': total, 'eficaces': effective,
                'no_eficaces': ineffective, 'pendientes': pending,
                'tasa_eficacia': round(100 * effective / reviewed, 1) if reviewed else None}

    return {'trimestres': [row(by_quarter[key], anio=key[0], trimestre=key[1]) for key in keys],
            'anios': [row(by_year[y], anio=y) for y in sorted(by_year)]}


def _conditions(estado: EstadoMejora | str | None = None,
                origen: OrigenMejora | str | None = None,
                responsable_id: int | None = None) -> list[Any]:
    where = []
    for key, value, members in (('estado', estado, EstadoMejora), ('origen', origen, OrigenMejora)):
        if value is not None:
            where.append(getattr(Mejora, key) == fields.enum_member({key: value}, key, members))
    if responsable_id is not None:
        where.append(Mejora.responsable_id == responsable_id
                     if people.is_db_id(responsable_id) else false())
    return where


def list_(session: Session, actor: Actor, *, estado: EstadoMejora | str | None = None,
          origen: OrigenMejora | str | None = None,
          responsable_id: int | None = None) -> list[Mejora]:
    policy.require(actor, Action.READ, RESOURCE)
    return crud.list_(SPEC, session, actor, _conditions(estado, origen, responsable_id))


def list_page(session: Session, actor: Actor, *, estado: EstadoMejora | str | None = None,
              origen: OrigenMejora | str | None = None, responsable_id: int | None = None,
              page: int = 1, per_page: int = crud.DEFAULT_PER_PAGE) -> tuple[list[Mejora], int]:
    policy.require(actor, Action.READ, RESOURCE)
    return crud.list_page(SPEC, session, actor, _conditions(estado, origen, responsable_id),
                          page=page, per_page=per_page)


def _may(actor: Actor) -> bool:
    return policy.can(actor, Action.UPDATE, RESOURCE) and actor.channel == 'web'


def may_approve(actor: Actor, mejora: Mejora | None = None) -> bool:
    return _may(actor) and (mejora is None or mejora.estado is EstadoMejora.propuesta)


def may_implement(actor: Actor, mejora: Mejora | None = None) -> bool:
    return _may(actor) and (mejora is None or mejora.estado is EstadoMejora.aprobada)


def may_review_effectiveness(actor: Actor, mejora: Mejora | None = None) -> bool:
    return _may(actor) and (mejora is None or mejora.estado is EstadoMejora.implantada)


def may_cancel(actor: Actor, mejora: Mejora | None = None) -> bool:
    return _may(actor) and (mejora is None or mejora.estado in (
        EstadoMejora.propuesta, EstadoMejora.aprobada))


def _begin(session: Session, actor: Actor, record_id: int, today: date) -> Mejora:
    if not _may(actor):
        raise PermissionDenied()
    _today(today)
    return _locked(session, record_id)


def _move(session: Session, actor: Actor, found: Mejora, **values: Any) -> Mejora:
    before = audit.snapshot(found)
    for key, value in values.items():
        setattr(found, key, value)
    stamp_updated(found, actor)
    try:
        audit.record(session, actor, 'update', found, before=before)
        session.flush()
    except IntegrityError as exc:
        raise Conflict() from exc
    return found


def approve(session: Session, actor: Actor, record_id: int, *, today: date) -> Mejora:
    """Approve a proposal, recording the acting user's person and today's date."""
    found = _begin(session, actor, record_id, today)
    if found.estado is not EstadoMejora.propuesta:
        raise ValidationError('Solo se aprueba una mejora propuesta.')
    approver = people.of_user(session, actor.user_id)
    if approver is None:
        raise ValidationError('Tu usuario no está vinculado a ninguna persona; vincúlalo para aprobar la mejora.')
    if today < found.fecha_identificacion:
        raise ValidationError('La aprobación no puede ser anterior a la identificación.')
    return _move(session, actor, found, estado=EstadoMejora.aprobada,
                 aprobado_por_id=approver, fecha_aprobacion=today)


def implement(session: Session, actor: Actor, record_id: int, *, fecha: date,
              today: date) -> Mejora:
    """Record actual implementation, between approval and today, inclusive."""
    found = _begin(session, actor, record_id, today)
    if found.estado is not EstadoMejora.aprobada:
        raise ValidationError('Solo se implanta una mejora aprobada.')
    fecha = fields.required_date({'fecha_implementacion': fecha}, 'fecha_implementacion')
    if fecha > today:
        raise ValidationError('La fecha de implantación no puede ser futura.')
    if fecha < found.fecha_aprobacion:
        raise ValidationError('La fecha de implantación no puede ser anterior a la aprobación.')
    return _move(session, actor, found, estado=EstadoMejora.implantada, fecha_implementacion=fecha)


def review_effectiveness(session: Session, actor: Actor, record_id: int, *,
                         eficacia: EficaciaMejora | str, fecha: date, today: date,
                         comentario: str | None = None) -> Mejora:
    """Review an implementation independently; ineffective results need a comment."""
    found = _begin(session, actor, record_id, today)
    if found.estado is not EstadoMejora.implantada:
        raise ValidationError('Solo se revisa la eficacia de una mejora implantada.')
    result = fields.enum_member({'eficacia': eficacia}, 'eficacia', EficaciaMejora)
    fecha = fields.required_date({'fecha_eficacia': fecha}, 'fecha_eficacia')
    comment = fields.text({'comentario_eficacia': comentario}, 'comentario_eficacia')
    if result is EficaciaMejora.no_eficaz and comment is None:
        raise ValidationError('Explica por qué la mejora no ha sido eficaz («comentario_eficacia»).')
    if fecha < found.fecha_implementacion or fecha > today:
        raise ValidationError('La revisión de eficacia debe estar entre la implantación y hoy.')
    reviewer = people.of_user(session, actor.user_id)
    if reviewer is None:
        raise ValidationError('Tu usuario no está vinculado a ninguna persona; vincúlalo para revisar la eficacia.')
    if reviewer == found.responsable_id:
        raise ValidationError(REVIEWER_IS_OWNER)
    return _move(session, actor, found, estado=EstadoMejora.eficacia_revisada, eficacia=result,
                 fecha_eficacia=fecha, revisor_eficacia_id=reviewer, comentario_eficacia=comment)


def cancel(session: Session, actor: Actor, record_id: int, *, motivo: str | None,
           today: date) -> Mejora:
    """Cancel a proposal or approval with a reason; preserve any approval evidence."""
    found = _begin(session, actor, record_id, today)
    if found.estado not in (EstadoMejora.propuesta, EstadoMejora.aprobada):
        raise ValidationError('Solo se cancela una mejora propuesta o aprobada.')
    reason = fields.text({'motivo_cancelacion': motivo}, 'motivo_cancelacion')
    if reason is None:
        raise ValidationError('Indica el motivo de la cancelación («motivo_cancelacion»).')
    return _move(session, actor, found, estado=EstadoMejora.cancelada,
                 motivo_cancelacion=reason, fecha_cancelacion=today)
