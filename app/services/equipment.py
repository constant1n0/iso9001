"""Equipment suitability from dated, append-only checks (7.1.5).

The equipment row serializes check creation and master edits. The latest check
(date, then id) determines suitability; backdated entries are refused so that
a failure cannot be concealed behind an existing successful check. Failed checks
require impact assessment and actions; only a later success can restore fitness.
"""
from collections.abc import Mapping
from datetime import date, datetime
from functools import partial
from typing import Any

from sqlalchemy.orm import Session
from .actor import Actor

from sqlalchemy import exists, false, select
from sqlalchemy.orm import aliased

from ..models import (EquipoMedicion, ComprobacionEquipo, TipoComprobacionEquipo,
                      ResultadoComprobacionEquipo)
from . import crud, equipment_certificates, fields, people, policy
from .errors import Conflict, NotFound, ValidationError
from .policy import Action, Resource
from .quality_objectives import Register

RESOURCE = Resource.MEASURING_EQUIPMENT
IMMUTABLE = 'Las comprobaciones no se modifican ni se eliminan; registra una nueva.'
BACKDATED = 'La comprobación no puede ser anterior a la última registrada.'
REPLAYED_SUCCESS = ('La comprobación apta repite una ya registrada; para recuperar el equipo '
                    'registra una nueva comprobación con otra referencia o certificado.')
IMPACT_REQUIRED = 'Un resultado no apto requiere evaluar las mediciones anteriores e indicar las acciones.'
NEXT_REQUIRED = 'Un resultado apto requiere una próxima fecha posterior a la comprobación.'
NO_NEXT = 'Un resultado no apto no admite próxima fecha; registra una nueva comprobación para recuperarlo.'
UNKNOWN_STANDARD = 'El campo «patron_id» no corresponde a ningún equipo.'
SELF_STANDARD = 'El equipo patrón no puede ser el mismo equipo que se comprueba.'
RETIRED_STANDARD = 'El equipo patrón está retirado.'
ANSWER_REQUIRED = 'El campo «{}» es obligatorio: indica sí o no.'
OBSERVATION_REQUIRED = ('Si la etiqueta no se actualizó o la protección no estaba intacta, '
                        'indica una observación.')
UNFIT_STANDARD = ('El equipo patrón debe tener una última comprobación apta '
                  'en la fecha indicada o anterior.')


def _boolean(data: Mapping[str, Any], key: str) -> bool:
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError('El campo «retirado» debe ser verdadero o falso.')
    return value


def _optional_date(data: Mapping[str, Any], key: str) -> date | None:
    return None if data[key] is None else fields.required_date(data, key)


def _answer(data: Mapping[str, Any], key: str) -> bool:
    """A mandatory yes/no answer; the column stays nullable only for older checks."""
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError(ANSWER_REQUIRED.format(key))
    return value


EQUIPMENT_SPEC = crud.Spec(
    model=EquipoMedicion, resource=RESOURCE, not_found='Equipo no encontrado.',
    fields=(
        crud.Field('codigo', partial(fields.text, required=True, max_length=50), required=True),
        crud.Field('nombre', partial(fields.text, required=True, max_length=200), required=True),
        crud.Field('numero_serie', partial(fields.text, max_length=100)),
        crud.Field('ubicacion', partial(fields.text, max_length=200)),
        crud.Field('uso_previsto', fields.text),
        crud.Field('identificacion_estado', fields.text),
        crud.Field('medidas_proteccion', fields.text),
        crud.Field('responsable_id', fields.integer, check=people.check_reference),
        crud.Field('retirado', _boolean),
    ),
    order_by=(EquipoMedicion.codigo, EquipoMedicion.id),
    conflict='Ya existe un equipo con ese código.',
)
CHECK_SPEC = crud.Spec(
    model=ComprobacionEquipo, resource=RESOURCE, not_found='Comprobación no encontrada.',
    fields=(
        crud.Field('equipo_id', partial(fields.integer, required=True), required=True),
        crud.Field('patron_id', fields.integer),
        crud.Field('fecha', fields.required_date, required=True),
        crud.Field('tipo', partial(fields.enum_member, enum_cls=TipoComprobacionEquipo), required=True),
        crud.Field('resultado', partial(fields.enum_member, enum_cls=ResultadoComprobacionEquipo), required=True),
        crud.Field('realizado_por', partial(fields.text, required=True, max_length=200), required=True),
        crud.Field('referencia', partial(fields.text, required=True), required=True),
        crud.Field('certificado', partial(fields.text, max_length=200)),
        crud.Field('fecha_proxima', _optional_date),
        crud.Field('evaluacion_impacto', fields.text),
        crud.Field('acciones', fields.text),
        crud.Field('etiqueta_actualizada', _answer, required=True),
        crud.Field('proteccion_intacta', _answer, required=True),
        crud.Field('observacion_proteccion', fields.text),
    ),
    order_by=(ComprobacionEquipo.fecha.desc(), ComprobacionEquipo.id.desc()),
)


# The status-label and protection answers describe the equipment's condition, not
# the calibration evidence, so they never decide whether a success is a replay.
PROTECTION_FIELDS = frozenset(('etiqueta_actualizada', 'proteccion_intacta',
                               'observacion_proteccion'))


