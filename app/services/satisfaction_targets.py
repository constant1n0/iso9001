"""Editable satisfaction targets (9.1.2), using the satisfaction register's grant.

Dates are explicit and inclusive. Values use the existing Numeric(12, 4)
normalizer; survey targets use the survey score scale, complaint counts are
nonnegative integers, response days are nonnegative. No-op updates do not audit.
Targets are retired, never deleted; analysis does not create citations/history.
"""
from collections.abc import Mapping
from functools import partial

from ..models import IndicadorSatisfaccion as Indicator, MetaSatisfaccion, SentidoMetaSatisfaccion
from . import crud, fields, people, policy
from .errors import Conflict, ValidationError
from .policy import Action, Resource
from .quality_objectives import number
from .satisfaction import PUNTUACION_MIN, PUNTUACION_MAX

INVALID_PERIOD = 'El fin del periodo no puede ser anterior al inicio.'


def validate_period(start, end):
    fields.required_date({'periodo_desde': start}, 'periodo_desde')
    fields.required_date({'periodo_hasta': end}, 'periodo_hasta')
    if end < start:
        raise ValidationError(INVALID_PERIOD)


def _boolean(data, key):
    value = fields.boolean(data, key)
    if value is None:
        raise ValidationError(f'El campo «{key}» debe ser verdadero o falso.')
    return value


def _prepare(session, data, found):
    """Validate the complete candidate before CRUD mutates anything."""
    if not isinstance(data, Mapping):
        return data  # CRUD reports the mapping error
    values = crud._clean(SPEC, session, data, found)
    candidate = {f.name: getattr(found, f.name, None) for f in SPEC.fields} | values
    # Missing required fields are reported by CRUD; no partial validation hides them.
    fields.require_keys(data if found is None else candidate,
                        frozenset(f.name for f in SPEC.fields if f.required))
    validate_period(candidate['periodo_desde'], candidate['periodo_hasta'])
    value, indicator = candidate['valor_objetivo'], candidate['indicador']
    if indicator is Indicator.media_encuestas and not PUNTUACION_MIN <= value <= PUNTUACION_MAX:
        raise ValidationError('La puntuación objetivo debe estar entre 1 y 10.')
    if indicator is Indicator.numero_reclamaciones and (value < 0 or value != value.to_integral_value()):
        raise ValidationError('El número objetivo de reclamaciones debe ser un entero no negativo.')
    if value < 0:
        raise ValidationError('El plazo objetivo debe ser no negativo.')
    return data


SPEC = crud.Spec(
    model=MetaSatisfaccion, resource=Resource.SATISFACTION_TARGETS,
    not_found='Meta de satisfacción no encontrada.',
    fields=(
        crud.Field('periodo_desde', fields.required_date, required=True),
        crud.Field('periodo_hasta', fields.required_date, required=True),
        crud.Field('indicador', partial(fields.enum_member, enum_cls=Indicator), required=True),
        crud.Field('valor_objetivo', partial(number, required=True), required=True),
        crud.Field('sentido', partial(fields.enum_member, enum_cls=SentidoMetaSatisfaccion), required=True),
        crud.Field('responsable_id', fields.integer, check=people.check_reference),
        crud.Field('retirada', _boolean),
        crud.Field('notas', partial(fields.text, strip=False)),
    ),
    order_by=(MetaSatisfaccion.periodo_desde.desc(), MetaSatisfaccion.id.desc()),
    prepare=_prepare,
)
get = partial(crud.get, SPEC)
create = partial(crud.create, SPEC)
update = partial(crud.update, SPEC)


def _conditions(indicador=None, retirada=None, responsable_id=None):
    where = []
    if isinstance(indicador, Indicator):
        where.append(MetaSatisfaccion.indicador == indicador)
    elif isinstance(indicador, str) and indicador in Indicator.__members__:
        where.append(MetaSatisfaccion.indicador == Indicator[indicador])
    if isinstance(retirada, bool):
        where.append(MetaSatisfaccion.retirada.is_(retirada))
    if people.is_db_id(responsable_id):
        where.append(MetaSatisfaccion.responsable_id == responsable_id)
    return where


def list_(session, actor, *, indicador=None, retirada=None, responsable_id=None):
    return crud.list_(SPEC, session, actor, _conditions(indicador, retirada, responsable_id))


def list_page(session, actor, *, indicador=None, retirada=None, responsable_id=None,
              page=1, per_page=crud.DEFAULT_PER_PAGE):
    return crud.list_page(SPEC, session, actor, _conditions(indicador, retirada, responsable_id),
                          page=page, per_page=per_page)


def delete(session, actor, record_id):
    policy.require(actor, Action.DELETE, Resource.SATISFACTION_TARGETS)
    crud._load(SPEC, session, record_id)
    raise Conflict('Las metas se retiran en lugar de eliminarse.')
