"""Read-only, on-request satisfaction analysis (9.1.2), shared by web/MCP/reporting.

Inclusive survey cohort: fecha_encuesta. Received cohort: fecha_recepcion,
counted by CURRENT state (open = recibida/respondida; cancelled is separate).
Response cohort: fecha_respuesta, irrespective of receipt date; mean calendar
days from fecha_recepcion to fecha_respuesta, not closing time. Customer rows
include anyone in any of these cohorts. This service stores no observations;
management reviews freeze its output with their other inputs when held.
"""
from decimal import Decimal

from sqlalchemy import or_, select

from ..models import Cliente, EstadoReclamacion as State, Reclamacion, SatisfaccionCliente
from . import policy, satisfaction_targets
from .policy import Action, Resource

FIGURES = (
    ('encuestas', 'Número de encuestas'),
    ('media_encuestas', 'Media de encuestas'),
    ('recibidas', 'Reclamaciones recibidas'),
    ('abiertas', 'Abiertas actualmente'),
    ('cerradas', 'Cerradas actualmente'),
    ('canceladas', 'Canceladas actualmente'),
    ('respuestas', 'Respuestas del periodo'),
    ('plazo_respuesta', 'Plazo medio de respuesta (días)'),
)


def _mean(values):
    return sum(values, Decimal(0)) / len(values) if values else None


def _metrics(surveys, received, responses):
    return {
        'encuestas': len(surveys),
        'media_encuestas': _mean([s.puntuacion for s in surveys]),
        'recibidas': len(received),
        'abiertas': sum(r.estado in (State.recibida, State.respondida) for r in received),
        'cerradas': sum(r.estado is State.cerrada for r in received),
        'canceladas': sum(r.estado is State.cancelada for r in received),
        'respuestas': len(responses),
        'plazo_respuesta': _mean([(r.fecha_respuesta - r.fecha_recepcion).days for r in responses]),
    }


def _json_metrics(metrics):
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in metrics.items()}


def analyse(session, actor, periodo_desde, periodo_hasta):
    """Return JSON-safe totals, per-customer metrics and applicable target comparisons.

    No data means sin datos, including a complaint-count target when there are
    no received complaints. Comparisons use unrounded means and include equality.
    Only non-retired targets containing the entire requested period apply.
    """
    for resource in (Resource.CUSTOMER_SATISFACTION, Resource.COMPLAINTS,
                     Resource.SATISFACTION_TARGETS, Resource.CUSTOMERS):
        policy.require(actor, Action.READ, resource)
    return in_period(session, periodo_desde, periodo_hasta)


def in_period(session, periodo_desde, periodo_hasta):
    """The same analysis for adapters that own authorization (review/monthly report).

    Like conformity_analysis.in_period, this does not require the underlying
    registers' grants: the enclosing review/report owns its read access.
    """
    satisfaction_targets.validate_period(periodo_desde, periodo_hasta)
    surveys = list(session.scalars(select(SatisfaccionCliente).where(
        SatisfaccionCliente.fecha_encuesta.between(periodo_desde, periodo_hasta))))
    complaints = list(session.scalars(select(Reclamacion).where(or_(
        Reclamacion.fecha_recepcion.between(periodo_desde, periodo_hasta),
        Reclamacion.fecha_respuesta.between(periodo_desde, periodo_hasta)))))
    received = [r for r in complaints if periodo_desde <= r.fecha_recepcion <= periodo_hasta]
    responses = [r for r in complaints if r.fecha_respuesta is not None
                 and periodo_desde <= r.fecha_respuesta <= periodo_hasta]
    metrics = _metrics(surveys, received, responses)
    ids = {r.cliente_id for r in [*surveys, *complaints]}
    customers = list(session.scalars(select(Cliente).where(Cliente.id.in_(ids))
                                     .order_by(Cliente.nombre, Cliente.id))) if ids else []
    breakdown = [{'cliente_id': c.id, 'cliente': c.nombre, 'metricas': _json_metrics(_metrics(
        [s for s in surveys if s.cliente_id == c.id],
        [r for r in received if r.cliente_id == c.id],
        [r for r in responses if r.cliente_id == c.id]))} for c in customers]
    comparisons = []
    real_values = {'media_encuestas': metrics['media_encuestas'],
                   'numero_reclamaciones': metrics['recibidas'] if received else None,
                   'plazo_respuesta': metrics['plazo_respuesta']}
    spec = satisfaction_targets.SPEC
    targets = session.scalars(select(spec.model).where(
        *satisfaction_targets._conditions(retirada=False)).order_by(*spec.order_by))
    for target in targets:
        if not target.periodo_desde <= periodo_desde <= periodo_hasta <= target.periodo_hasta:
            continue
        real = real_values[target.indicador.name]
        met = real is not None and (real >= target.valor_objetivo if target.sentido.name == 'minimo'
                                    else real <= target.valor_objetivo)
        comparisons.append({'id': target.id, 'indicador': target.indicador.name,
            'etiqueta': target.indicador.value, 'valor_objetivo': str(target.valor_objetivo),
            'sentido': target.sentido.name, 'periodo_desde': target.periodo_desde.isoformat(),
            'periodo_hasta': target.periodo_hasta.isoformat(),
            'valor_real': float(real) if isinstance(real, Decimal) else real,
            'resultado': 'sin datos' if real is None else 'cumplida' if met else 'no cumplida'})
    return {'periodo_desde': periodo_desde.isoformat(), 'periodo_hasta': periodo_hasta.isoformat(),
            'totales': _json_metrics(metrics), 'clientes': breakdown, 'metas': comparisons}