def _check_evidence(data: Mapping[str, Any]) -> tuple[Any, ...]:
    """Compare only user-supplied evidence, with the register's normalization."""
    return tuple(field.clean({field.name: data.get(field.name)}, field.name)
                 for field in CHECK_SPEC.fields
                 if field.name != 'equipo_id' and field.name not in PROTECTION_FIELDS)


def _lock(session: Session, equipment_id: int) -> EquipoMedicion:
    if not people.is_db_id(equipment_id):
        raise ValidationError('El campo «equipo_id» no corresponde a ningún equipo.')
    found = session.scalar(select(EquipoMedicion).where(
        EquipoMedicion.id == equipment_id).with_for_update()
        .execution_options(populate_existing=True))
    if found is None:
        raise NotFound(EQUIPMENT_SPEC.not_found)
    return found


def latest(session: Session, equipment_id: int, *, on_or_before: date | None = None
           ) -> ComprobacionEquipo | None:
    """Most recent immutable check; equal dates use insertion order."""
    query = select(ComprobacionEquipo).where(ComprobacionEquipo.equipo_id == equipment_id)
    if on_or_before is not None:
        query = query.where(ComprobacionEquipo.fecha <= on_or_before)
    return session.scalar(query.order_by(*CHECK_SPEC.order_by).limit(1))


def _lock_check_equipment(session: Session, values: Mapping[str, Any]) -> EquipoMedicion:
    """Serialize both histories and withdrawal, always locking in equipment id order."""
    equipment_id, standard_id = values['equipo_id'], values.get('patron_id')
    if standard_id is not None and not people.is_db_id(standard_id):
        raise ValidationError(UNKNOWN_STANDARD)
    locked = {}
    for identity in sorted({equipment_id} | ({standard_id} if standard_id is not None else set())):
        try:
            locked[identity] = _lock(session, identity)
        except NotFound as exc:
            key = 'equipo_id' if identity == equipment_id else 'patron_id'
            raise ValidationError(f'El campo «{key}» no corresponde a ningún equipo.') from exc
    if standard_id is not None:
        if standard_id == equipment_id:
            raise ValidationError(SELF_STANDARD)
        if locked[standard_id].retirado:
            raise ValidationError(RETIRED_STANDARD)
        check = latest(session, standard_id, on_or_before=values['fecha'])
        if check is None or check.resultado is not ResultadoComprobacionEquipo.apto:
            raise ValidationError(UNFIT_STANDARD)
    return locked[equipment_id]


def status(session: Session, item: EquipoMedicion, *, today: date) -> str:
    """Read-only suitability; a due date is valid through that entire day."""
    check = None if item.retirado else latest(session, item.id)
    return status_from_check(item, check, today=today)


def status_from_check(item: EquipoMedicion, check: ComprobacionEquipo | None,
                      *, today: date) -> str:
    """Derive suitability without reading another check or changing stored data."""
    if item.retirado:
        return 'retirado'
    if check is None:
        return 'sin_comprobar'
    if check.resultado is ResultadoComprobacionEquipo.no_apto:
        return 'no_apto'
    return 'vencido' if check.fecha_proxima < today else 'apto'


def _update_equipment(session: Session, actor: Actor, equipment_id: int,
                      data: Mapping[str, Any]) -> EquipoMedicion:
    policy.require(actor, Action.UPDATE, RESOURCE)
    _lock(session, equipment_id)
    return crud.update(EQUIPMENT_SPEC, session, actor, equipment_id, data)


def _delete_equipment(session: Session, actor: Actor, equipment_id: int) -> None:
    policy.require(actor, Action.DELETE, RESOURCE)
    _lock(session, equipment_id)
    if latest(session, equipment_id) is not None:
        raise Conflict('No se puede eliminar un equipo con comprobaciones; retíralo en su lugar.')
    crud.delete(EQUIPMENT_SPEC, session, actor, equipment_id)


def _create_check(session: Session, actor: Actor, data: Mapping[str, Any],
                  *, today: date, certificate=None) -> ComprobacionEquipo:
    policy.require(actor, Action.CREATE, RESOURCE)
    if not isinstance(today, date) or isinstance(today, datetime):
        raise ValueError('today must be a date')
    # Validate every field before acquiring the lock or adding audited rows.
    if not isinstance(data, Mapping):
        raise ValidationError('Los datos deben ser un objeto con campos.')
    fields.require_keys(data, frozenset(f.name for f in CHECK_SPEC.fields if f.required))
    values = crud._clean(CHECK_SPEC, session, data)
    if values['fecha'] > today:
        raise ValidationError('La fecha de comprobación no puede ser futura.')
    if not (values['etiqueta_actualizada'] and values['proteccion_intacta']) \
            and not values.get('observacion_proteccion'):
        raise ValidationError(OBSERVATION_REQUIRED)
    failed = values['resultado'] is ResultadoComprobacionEquipo.no_apto
    if failed and not all(values.get(key) for key in ('evaluacion_impacto', 'acciones')):
        raise ValidationError(IMPACT_REQUIRED)
    following = values.get('fecha_proxima')
    if failed and following is not None:
        raise ValidationError(NO_NEXT)
    if not failed and (following is None or following <= values['fecha']):
        raise ValidationError(NEXT_REQUIRED)
    item = _lock_check_equipment(session, values)
    previous = latest(session, item.id)
    if previous is not None and values['fecha'] < previous.fecha:
        raise ValidationError(BACKDATED)
    if previous is not None and previous.resultado is ResultadoComprobacionEquipo.no_apto and not failed:
        evidence = _check_evidence(values)
        # The equipment lock also serializes this search and the append below.
        candidates = session.scalars(select(ComprobacionEquipo).where(
            ComprobacionEquipo.equipo_id == item.id,
            ComprobacionEquipo.resultado == ResultadoComprobacionEquipo.apto,
            ComprobacionEquipo.fecha == values['fecha']))
        for candidate in candidates:
            recorded = {field.name: getattr(candidate, field.name) for field in CHECK_SPEC.fields}
            if _check_evidence(recorded) == evidence:
                raise ValidationError(REPLAYED_SUCCESS)
    created = crud.create(CHECK_SPEC, session, actor, values)
    if certificate is not None:
        equipment_certificates._record(session, actor, created.id, certificate)
    return created


def _immutable_update(session: Session, actor: Actor, record_id: int,
                      data: Mapping[str, Any], *, today: date) -> ComprobacionEquipo:
    policy.require(actor, Action.UPDATE, RESOURCE)
    crud.get(CHECK_SPEC, session, actor, record_id)
    raise ValidationError(IMMUTABLE)


def _immutable_delete(session: Session, actor: Actor, record_id: int) -> None:
    policy.require(actor, Action.DELETE, RESOURCE)
    crud.get(CHECK_SPEC, session, actor, record_id)
    raise ValidationError(IMMUTABLE)


# The suitability states ``status_from_check`` derives, which the list can also filter on.
STATES = ('apto', 'no_apto', 'vencido', 'sin_comprobar', 'retirado')


def _latest_check_id():
    """The id of each equipment's most recent check, in ``latest`` order, for the outer query."""
    return (select(ComprobacionEquipo.id)
            .where(ComprobacionEquipo.equipo_id == EquipoMedicion.id)
            .order_by(*CHECK_SPEC.order_by).limit(1)
            .correlate(EquipoMedicion).scalar_subquery())


def _state_conditions(estado: str, today: date | None) -> list[Any]:
    """The equipment ``status_from_check`` puts in ``estado`` on ``today``, as SQL."""
    if estado not in STATES:
        raise ValidationError('El filtro «estado» no es válido.')
    if estado == 'retirado':
        return [EquipoMedicion.retirado.is_(True)]
    where = [EquipoMedicion.retirado.is_(False)]
    if estado == 'sin_comprobar':
        return where + [~exists().where(ComprobacionEquipo.equipo_id == EquipoMedicion.id)]
    check = aliased(ComprobacionEquipo)
    if estado == 'no_apto':
        latest_is = check.resultado == ResultadoComprobacionEquipo.no_apto
    else:
        if today is None:
            raise ValueError('today is required for the apto and vencido states')
        # An «apto» check always has a next date; it is valid through that whole day.
        due = check.fecha_proxima < today if estado == 'vencido' else check.fecha_proxima >= today
        latest_is = (check.resultado == ResultadoComprobacionEquipo.apto) & due
    return where + [exists().where(check.id == _latest_check_id(), latest_is)]


def _equipment_conditions(codigo: str | None = None,
                          retirado: bool | None = None, estado: str | None = None, *,
                          today: date | None = None) -> list[Any]:
    """``estado`` narrows to one suitability state (``STATES``); «apto» and «vencido» need
    ``today``."""
    where = []
    if codigo:
        where.append(EquipoMedicion.codigo.ilike(f'%{codigo}%'))
    if retirado is not None:
        if not isinstance(retirado, bool):
            raise ValidationError('El filtro «retirado» debe ser verdadero o falso.')
        where.append(EquipoMedicion.retirado.is_(retirado))
    if estado is not None:
        where.extend(_state_conditions(estado, today))
    return where


def _check_conditions(equipo_id: int | None = None,
                      resultado: str | ResultadoComprobacionEquipo | None = None,
                      patron_id: int | None = None) -> list[Any]:
    where = []
    for column, identity in ((ComprobacionEquipo.equipo_id, equipo_id),
                             (ComprobacionEquipo.patron_id, patron_id)):
        if identity is not None:
            where.append(column == identity if people.is_db_id(identity) else false())
    if resultado is not None:
        value = fields.enum_member({'resultado': resultado}, 'resultado', ResultadoComprobacionEquipo)
        where.append(ComprobacionEquipo.resultado == value)
    return where


equipment = Register(EQUIPMENT_SPEC, _equipment_conditions,
                     partial(crud.create, EQUIPMENT_SPEC), _update_equipment, _delete_equipment)
checks = Register(CHECK_SPEC, _check_conditions,
                  _create_check, _immutable_update, _immutable_delete)
