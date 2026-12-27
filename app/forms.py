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

import enum
from decimal import Decimal

from markupsafe import Markup

from .models import (
    AwarenessMethod, AwarenessResult, LEADERSHIP_LABELS, LEADERSHIP_SUBCLAUSES,
    IndicadorSatisfaccion, SentidoMetaSatisfaccion,
    CATEGORIAS_POR_TIPO, CHANGE_LINKS, ESCALA_MAX, ESCALA_MIN, CanalContacto, CompetenceEvaluation,
    CompetenceType, DecisionOportunidad, DocumentCategory, EfectoCuestion, EficaciaAccion,
    EficaciaCambio, EstadoAccionObjetivo, EstadoAccionRevision, EstadoAccionRiesgo,
    EstadoAuditoriaEnum,
    EstadoCuestion, EstadoOportunidad, EstadoRiesgo, EstadoTareaCambio, FrecuenciaMedicion,
    GravedadNoConformidad, OrigenCambio, OrigenMejora, EficaciaMejora, OrigenNoConformidad, OrigenRiesgo,
    ResultadoVerificacion, RoleEnum, SentidoObjetivo, TipoAccionRevision, TipoContexto,
    TipoConfirmacion, TipoEncuesta, TipoHallazgo, TipoProceso, TipoSuministro, TratamientoRiesgo,
    TratamientoSalidaNoConforme, TipoComprobacionEquipo, ResultadoComprobacionEquipo,
    KnowledgeType, CommunicationChannel, CommunicationScope,
    TipoInfraestructura, TipoMantenimiento, ResultadoMantenimiento, FactorAmbiente,
    CustomerOrderKind, RequirementCheck, OrderReviewResult,
    ConclusionAuditoria, FrecuenciaAuditoria, MetodoAuditoria,
    DesignInputType, DesignOutputType, DesignControlKind, DesignControlResult, ProductionKind,
    ProductionControlKind, PreservationAspect, ProductionResult, PropertyIncidentKind, PostDeliveryKind,
    MetodoDisposicion, EstadoRecursoCapacitacion, ResultadoEvaluacionCapacitacion,
    TipoRecursoCapacitacion, MetodoVerificacionProveedor, ResultadoVerificacionProveedor,
)
from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import StringField, PasswordField, TextAreaField, BooleanField, SubmitField, DateField, IntegerField, SelectField, EmailField, SelectMultipleField
from wtforms import DecimalField, widgets
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, EqualTo, Email, Optional
from wtforms.validators import ValidationError
# Person pickers (``persona_id``, ``responsable_id``, ``auditor_id``): the
# routes fill the choices with ``person_choices``; the empty choice means no
# person. The legacy free-text name next to each picker is optional here: the
# service requires it only when no person is picked.
NO_PERSON = ('', '— Sin persona —')
CHOOSE_PERSON = ('', '— Elige una persona —')  # for pickers where a person is required


def optional_id(value):
    """Select value to a person id; the empty choice means no person (``None``)."""
    if value is None or value == '':
        return None
    return int(value)


YES_NO = [('', '— Elige una respuesta —'), ('si', 'Sí'), ('no', 'No')]


def optional_answer(value):
    """Yes/no select value to a boolean; the empty choice stays unanswered (``None``)."""
    if value is None or isinstance(value, bool):
        return value
    return {'si': True, 'no': False}.get(value)


def person_choices(people, empty=NO_PERSON):
    """Picker choices: the ``empty`` one, then each person; inactive ones are marked."""
    return [empty, *((p.id, p.nombre if p.activo else f'{p.nombre} (desactivada)')
                     for p in people)]


def person_field(label):
    return SelectField(label, coerce=optional_id, choices=[NO_PERSON])


# The external provider a nonconformity names (EP4 of ``external-providers``).
NO_PROVIDER = ('', '— Sin proveedor —')
NO_PROCESS = ('', '— Sin proceso —')


def provider_choices(providers):
    """The empty choice, then each provider (``Proveedor``) in the given order."""
    return [NO_PROVIDER, *((p.id, p.nombre) for p in providers)]


class BaseForm(FlaskForm):
    """Base form: validation messages in Spanish.

    Uses the translations bundled with WTForms (Flask-WTF's own i18n needs
    Flask-Babel, so it is disabled with WTF_I18N_ENABLED = False).
    """

    class Meta:
        locales = ('es_ES', 'es')


class SatisfactionTargetForm(BaseForm):
    """Period target; the service validates indicator-specific domains."""

    periodo_desde = DateField('Inicio del periodo', validators=[DataRequired()])
    periodo_hasta = DateField('Fin del periodo', validators=[DataRequired()])
    indicador = SelectField('Indicador', choices=[(m.name, m.value) for m in IndicadorSatisfaccion])
    valor_objetivo = DecimalField('Valor objetivo', places=4, validators=[InputRequired()])
    sentido = SelectField('Sentido', choices=[(m.name, m.value) for m in SentidoMetaSatisfaccion])
    responsable_id = person_field('Responsable')
    retirada = BooleanField('Retirada')
    notas = TextAreaField('Notas')


class ProductReleaseForm(BaseForm):
    """Draft identity; decision fields are never accepted here."""

    order_id = SelectField('Orden terminada', coerce=optional_id, choices=[],
                           validators=[DataRequired()])
    notes = TextAreaField('Notas')


class ReleaseAuthorizationForm(BaseForm):
    """Explicit concession; decision date and identity come only from the server."""

    concession = BooleanField('Con concesión')
    concession_reason = TextAreaField('Motivo de la concesión')
    concession_approver_id = person_field('Persona que aprueba la concesión')
    customer_approval_date = DateField('Fecha de aprobación del cliente', validators=[Optional()])
    customer_approval_means = StringField('Medio o referencia de aprobación del cliente')


class ReleaseRejectionForm(BaseForm):
    """A rejection always retains its reason."""

    reason = TextAreaField('Motivo del rechazo', validators=[DataRequired()])


class ReleaseVerificationForm(BaseForm):
    """The route supplies the immutable release citation."""

    criterion = TextAreaField('Criterio', validators=[DataRequired()])
    result = SelectField('Resultado', choices=[(m.name, m.value) for m in ProductionResult])
    evidence = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    person_id = SelectField('Persona', coerce=optional_id, choices=[],
                            validators=[DataRequired()])
    date = DateField('Fecha', validators=[DataRequired()])


class PostDeliveryForm(BaseForm):
    """Pending obligation; dated outcomes use separate web-only forms."""

    description = TextAreaField('Obligación o descripción', validators=[DataRequired()])
    kind = SelectField('Tipo', choices=[(m.name, m.value) for m in PostDeliveryKind])
    source = TextAreaField('Origen o fundamento del requisito')
    responsible_id = person_field('Responsable')
    due_date = DateField('Fecha prevista', validators=[DataRequired()])
    customer_id = SelectField('Cliente', coerce=optional_id, choices=[])
    complaint_id = SelectField('Reclamación', coerce=optional_id, choices=[])
    nonconformity_id = SelectField('No conformidad', coerce=optional_id, choices=[])
    order_ids = SelectMultipleField('Órdenes vinculadas (elige «Sin órdenes» para vaciar)', coerce=optional_id, choices=[])


class PostDeliveryCompletionForm(BaseForm):
    """Dated result with evidence, never an uploaded file."""

    result_date = DateField('Fecha del resultado', validators=[DataRequired()])
    result = TextAreaField('Resultado', validators=[DataRequired()])
    evidence = TextAreaField('Evidencia o referencia', validators=[DataRequired()])


class PostDeliveryCancellationForm(BaseForm):
    """Dated cancellation reason retained in history."""

    result_date = DateField('Fecha de anulación', validators=[DataRequired()])
    reason = TextAreaField('Motivo de anulación', validators=[DataRequired()])


class PropertyForm(BaseForm):
    """Custody fields; lifecycle and incidents use separate POST forms."""

    customer_id = SelectField('Dueño: cliente', coerce=optional_id, choices=[])
    provider_id = SelectField('Dueño: proveedor', coerce=optional_id, choices=[])
    identification = StringField('Identificación', validators=[DataRequired()])
    description = TextAreaField('Descripción', validators=[DataRequired()])
    reference = StringField('Referencia o número de serie')
    received_date = DateField('Fecha de recepción', validators=[DataRequired()])
    responsible_id = person_field('Responsable de custodia')
    location = StringField('Ubicación', validators=[DataRequired()])
    condition = TextAreaField('Estado en la recepción', validators=[DataRequired()])
    order_ids = SelectMultipleField('Órdenes vinculadas (elige «Sin órdenes» para vaciar)', coerce=optional_id, choices=[])


class PropertyTransitionForm(BaseForm):
    """Web-only return or disposal evidence."""

    target = SelectField('Destino', choices=[('returned', 'Devuelta'), ('disposed', 'Dada de baja')])
    terminal_date = DateField('Fecha de devolución o baja', validators=[DataRequired()])
    terminal_note = TextAreaField('Nota de devolución o baja', validators=[DataRequired()])


class PropertyIncidentForm(BaseForm):
    """Append-only incident; the URL supplies its immutable parent."""

    date = DateField('Fecha', validators=[DataRequired()])
    kind = SelectField('Tipo', choices=[(m.name, m.value) for m in PropertyIncidentKind])
    description = TextAreaField('Descripción', validators=[DataRequired()])
    owner_notified = SelectField('Dueño notificado', choices=[('true', 'Sí'), ('false', 'No')])
    notification_date = DateField('Fecha de notificación', validators=[DataRequired()])
    notification_means = StringField('Medio o referencia de notificación', validators=[DataRequired()])
    complaint_id = SelectField('Reclamación', coerce=optional_id, choices=[])
    nonconformity_id = SelectField('No conformidad', coerce=optional_id, choices=[])


class ProductionChangeForm(BaseForm):
    """Proposed production change; decisions use separate web-only forms."""

    reason = TextAreaField('Motivo', validators=[DataRequired()])
    description = TextAreaField('Descripción del cambio', validators=[DataRequired()])
    review = TextAreaField('Revisión de los resultados (obligatoria antes de autorizar)')
    actions = TextAreaField('Acciones', validators=[DataRequired()])
    order_ids = SelectMultipleField('Órdenes afectadas', coerce=int, choices=[],
                                     validators=[DataRequired()])
    design_change_id = SelectField('Cambio del diseño autorizado', coerce=optional_id, choices=[])
    qms_change_id = SelectField('Cambio del SGC', coerce=optional_id, choices=[])


class ProductionOrderForm(BaseForm):
    """Order identity and controlled conditions; lifecycle is a separate POST."""

    code = StringField('Código', validators=[DataRequired(), Length(max=50)])
    kind = SelectField('Tipo', choices=[(m.name, m.value) for m in ProductionKind])
    title = TextAreaField('Producto o servicio', validators=[DataRequired()])
    process_id = SelectField('Proceso', coerce=optional_id, choices=[], validators=[DataRequired()])
    customer_id = SelectField('Cliente', coerce=optional_id, choices=[])
    design_output_id = SelectField('Versión aprobada del diseño', coerce=optional_id, choices=[])
    customer_order_id = SelectField('Pedido aceptado (opcional)', coerce=optional_id, choices=[])
    lot = StringField('Lote o referencia (opcional)')
    owner_id = person_field('Responsable')
    planned_start = DateField('Inicio previsto', validators=[Optional()])
    planned_end = DateField('Fin previsto', validators=[Optional()])
    revision_ids = SelectMultipleField('Instrucciones y criterios: revisiones exactas', coerce=int, choices=[])
    equipment_ids = SelectMultipleField('Equipos', coerce=int, choices=[])
    person_ids = SelectMultipleField('Personas asignadas', coerce=int, choices=[])


class ProductionPreservationForm(BaseForm):
    """Dated immutable preservation; routes inject parent id, never accept it."""

    date = DateField('Fecha', validators=[DataRequired()])
    responsible_id = SelectField('Responsable', coerce=optional_id, choices=[], validators=[DataRequired()])
    aspect = SelectField('Aspecto', choices=[(m.name, m.value) for m in PreservationAspect])
    description = TextAreaField('Condición o descripción', validators=[DataRequired()])
    result = SelectField('Resultado', choices=[(m.name, m.value) for m in ProductionResult])
    nonconformity_id = SelectField('No conformidad relacionada', coerce=optional_id, choices=[])


class ProductionControlForm(ProductionPreservationForm):
    """Execution evidence; the route removes the preservation-only aspect."""

    kind = SelectField('Tipo', choices=[(m.name, m.value) for m in ProductionControlKind])
    evidence = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    equipment_id = SelectField('Equipo utilizado (apto en la fecha)', coerce=optional_id, choices=[])
    actions = TextAreaField('Acciones (obligatorias si no conforme y sin NC)')


class DesignProjectForm(BaseForm):
    """Project details; lifecycle state is intentionally never a writable field."""

    title = StringField('Título', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Producto o servicio que se diseña', validators=[DataRequired()])
    owner_id = SelectField('Responsable', coerce=optional_id,
                           choices=[CHOOSE_PERSON], validators=[DataRequired()])
    customer_id = SelectField('Cliente', coerce=optional_id, choices=[])
    process_ids = SelectMultipleField('Procesos vinculados', coerce=int, choices=[])
    stakeholder_ids = SelectMultipleField('Partes interesadas que participan', coerce=int,
                                          choices=[])
    stakeholder_participation = TextAreaField('Participación de las partes interesadas',
                                              validators=[Optional()])
    planned_start = DateField('Inicio previsto', validators=[Optional()])
    planned_end = DateField('Fin previsto', validators=[Optional()])
    starter_stages = BooleanField('Crear etapas iniciales')


class DesignStageForm(BaseForm):
    """Stage details; the service validates completion and ordered positions."""

    name = StringField('Nombre', validators=[DataRequired(), Length(max=200)])
    owner_id = SelectField('Responsable', coerce=optional_id,
                           choices=[CHOOSE_PERSON], validators=[DataRequired()])
    planned_date = DateField('Fecha prevista', validators=[Optional()])
    position = IntegerField('Posición', validators=[Optional(), NumberRange(min=1)])
    done = BooleanField('Finalizada')
    done_date = DateField('Fecha de finalización', validators=[Optional()])


class DesignTransitionForm(BaseForm):
    """CSRF-protected web-only lifecycle action."""

    target = StringField('Estado de destino', validators=[DataRequired()])
    cancellation_reason = TextAreaField('Motivo de cancelación')


class CommunicationForm(BaseForm):
    """Plan details; routes populate the owner and four audience selectors."""

    title = StringField('Asunto', validators=[DataRequired(), Length(max=200)])
    content = TextAreaField('Contenido o propósito', validators=[DataRequired()])
    scope = SelectField('Ámbito', choices=[(m.name, m.value) for m in CommunicationScope])
    channel = SelectField('Canal', choices=[(m.name, m.value) for m in CommunicationChannel])
    channel_detail = TextAreaField('Detalle del canal')
    audience_text = TextAreaField('Descripción de destinatarios')
    stakeholder_ids = SelectMultipleField('Partes interesadas destinatarias', coerce=int, choices=[])
    customer_ids = SelectMultipleField('Clientes destinatarios', coerce=int, choices=[])
    provider_ids = SelectMultipleField('Proveedores destinatarios', coerce=int, choices=[])
    person_ids = SelectMultipleField('Personas destinatarias', coerce=int, choices=[])
    owner_id = SelectField('Quién comunica', coerce=optional_id,
                           choices=[CHOOSE_PERSON], validators=[DataRequired()])
    frequency = TextAreaField('Frecuencia o desencadenante', validators=[DataRequired()])
    next_date = DateField('Próxima fecha', validators=[DataRequired()])
    retired = BooleanField('Retirada')
    contingency = BooleanField('Plan de contingencia')
    submit = SubmitField('Guardar')


class CommunicationLogForm(BaseForm):
    """Immutable occurrence evidence; routes suggest the plan's actual values."""

    date = DateField('Fecha de comunicación', validators=[DataRequired()])
    communicator_id = SelectField('Quién comunicó', coerce=optional_id,
                                  choices=[CHOOSE_PERSON], validators=[DataRequired()])
    channel = SelectField('Canal utilizado',
                          choices=[(m.name, m.value) for m in CommunicationChannel])
    channel_detail = TextAreaField('Detalle del canal utilizado')
    audience_text = TextAreaField('Destinatarios de la comunicación')
    summary = TextAreaField('Resumen de lo comunicado')
    policy_revision_id = SelectField('Revisión de la política difundida (opcional)',
                                    coerce=optional_id, choices=[])
    stakeholder_ids = SelectMultipleField('Partes interesadas que recibieron la comunicación',
                                         coerce=int, choices=[])
    evidence = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    next_date = DateField('Nueva próxima fecha', validators=[DataRequired()])
    submit = SubmitField('Registrar comunicación')


class KnowledgeForm(BaseForm):
    """Editable knowledge and lesson details, with an active-person owner picker."""

    kind = SelectField('Tipo', choices=[(m.name, m.value) for m in KnowledgeType])
    title = StringField('Título', validators=[DataRequired(), Length(max=200)])
    summary = TextAreaField('Resumen', validators=[DataRequired()])
    source = TextAreaField('Origen')
    owner_id = SelectField('Responsable', coerce=optional_id,
                           choices=[CHOOSE_PERSON], validators=[DataRequired()])
    next_review_date = DateField('Próxima revisión', validators=[Optional()])
    retired = BooleanField('Retirado')
    process_ids = SelectMultipleField('Procesos afectados', coerce=int, choices=[])
    document_ids = SelectMultipleField('Documentos donde se recoge', coerce=int, choices=[])
    expert_ids = SelectMultipleField('Personas expertas', coerce=int, choices=[])
    training_ids = SelectMultipleField('Formación para transmitirlo', coerce=int, choices=[])
    requirement_ids = SelectMultipleField('Requisitos de competencia', coerce=int, choices=[])
    no_conformidad_id = SelectField('Origen: no conformidad', coerce=optional_id, choices=[])
    hallazgo_id = SelectField('Origen: hallazgo de auditoría', coerce=optional_id, choices=[])
    mejora_id = SelectField('Origen: mejora', coerce=optional_id, choices=[])
    accion_revision_id = SelectField('Origen: acción de revisión por la dirección',
                                     coerce=optional_id, choices=[])
    submit = SubmitField('Guardar')


class ProcessEnvironmentForm(BaseForm):
    proceso_id = SelectField('Proceso', coerce=optional_id, choices=[], validators=[DataRequired()])
    factor = SelectField('Factor', choices=[(m.name, m.value) for m in FactorAmbiente])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    criterio = TextAreaField('Criterio de aceptación', validators=[DataRequired()])
    frecuencia = TextAreaField('Frecuencia de comprobación', validators=[DataRequired()])
    responsable_id = person_field('Responsable')
    fecha_proxima = DateField('Próxima comprobación', validators=[DataRequired()])
    retirado = BooleanField('Retirada')
    submit = SubmitField('Guardar')


class ProcessEnvironmentCheckForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    resultado = SelectField('Resultado', choices=[(m.name, m.value) for m in ResultadoMantenimiento])
    realizado_por = StringField('Realizado por', validators=[DataRequired(), Length(max=200)])
    evidencia = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    acciones = TextAreaField('Acciones realizadas (obligatorias si no conforme)')
    fecha_proxima = DateField('Nueva próxima fecha', validators=[DataRequired()])
    submit = SubmitField('Registrar comprobación')


class OperationalControlForm(BaseForm):
    proceso_id = SelectField('Proceso', coerce=optional_id, choices=[], validators=[DataRequired()])
    descripcion = TextAreaField('Qué se controla', validators=[DataRequired()])
    criterio = TextAreaField('Criterio de aceptación del control', validators=[DataRequired()])
    frecuencia = TextAreaField('Frecuencia', validators=[DataRequired()])
    responsable_id = person_field('Responsable')
    registro_esperado = TextAreaField('Registro esperado', validators=[DataRequired()])
    fecha_proxima = DateField('Próxima fecha', validators=[DataRequired()])
    retirado = BooleanField('Retirado')
    submit = SubmitField('Guardar')


class OperationalControlExecutionForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    resultado = SelectField('Resultado', choices=[(m.name, m.value) for m in ResultadoMantenimiento])
    realizado_por = StringField('Realizado por', validators=[DataRequired(), Length(max=200)])
    evidencia = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    acciones = TextAreaField('Acciones realizadas (obligatorias si no conforme)')
    no_conformidad_id = SelectField('No conformidad existente (opcional)', coerce=optional_id, choices=[])
    fecha_proxima = DateField('Nueva próxima fecha', validators=[DataRequired()])
    submit = SubmitField('Registrar ejecución')


class InfrastructureForm(BaseForm):
    codigo = StringField('Código', validators=[DataRequired(), Length(max=50)])
    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=200)])
    tipo = SelectField('Tipo', choices=[(m.name, m.value) for m in TipoInfraestructura])
    responsable_id = person_field('Responsable')
    ubicacion = StringField('Ubicación', validators=[Length(max=200)])
    procesos = SelectMultipleField('Procesos a los que da soporte', coerce=int, choices=[])
    frecuencia = TextAreaField('Frecuencia de mantenimiento', validators=[DataRequired()])
    fecha_proxima = DateField('Próximo mantenimiento', validators=[DataRequired()])
    retirado = BooleanField('Retirado')
    submit = SubmitField('Guardar')


class InfrastructureMaintenanceForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    tipo = SelectField('Tipo', choices=[(m.name, m.value) for m in TipoMantenimiento])
    resultado = SelectField('Resultado', choices=[(m.name, m.value) for m in ResultadoMantenimiento])
    realizado_por = StringField('Realizado por', validators=[DataRequired(), Length(max=200)])
    evidencia = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    acciones = TextAreaField('Acciones realizadas (obligatorias si no conforme)')
    no_conformidad_id = SelectField('No conformidad existente (opcional)', coerce=optional_id, choices=[])
    fecha_proxima = DateField('Nueva próxima fecha', validators=[DataRequired()])
    submit = SubmitField('Registrar mantenimiento')


class EquipoMedicionForm(BaseForm):
    codigo = StringField('Código', validators=[DataRequired(), Length(max=50)])
    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=200)])
    numero_serie = StringField('Número de serie', validators=[Length(max=100)])
    ubicacion = StringField('Ubicación', validators=[Length(max=200)])
    uso_previsto = TextAreaField('Uso previsto')
    identificacion_estado = TextAreaField(
        'Identificación del estado de calibración (etiqueta y dónde se coloca)')
    medidas_proteccion = TextAreaField(
        'Medidas de protección (almacenamiento, manipulación, precintos)')
    responsable_id = person_field('Responsable')
    retirado = BooleanField('Retirado')
    submit = SubmitField('Guardar')


class ComprobacionEquipoForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    tipo = SelectField('Tipo', choices=[(m.name, m.value) for m in TipoComprobacionEquipo])
    resultado = SelectField('Resultado', choices=[(m.name, m.value) for m in ResultadoComprobacionEquipo])
    realizado_por = StringField('Persona o laboratorio', validators=[DataRequired(), Length(max=200)])
    referencia = TextAreaField('Patrón o referencia de trazabilidad', validators=[DataRequired()])
    patron_id = SelectField('Equipo patrón (opcional)', coerce=optional_id, choices=[],
                            validate_choice=False)
    certificado = StringField('Referencia del certificado', validators=[Length(max=200)])
    certificate_file = FileField('Certificado PDF (opcional)', render_kw={'accept': '.pdf'})
    fecha_proxima = DateField('Próxima comprobación (solo apto)', validators=[Optional()])
    evaluacion_impacto = TextAreaField('Validez de las mediciones anteriores (si no apto)')
    acciones = TextAreaField('Acciones sobre las mediciones y salidas afectadas (si no apto)')
    etiqueta_actualizada = SelectField('Etiqueta de estado actualizada', coerce=optional_answer,
                                       choices=YES_NO)
    proteccion_intacta = SelectField('Protección intacta (sin ajustes, daños ni deterioro)',
                                     coerce=optional_answer, choices=YES_NO)
    observacion_proteccion = TextAreaField('Observación (obligatoria si alguna respuesta es «No»)')
    submit = SubmitField('Registrar comprobación')


# Formulario de Inicio de Sesión
class LoginForm(BaseForm):
    username = StringField('Usuario', validators=[DataRequired(), Length(min=4, max=150)])
    password = PasswordField('Contraseña', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Iniciar Sesión')

# Formulario para ingresar datos de Auditoría
NO_PROGRAMME = ('', '— Sin programa —')


def programme_choices(programmes):
    """Picker choices for an audit's programme: none, then each year with its state."""
    return [NO_PROGRAMME, *((p.id, f'Programa {p.anio} ({p.estado.value})') for p in programmes)]


def member_name(value):
    """Select value from a stored enum member (its name), a posted name or nothing (``''``)."""
    if isinstance(value, enum.Enum):
        return value.name
    return '' if value is None else str(value)


class OptionalEnumField(SelectField):
    """Select over an enum's member names; the empty choice means none.

    The record's member (or its absence) becomes the selected name, so an edit
    that does not post the field keeps it valid instead of failing the choice.
    """

    def process_data(self, value):
        self.data = member_name(value)


def optional_enum_field(label, enum_cls, empty_label):
    return OptionalEnumField(label, coerce=member_name,
                             choices=[('', empty_label), *((m.name, m.value) for m in enum_cls)])


# Planning fields (``audit-programme``, AP2): the routes fill the programme,
# people and team choices; the service checks independence and the year.
class AuditoriaForm(BaseForm):
    area_auditada = StringField('Área Auditada', validators=[DataRequired(), Length(max=50)])
    fecha = DateField('Fecha', validators=[DataRequired()])
    programa_id = SelectField('Programa de auditoría', coerce=optional_id, choices=[NO_PROGRAMME])
    auditor = StringField('Auditor', validators=[Length(max=50)])
    auditor_id = person_field('Auditor (persona)')
    equipo_ids = SelectMultipleField('Equipo auditor', coerce=int, choices=[])
    proceso_ids = SelectMultipleField('Procesos auditados', coerce=int, choices=[])
    responsable_area_id = person_field('Responsable del área auditada')
    objetivos = TextAreaField('Objetivos de la auditoría')
    alcance = TextAreaField('Alcance')
    criterios = TextAreaField('Criterios de auditoría')
    resultado = TextAreaField('Resultado', validators=[DataRequired()])
    # The report (9.2.2 e): all three are needed to complete the audit; the service says so.
    conclusion = optional_enum_field('Conclusión del informe', ConclusionAuditoria,
                                     '— Sin conclusión —')
    fecha_informe = DateField('Fecha del informe', validators=[Optional()])
    informado_a_id = person_field('Informado a')
    estado = SelectField(
        'Estado',
        choices=[(e.name, e.value) for e in EstadoAuditoriaEnum],
        validators=[DataRequired()]
    )
    submit = SubmitField('Guardar')


# Formulario para registrar No Conformidades
def number_text(value):
    """A decimal as Spanish text without trailing zeros (``Decimal('88.5000')`` is ``88,5``)."""
    if value is None:
        return ''
    value = Decimal(value)
    if value == 0:
        return '0'
    return format(value.normalize(), 'f').replace('.', ',')


NOT_FINITE = 'Debe ser un número finito.'


class NumberField(DecimalField):
    """A decimal typed with a point or a comma; shown as ``number_text`` writes it.

    ``Decimal`` reads ``nan``, ``inf``, ``Infinity`` and ``sNaN``; they are a
    field error (``NOT_FINITE``), like text that is not a number.
    """

    widget = widgets.TextInput()

    def __init__(self, label=None, validators=None, **kwargs):
        kwargs.setdefault('render_kw', {'inputmode': 'decimal'})
        super().__init__(label, validators, places=None, **kwargs)

    def process_formdata(self, valuelist):
        super().process_formdata([value.strip().replace(',', '.') for value in valuelist])
        if self.data is not None and not self.data.is_finite():
            self.data = None
            raise ValueError(NOT_FINITE)

    def _value(self):
        if self.raw_data:
            return self.raw_data[0]
        return number_text(self.data)


# The state is not a field: the service sets it (see ``nonconformities``).
class NoConformidadForm(BaseForm):
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    fecha_detectada = DateField('Fecha Detectada', validators=[DataRequired()])
    origen = optional_enum_field('Origen', OrigenNoConformidad, '— Sin indicar —')
    # Filled by the routes; the service refuses it with any other origin (EP4).
    proveedor_id = SelectField('Proveedor (solo con el origen «Proveedor»)', coerce=optional_id,
                               choices=[NO_PROVIDER])
    gravedad = optional_enum_field('Gravedad', GravedadNoConformidad, '— Sin indicar —')
    responsable = StringField('Responsable', validators=[Length(max=50)])
    responsable_id = person_field('Responsable (persona)')
    proceso_id = SelectField('Proceso', coerce=optional_id, choices=[NO_PROCESS])
    tratamiento = optional_enum_field('Tratamiento de la salida no conforme',
                                      TratamientoSalidaNoConforme, '— Sin decidir —')
    concesion_autorizada_por_id = person_field('Concesión autorizada por')
    fecha_concesion = DateField('Fecha de la concesión (solo con tratamiento «Concesión»)',
                                validators=[Optional()])
    justificacion_concesion = TextAreaField('Justificación de la concesión')
    contencion = TextAreaField('Contención')
    causa_raiz = TextAreaField('Causa raíz')
    # Product identification (8.7); optional. The service refuses a quantity that is not positive.
    producto_servicio = StringField('Producto o servicio afectado', validators=[Length(max=200)])
    lote = StringField('Lote o partida', validators=[Length(max=100)])
    cantidad = NumberField('Cantidad afectada', validators=[Optional()])
    # Clause 10.2 links; the routes fill the choices (decisions D8 to D11 of the links).
    riesgos = SelectMultipleField('Riesgos actualizados a raíz de ella (opcional)',
                                  coerce=int, choices=[])
    oportunidades = SelectMultipleField('Oportunidades actualizadas a raíz de ella (opcional)',
                                        coerce=int, choices=[])
    similares = SelectMultipleField('No conformidades similares (opcional)',
                                    coerce=int, choices=[])
    submit = SubmitField('Guardar')

# Corrective actions of a nonconformity (decisions N3 and N4 of nc-capa-loop).
# The routes fill the person pickers; the service has the last word on every
# value (active owner, done date not before the detection, verifier other than
# the owner, verification date not before the done date).
class AccionCorrectivaForm(BaseForm):
    descripcion = TextAreaField('Descripción', validators=[DataRequired(), Length(max=1000)])
    responsable_id = SelectField('Responsable', coerce=optional_id, choices=[CHOOSE_PERSON],
                                 validators=[DataRequired()])
    fecha_prevista = DateField('Fecha prevista', validators=[DataRequired()])
    fecha_realizada = DateField('Fecha de realización', validators=[Optional()])


class VerificacionAccionForm(BaseForm):
    resultado_verificacion = SelectField(
        'Resultado',
        choices=[('', '— Elige un resultado —'),
                 *((result.name, result.value) for result in ResultadoVerificacion)],
        validators=[DataRequired()],
    )
    fecha_verificacion = DateField('Fecha de verificación', validators=[DataRequired()])
    verificador_id = SelectField('Verificada por', coerce=optional_id, choices=[CHOOSE_PERSON],
                                 validators=[DataRequired()])
    evidencia_verificacion = TextAreaField('Evidencia', validators=[DataRequired()])


class MejoraForm(BaseForm):
    """Improvement proposal; lifecycle columns are never editable fields."""

    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    responsable_id = person_field('Responsable')
    origen = SelectField('Origen', coerce=member_name, default='otro',
                         choices=[(m.name, m.value) for m in OrigenMejora],
                         validators=[DataRequired()])
    no_conformidad_id = SelectField('No conformidad', coerce=optional_id, choices=[])
    hallazgo_id = SelectField('Hallazgo de auditoría', coerce=optional_id, choices=[])
    accion_revision_id = SelectField('Acción de revisión por la dirección', coerce=optional_id,
                                    choices=[])
    oportunidad_id = SelectField('Oportunidad', coerce=optional_id, choices=[])
    objetivo_id = SelectField('Objetivo de calidad', coerce=optional_id, choices=[])
    fecha_identificacion = DateField('Fecha de identificación', validators=[DataRequired()])
    beneficio = TextAreaField('Beneficio esperado')
    submit = SubmitField('Guardar')


class ImplantacionMejoraForm(BaseForm):
    fecha_implementacion = DateField('Fecha de implantación', validators=[DataRequired()])


class EficaciaMejoraForm(BaseForm):
    eficacia = SelectField('Eficacia', choices=[(m.name, m.value) for m in EficaciaMejora],
                            validators=[DataRequired()])
    fecha_eficacia = DateField('Fecha de revisión de eficacia', validators=[DataRequired()])
    comentario_eficacia = TextAreaField('Comentario de eficacia')


class CancelacionMejoraForm(BaseForm):
    motivo_cancelacion = TextAreaField('Motivo de cancelación', validators=[DataRequired()])


# Formulario para encuestas de Satisfacción del Cliente
class SatisfaccionClienteForm(BaseForm):
    cliente_id = SelectField('Cliente', coerce=optional_id, choices=[], validators=[DataRequired()])
    tipo_encuesta = SelectField('Tipo de encuesta', coerce=member_name,
                                choices=[(m.name, m.value) for m in TipoEncuesta],
                                validators=[DataRequired()])
    canal = SelectField('Canal', coerce=member_name,
                        choices=[(m.name, m.value) for m in CanalContacto],
                        validators=[DataRequired()])
    fecha_encuesta = DateField('Fecha de Encuesta', validators=[DataRequired()])
    puntuacion = IntegerField('Puntuación (1-10)', validators=[DataRequired(), NumberRange(min=1, max=10)])
    comentarios = TextAreaField('Comentarios')
    submit = SubmitField('Guardar')

# Formulario para registrar Capacitaciones del Personal
class CapacitacionForm(BaseForm):
    tema = StringField('Tema', validators=[DataRequired(), Length(max=100)])
    fecha = DateField('Fecha', validators=[DataRequired()])
    personal = StringField('Personal', validators=[Length(max=100)])
    persona_id = person_field('Persona')
    duracion_horas = IntegerField('Duración en Horas', validators=[Optional(), NumberRange(min=0)])
    # The final evaluation (7.2, D16); the old free text is shown read-only by the page.
    evaluacion_resultado = SelectField(
        'Resultado de la evaluación final', coerce=member_name,
        choices=[(m.name, m.value) for m in ResultadoEvaluacionCapacitacion],
        default=ResultadoEvaluacionCapacitacion.pendiente.name, validators=[DataRequired()])
    fecha_evaluacion = DateField('Fecha de la evaluación', validators=[Optional()])
    evaluador_id = person_field('Evaluador')
    evaluacion_comentario = TextAreaField('Comentario de la evaluación')
    submit = SubmitField('Guardar')

# Formulario para el registro y actualización de documentos
# A document's own fields; its text lives in revisions (``document-control``).
# The routes fill the person pickers; the service has the last word.
class DocumentForm(BaseForm):
    title = StringField('Título', validators=[DataRequired(), Length(max=150)])
    code = StringField('Código de Identificación', validators=[DataRequired(), Length(max=50)])
    category = SelectField('Categoría', choices=[(cat.name, cat.value) for cat in DocumentCategory], validators=[DataRequired()])
    owner_id = SelectField('Propietario', coerce=optional_id, choices=[CHOOSE_PERSON],
                           validators=[DataRequired()])
    next_review_date = DateField('Próxima revisión', validators=[Optional()])
    # 7.5.3: external origin with its issuer, and how long obsolete revisions are kept.
    origen_externo = BooleanField('Origen externo')
    emisor_externo = StringField('Emisor externo (obligatorio si el origen es externo)',
                                 validators=[Optional(), Length(max=200)])
    conservacion_meses = IntegerField(
        'Conservación de las revisiones obsoletas (meses; vacío = siempre)',
        validators=[Optional(), NumberRange(min=1, max=1200)])


# A new document also writes its draft revision 1.
class NewDocumentForm(DocumentForm):
    author_id = SelectField('Autor de la revisión 1', coerce=optional_id,
                            choices=[CHOOSE_PERSON], validators=[DataRequired()])
    content = TextAreaField('Contenido', validators=[DataRequired()])


# The revision workflow (decisions DC1-DC6 of document-control). The routes
# fill the person pickers; the ``document_revisions`` service has the last word
# (author required, approver never the author, reasons required).
def required_person_field(label):
    return SelectField(label, coerce=optional_id, choices=[CHOOSE_PERSON],
                       validators=[DataRequired()])


class ConfirmacionLecturaForm(BaseForm):
    persona_id = required_person_field('Persona')
    tipo = SelectField('Tipo', coerce=member_name,
                       choices=[(m.name, m.value) for m in TipoConfirmacion],
                       validators=[DataRequired()])
    document_revision_id = SelectField('Revisión del documento (solo con tipo «Documento»)',
                                       coerce=optional_id, choices=[('', '— Sin revisión —')])
    fecha_confirmacion = DateField('Fecha de confirmación', validators=[DataRequired()])
    notas = TextAreaField('Notas')


class AwarenessForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    presenter_id = required_person_field('Impartida por')
    topic_a = BooleanField('a) La política de la calidad')
    topic_b = BooleanField('b) Los objetivos de la calidad pertinentes')
    topic_c = BooleanField('c) Su contribución a la eficacia del SGC, incluidos los beneficios de una mejora del desempeño')
    topic_d = BooleanField('d) Las implicaciones de no cumplir los requisitos del SGC')
    topic_culture = BooleanField('Cultura de la calidad y comportamiento ético')
    attendee_ids = SelectMultipleField('Asistentes', coerce=int, choices=[], validators=[DataRequired()])
    revision_ids = SelectMultipleField('Revisiones documentales tratadas (opcional)', coerce=int, choices=[])
    role_ids = SelectMultipleField('Roles cuyas responsabilidades y autoridades se comunicaron (opcional)',
                                   coerce=int, choices=[])
    evidence = TextAreaField('Evidencia o referencia (obligatoria para cerrar)')


class AwarenessResultForm(BaseForm):
    result = SelectField('Resultado', choices=[(m.name, m.value) for m in AwarenessResult],
                         validators=[DataRequired()])
    method = SelectField('Cómo se comprobó', choices=[(m.name, m.value) for m in AwarenessMethod],
                         validators=[DataRequired()])
    reinforcement_action = TextAreaField('Acción de refuerzo (si requiere refuerzo)')


class NewRevisionForm(BaseForm):
    author_id = required_person_field('Autor de la revisión')
    change_summary = TextAreaField('Resumen de cambios')


class DraftRevisionForm(BaseForm):
    content = TextAreaField('Contenido', validators=[DataRequired()])
    change_summary = TextAreaField('Resumen de cambios (obligatorio para enviarla a revisión)')
    author_id = required_person_field('Autor de la revisión')


class ApproveRevisionForm(BaseForm):
    approver_id = required_person_field('Aprobada por')


class RejectRevisionForm(BaseForm):
    review_comment = TextAreaField('Motivo del rechazo', validators=[DataRequired()])


class WithdrawDocumentForm(BaseForm):
    withdrawn_reason = TextAreaField('Motivo de la baja', validators=[DataRequired()])


class DisposeRevisionForm(BaseForm):
    """The disposition of an obsolete revision once its retention has ended (7.5.3)."""

    metodo = SelectField('Método', choices=[(m.name, m.value) for m in MetodoDisposicion],
                         validators=[DataRequired()])
    fecha = DateField('Fecha de la disposición', validators=[DataRequired()])
    persona_id = required_person_field('Persona que la realizó')
    nota = TextAreaField('Nota (opcional)')

# Formulario para solicitar recuperación de contraseña
class PasswordResetRequestForm(BaseForm):
    email = StringField('Correo electrónico', validators=[DataRequired(), Email()])
    submit = SubmitField('Enviar enlace de recuperación')

# Formulario para establecer nueva contraseña
class PasswordResetForm(BaseForm):
    password = PasswordField('Nueva contraseña', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField('Confirmar contraseña', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Restablecer contraseña')

# Administrator forms for user accounts. The users service has the last word on
# every value (trimmed username, e-mail format and uniqueness, guard rails).
ROLE_CHOICES = [(role.name, role.value) for role in RoleEnum]


class UserCreateForm(BaseForm):
    username = StringField('Nombre de usuario', validators=[DataRequired(), Length(min=4, max=150)])
    email = EmailField('Correo electrónico', validators=[DataRequired(), Length(max=255)])
    role = SelectField('Rol', choices=ROLE_CHOICES, default=RoleEnum.OPERATIVO.name,
                       validators=[DataRequired()])
    password = PasswordField('Contraseña', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField(
        'Confirmar contraseña',
        validators=[DataRequired(), EqualTo('password', message='Las contraseñas no coinciden.')],
    )
    submit = SubmitField('Crear usuario')


# Usernames cannot change after creation (U5), so the edit form omits them.
class UserEditForm(BaseForm):
    email = EmailField('Correo electrónico', validators=[DataRequired(), Length(max=255)])
    role = SelectField('Rol', choices=ROLE_CHOICES, validators=[DataRequired()])
    submit = SubmitField('Guardar')


# "Mi perfil": every user changes their own e-mail and password (the users
# service checks the current password and has the last word on every value).
# Field names are unique across the page's two forms, so ids and labels match.
class EmailChangeForm(BaseForm):
    email = EmailField('Nuevo correo electrónico', validators=[DataRequired(), Length(max=255)])
    email_current_password = PasswordField('Contraseña actual', validators=[DataRequired()])


class PasswordChangeForm(BaseForm):
    current_password = PasswordField('Contraseña actual', validators=[DataRequired()])
    new_password = PasswordField('Nueva contraseña', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField(
        'Confirmar nueva contraseña',
        validators=[DataRequired(),
                    EqualTo('new_password', message='Las contraseñas no coinciden.')],
    )


# «Administración › Configuración» (company-settings): the company data of the
# installation. Every field is optional; the service normalizes and checks them.
class CompanyForm(BaseForm):
    razon_social = StringField('Razón social', validators=[Optional(), Length(max=200)])
    nombre_comercial = StringField('Nombre comercial', validators=[Optional(), Length(max=200)])
    nif = StringField('NIF', validators=[Optional(), Length(max=30)])
    direccion = StringField('Dirección', validators=[Optional(), Length(max=300)])
    codigo_postal = StringField('Código postal', validators=[Optional(), Length(max=10)])
    localidad = StringField('Localidad', validators=[Optional(), Length(max=120)])
    provincia = StringField('Provincia', validators=[Optional(), Length(max=120)])
    pais = StringField('País', validators=[Optional(), Length(max=120)])
    telefono = StringField('Teléfono', validators=[Optional(), Length(max=40)])
    email = EmailField('Correo electrónico de contacto', validators=[Optional(), Length(max=255)])
    web = StringField('Web', validators=[Optional(), Length(max=255)])
    logo = FileField('Logotipo (PNG o JPEG, hasta 2 MB)',
                     render_kw={'accept': '.png,.jpg,.jpeg'})
    quitar_logo = BooleanField('Quitar el logotipo')


# The outgoing mail server of the installation (company-settings S3). The password
# is write-only: the page never fills it back in, and a blank one keeps the saved one.
MAIL_SECURITY_CHOICES = [
    ('starttls', 'STARTTLS (normalmente el puerto 587)'),
    ('ssl', 'SSL/TLS (normalmente el puerto 465)'),
    ('ninguna', 'Sin cifrado (solo en una red interna)'),
]


class MailServerForm(BaseForm):
    smtp_servidor = StringField('Servidor de correo (SMTP)', validators=[Optional(), Length(max=253)])
    smtp_puerto = IntegerField('Puerto', validators=[Optional(), NumberRange(min=1, max=65535)])
    smtp_seguridad = SelectField('Seguridad', choices=MAIL_SECURITY_CHOICES, default='starttls')
    smtp_usuario = StringField('Usuario', validators=[Optional(), Length(max=255)])
    smtp_password = PasswordField('Contraseña', validators=[Optional()])
    quitar_password = BooleanField('Borrar la contraseña guardada')
    remitente_email = EmailField('Correo del remitente', validators=[Optional(), Length(max=255)])
    remitente_nombre = StringField('Nombre del remitente', validators=[Optional(), Length(max=120)])


# People and competence (ISO 9001 clauses 5.3 and 7.2). The routes fill the
# choices from the services, which have the last word on every value; an
# empty choice means "none" (``optional_id``). Enum selects use member names.
NO_USER = ('', '— Sin usuario —')
NO_REQUIREMENT = ('', '— Sin requisito —')
NO_TRAINING = ('', '— Sin capacitación —')
NO_ROLE = ('', '— Elige un rol —')


def user_choices(users):
    """User-link choices: the empty one, then each account; inactive ones are marked."""
    return [NO_USER, *((u.id, u.username if u.active else f'{u.username} (desactivado)')
                       for u in users)]


def role_choices(roles):
    """Role choices (``RolResponsabilidad``) in the given order."""
    return [(role.id_rol, role.rol) for role in roles]


def requirement_choices(labels):
    """The empty choice, then each requirement (``labels``: id to text) by its text."""
    return [NO_REQUIREMENT, *sorted(labels.items(), key=lambda item: item[1].casefold())]


def training_choices(trainings):
    """The empty choice, then each training as «date · topic»."""
    return [NO_TRAINING, *((t.id, f'{t.fecha:%d/%m/%Y} · {t.tema}') for t in trainings)]


class PersonForm(BaseForm):
    nombre = StringField('Nombre completo', validators=[DataRequired(), Length(max=150)])
    email = EmailField('Correo electrónico', validators=[Optional(), Length(max=255)])
    rol_ids = SelectMultipleField('Roles', coerce=int, choices=[])
    user_id = SelectField('Usuario vinculado', coerce=optional_id, choices=[NO_USER])
    activo = BooleanField('Activa', default=True)
    notas = TextAreaField('Notas')


class CompetenceRequirementForm(BaseForm):
    rol_id = SelectField('Rol', coerce=optional_id, choices=[NO_ROLE],
                         validators=[DataRequired()])
    tipo = SelectField('Tipo', choices=[(t.name, t.value) for t in CompetenceType],
                       validators=[DataRequired()])
    descripcion = StringField('Descripción', validators=[DataRequired(), Length(max=500)])
    criterio = TextAreaField('Criterio para evidenciarla')


class CompetenceRecordForm(BaseForm):
    requisito_id = SelectField('Requisito de competencia', coerce=optional_id,
                               choices=[NO_REQUIREMENT])
    evidencia = StringField('Evidencia', validators=[DataRequired(), Length(max=500)])
    capacitacion_id = SelectField('Capacitación', coerce=optional_id, choices=[NO_TRAINING])
    fecha_obtencion = DateField('Fecha de obtención', validators=[DataRequired()])
    fecha_caducidad = DateField('Fecha de caducidad', validators=[Optional()])
    evaluacion_eficacia = SelectField(
        'Evaluación de la eficacia',
        choices=[(e.name, e.value) for e in CompetenceEvaluation],
        default=CompetenceEvaluation.pendiente.name,
        validators=[DataRequired()],
    )
    fecha_evaluacion = DateField('Fecha de evaluación', validators=[Optional()])
    evaluador_id = person_field('Evaluador')


# Audit programmes and findings (``audit-programme``, AP-3). The services
# validate again; these checks only give field-level messages.
class ProgramaAuditoriaForm(BaseForm):
    anio = IntegerField('Año', validators=[DataRequired(), NumberRange(min=2000, max=2100)])
    objetivos = TextAreaField('Objetivos', validators=[DataRequired()])
    alcance = TextAreaField('Alcance', validators=[DataRequired()])


class LineaProgramaForm(BaseForm):
    """A process of an audit programme (9.2.2 a); the route fills the process picker."""

    proceso_id = SelectField('Proceso', coerce=int, choices=[], validators=[DataRequired()])
    frecuencia = SelectField('Frecuencia de auditoría', coerce=member_name,
                             choices=[(m.name, m.value) for m in FrecuenciaAuditoria],
                             validators=[DataRequired()])
    metodo = SelectField('Método de auditoría', coerce=member_name,
                         choices=[(m.name, m.value) for m in MetodoAuditoria],
                         validators=[DataRequired()])
    importancia = TextAreaField('Importancia del proceso (resultados anteriores o riesgos)',
                                validators=[DataRequired(), Length(max=1000)])


class AprobarProgramaForm(BaseForm):
    aprobado_por_id = required_person_field('Aprobado por')


class HallazgoForm(BaseForm):
    tipo = SelectField('Tipo', coerce=member_name, validators=[DataRequired()],
                       choices=[(t.name, t.value) for t in TipoHallazgo])
    clausula = StringField('Cláusula de la norma (p. ej. 8.5.1)', validators=[Length(max=20)])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    evidencia = TextAreaField('Evidencia')


# Quality objectives and their measurements (``quality-objectives``, QO-2). The
# routes fill the process and people pickers; the service has the last word on
# every value (period, target fixed once measured, date never in the future).
# Numbers are typed with a decimal point or comma and shown without trailing
# zeros, the way ``number_text`` writes them.
TARGET_DIRECTIONS = {
    SentidoObjetivo.mayor_igual: 'igual o superior a la meta',
    SentidoObjetivo.menor_igual: 'igual o inferior a la meta',
}


def process_choices(processes):
    """The empty choice, then each process (``ProcesoOperacion``) in the given order."""
    return [NO_PROCESS, *((p.id_proceso, p.proceso) for p in processes)]


class ObjetivoCalidadForm(BaseForm):
    titulo = StringField('Título', validators=[DataRequired(), Length(max=200)])
    descripcion = TextAreaField('Descripción')
    proceso_id = SelectField('Proceso', coerce=optional_id, choices=[NO_PROCESS])
    responsable_id = required_person_field('Responsable')
    indicador = StringField('Indicador', validators=[DataRequired(), Length(max=200)])
    unidad = StringField('Unidad (p. ej. %, días)', validators=[Length(max=30)])
    # ``meta`` names the WTForms options of every form, so the attribute is renamed.
    target = NumberField('Meta', validators=[InputRequired()], name='meta')
    sentido = SelectField('Sentido de la meta', coerce=member_name, validators=[DataRequired()],
                          choices=[(s.name, f'{s.value} {label}')
                                   for s, label in TARGET_DIRECTIONS.items()])
    valor_inicial = NumberField('Valor inicial', validators=[Optional()])
    frecuencia = SelectField('Frecuencia de medición', coerce=member_name,
                             validators=[DataRequired()],
                             choices=[(f.name, f.value) for f in FrecuenciaMedicion])
    fecha_inicio = DateField('Fecha de inicio', validators=[DataRequired()])
    fecha_limite = DateField('Fecha límite', validators=[DataRequired()])
    anio = IntegerField('Año (vacío: el de la fecha de inicio)',
                        validators=[Optional(), NumberRange(min=2000, max=2100)])
    recursos = TextAreaField('Recursos necesarios')
    evaluacion = TextAreaField('Cómo se evalúan los resultados')
    politica_revision_id = SelectField('Versión de la política de calidad que apoya',
                                       coerce=optional_id, choices=[('', '— Ninguna —')])
    riesgos = SelectMultipleField('Riesgos que aborda', coerce=int, choices=[])
    oportunidades = SelectMultipleField('Oportunidades que aborda', coerce=int, choices=[])


class AccionObjetivoForm(BaseForm):
    """A planned action of a quality objective (6.2.2): its owner, deadline and follow-up."""

    descripcion = TextAreaField('Qué se va a hacer', validators=[DataRequired()])
    responsable_id = required_person_field('Responsable')
    fecha_limite = DateField('Fecha límite', validators=[DataRequired()])
    estado = SelectField('Estado', coerce=member_name, validators=[DataRequired()],
                         choices=[(m.name, m.value) for m in EstadoAccionObjetivo])
    fecha_completada = DateField('Fecha de finalización (solo si está completada)',
                                 validators=[Optional()])
    resultado = TextAreaField('Resultado (obligatorio si está completada)')


class MedicionObjetivoForm(BaseForm):
    fecha = DateField('Fecha', validators=[DataRequired()])
    valor = NumberField('Valor', validators=[InputRequired()])
    registrado_por_id = person_field('Registrada por')
    comentario = TextAreaField('Comentario')


# Management reviews and their actions (``management-review``, MR-2). The routes
# fill the people pickers; the service has the last word on every value (the
# period ends by the meeting, active attendees and owners, a completion date
# only for a completed action). ``REVIEW_INPUTS`` names the inputs of ISO 9001
# clause 9.3.2 a) to f) by their comment field, for the labels and the page.
REVIEW_INPUTS = {
    'comentario_acciones_previas': 'a) Estado de las acciones de las revisiones previas',
    'comentario_contexto': 'b) Cambios en las cuestiones externas e internas',
    'comentario_desempeno': 'c) Desempeño y eficacia del SGC',
    'comentario_recursos': 'd) Adecuación de los recursos',
    'comentario_riesgos': 'e) Eficacia de las acciones para abordar riesgos y oportunidades',
    'comentario_mejora': 'f) Oportunidades de mejora',
}


class _ReviewMeeting(BaseForm):  # declared first, so its fields come first
    fecha = DateField('Fecha de la reunión', validators=[DataRequired()])
    periodo_desde = DateField('Periodo revisado: desde', validators=[DataRequired()])
    periodo_hasta = DateField('Periodo revisado: hasta', validators=[DataRequired()])
    asistente_ids = SelectMultipleField('Asistentes', coerce=int, choices=[])


class _ReviewComments(BaseForm):
    comentario_acciones_previas = TextAreaField(REVIEW_INPUTS['comentario_acciones_previas'])
    comentario_contexto = TextAreaField(REVIEW_INPUTS['comentario_contexto'])
    comentario_desempeno = TextAreaField(
        REVIEW_INPUTS['comentario_desempeno'] + ' (incluidos los proveedores externos)')
    comentario_recursos = TextAreaField(REVIEW_INPUTS['comentario_recursos'])
    comentario_riesgos = TextAreaField(REVIEW_INPUTS['comentario_riesgos'])
    comentario_mejora = TextAreaField(REVIEW_INPUTS['comentario_mejora'])


class RevisionDireccionForm(_ReviewMeeting, _ReviewComments):
    """A draft review: the meeting, its period, its attendees and a comment per input."""


class ConclusionesRevisionForm(_ReviewComments):
    """A held review: the comments per input and the conclusions."""

    conclusiones = TextAreaField('Conclusiones sobre la conveniencia, adecuación y eficacia '
                                 'del SGC')


class AccionRevisionForm(BaseForm):
    tipo = SelectField('Tipo', coerce=member_name, validators=[DataRequired()],
                       choices=[(t.name, t.value) for t in TipoAccionRevision])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    responsable_id = required_person_field('Responsable')
    fecha_limite = DateField('Fecha límite', validators=[DataRequired()])
    estado = SelectField('Estado', coerce=member_name, validators=[DataRequired()],
                         choices=[(s.name, s.value) for s in EstadoAccionRevision])
    fecha_completada = DateField('Fecha de finalización (solo si está completada)',
                                 validators=[Optional()])
    resultado = TextAreaField('Resultado')


# Risks, opportunities and their actions (``risks-opportunities``, RO-3). The
# routes fill the interested party, process and people pickers; the service has
# the last word on every value (each 1-5 pair given whole or left empty, the
# residual pair after the assessment, the review not before the identification,
# completion and effectiveness dates never in the future).
NO_PARTY = ('', '— Sin parte interesada —')
NO_ISSUE = ('', '— Sin cuestión del contexto —')
NOT_ASSESSED = ('', 'Sin valorar')


def party_choices(parties):
    """The empty choice, then each interested party (``ParteInteresada``) in the given order."""
    return [NO_PARTY, *((p.id_interesado, p.nombre) for p in parties)]


def issue_choices(issues, include=None):
    """The empty choice, then each issue (``CuestionContexto``) in force, plus ``include``.

    ``include`` is the issue a record names already, offered (marked) even when
    superseded, so editing that record keeps it.
    """
    return [NO_ISSUE, *((i.id, i.titulo if i.estado is EstadoCuestion.vigente
                         else f'{i.titulo} (superada)')
                        for i in issues
                        if i.estado is EstadoCuestion.vigente or i.id == include)]


def optional_member(value):
    """Select value to a member name, or ``None`` for the empty choice."""
    return member_name(value) or None


def _choice(label, enum_cls, empty=None):
    """A select over ``enum_cls`` by member name; with ``empty``, it may be left blank."""
    members = [(m.name, m.value) for m in enum_cls]
    if empty is None:
        return SelectField(label, coerce=member_name, choices=members,
                           validators=[DataRequired()])
    return SelectField(label, coerce=optional_member, choices=[('', empty), *members])


class DesignInputForm(BaseForm):
    """Typed design input with an optional exact revision selected by the route."""

    kind = _choice('Tipo', DesignInputType)
    text = TextAreaField('Texto', validators=[DataRequired()])
    revision_id = SelectField('Revisión de documento controlado', coerce=optional_id,
                              choices=[])


class DesignOutputForm(BaseForm):
    """Editable draft output content; approval is a separate protected action."""

    kind = _choice('Tipo', DesignOutputType)
    text = TextAreaField('Texto', validators=[DataRequired()])
    acceptance_criteria = TextAreaField('Criterios de aceptación',
                                       validators=[DataRequired()])
    revision_id = SelectField('Revisión de documento controlado', coerce=optional_id,
                              choices=[])


class DesignPlannedControlForm(BaseForm):
    """Plan details; withdrawal is a separate justified POST, not an edit field."""

    kind = _choice('Tipo', DesignControlKind)
    description = TextAreaField('Descripción o propósito', validators=[DataRequired()])
    responsible_id = required_person_field('Responsable')
    stage_id = SelectField('Etapa', coerce=optional_id, choices=[])
    planned_date = DateField('Fecha prevista', validators=[Optional()])


class DesignControlRecordForm(BaseForm):
    """Actual control evidence, appended whole and never edited."""

    kind = _choice('Tipo', DesignControlKind)
    date = DateField('Fecha del control', validators=[DataRequired()])
    responsible_id = required_person_field('Responsable')
    result = _choice('Resultado', DesignControlResult)
    evidence = TextAreaField('Evidencia o referencia', validators=[DataRequired()])
    actions = TextAreaField('Acciones (obligatorias salvo resultado «conforme»)')
    stage_id = SelectField('Etapa', coerce=optional_id, choices=[])
    planned_control_id = SelectField('Control planificado', coerce=optional_id, choices=[])


class DesignChangeForm(BaseForm):
    """Proposed change; affected exact approved versions come from the route."""

    reason = TextAreaField('Motivo', validators=[DataRequired()])
    impact = TextAreaField('Impacto', validators=[DataRequired()])
    review = TextAreaField('Revisión (obligatoria antes de autorizar)')
    actions = TextAreaField('Acciones', validators=[DataRequired()])
    output_ids = SelectMultipleField('Salidas afectadas', coerce=int,
                                     choices=[], validators=[DataRequired()])


class DesignChangeRejectionForm(BaseForm):
    """A rejection must retain an explicit reason."""

    reason = TextAreaField('Motivo del rechazo', validators=[DataRequired()])


class DesignControlWithdrawalForm(BaseForm):
    """An omission must be justified explicitly, with CSRF protection."""

    withdrawal_reason = TextAreaField('Justificación de la retirada',
                                      validators=[DataRequired()])


def _scale(label):
    """A 1-5 value of an assessment; the empty choice leaves it pending (RO4)."""
    return SelectField(label, coerce=optional_id, choices=[
        NOT_ASSESSED, *((n, str(n)) for n in range(ESCALA_MIN, ESCALA_MAX + 1))])


class _RegisterRecord(BaseForm):  # the field order follows the declarations
    titulo = StringField('Título', validators=[DataRequired(), Length(max=200)])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    origen = _choice('Origen', OrigenRiesgo)
    parte_interesada_id = SelectField('Parte interesada', coerce=optional_id,
                                      choices=[NO_PARTY])
    # The issue that gives rise to the record (OC1 of ``organization-context``).
    cuestion_id = SelectField('Cuestión del contexto', coerce=optional_id, choices=[NO_ISSUE])
    proceso_id = SelectField('Proceso', coerce=optional_id, choices=[NO_PROCESS])
    responsable_id = required_person_field('Responsable')


class _RiskAssessment(BaseForm):
    probabilidad = _scale('Probabilidad (1-5)')
    impacto = _scale('Impacto (1-5)')
    tratamiento = _choice('Tratamiento', TratamientoRiesgo, '— Sin decidir —')
    probabilidad_residual = _scale('Probabilidad residual (tras las acciones)')
    impacto_residual = _scale('Impacto residual (tras las acciones)')
    estado = _choice('Estado', EstadoRiesgo)


class _OpportunityAssessment(BaseForm):
    beneficio = _scale('Beneficio (1-5)')
    viabilidad = _scale('Viabilidad (1-5)')
    decision = _choice('Decisión', DecisionOportunidad, '— Sin decidir —')
    estado = _choice('Estado', EstadoOportunidad)


class _RegisterDates(BaseForm):
    fecha_identificacion = DateField('Fecha de identificación', validators=[DataRequired()])
    fecha_revision = DateField('Próxima revisión', validators=[Optional()])
    notas = TextAreaField('Notas')


class RiesgoForm(_RegisterRecord, _RiskAssessment, _RegisterDates):
    """A risk: what and whose it is, its assessments, state, dates and notes."""


class OportunidadForm(_RegisterRecord, _OpportunityAssessment, _RegisterDates):
    """An opportunity: what and whose it is, its assessment, decision, state and dates."""


class AccionRiesgoForm(BaseForm):
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    responsable_id = required_person_field('Responsable')
    fecha_limite = DateField('Fecha límite', validators=[DataRequired()])
    estado = _choice('Estado', EstadoAccionRiesgo)
    fecha_completada = DateField('Fecha de finalización (solo si está completada)',
                                 validators=[Optional()])


class EficaciaAccionForm(BaseForm):
    eficacia = SelectField('Resultado', coerce=member_name, validators=[DataRequired()],
                           choices=[('', '— Elige un resultado —'),
                                    *((e.name, e.value) for e in EficaciaAccion)])
    fecha_evaluacion = DateField('Fecha de la evaluación', validators=[DataRequired()])
    comentario_eficacia = TextAreaField('Comentario')


# Processes and roles (``process-role-registers``, RG-2). The routes fill the
# owner, related-process and "reports to" pickers, leaving out the record
# itself; the service has the last word (no self-relation, no reporting cycle).
NO_MANAGER = ('', '— No reporta a ningún rol —')


class ProcesoForm(BaseForm):
    proceso = StringField('Nombre', validators=[DataRequired(), Length(max=100)])
    tipo = _choice('Tipo', TipoProceso, '— Sin tipo —')
    responsable_id = person_field('Responsable')
    relacionados = SelectMultipleField('Procesos relacionados', coerce=int, choices=[])
    anteriores = SelectMultipleField('Procesos anteriores (entregan sus salidas a este)',
                                     coerce=int, choices=[])
    siguientes = SelectMultipleField('Procesos siguientes (reciben las salidas de este)',
                                     coerce=int, choices=[])
    documentos = SelectMultipleField('Información documentada que cita', coerce=int, choices=[])
    entradas = TextAreaField('Entradas')
    salidas = TextAreaField('Salidas')
    recursos = TextAreaField('Recursos')
    criterio_calidad = TextAreaField('Criterios de operación')
    criterios_aceptacion = TextAreaField('Criterios de aceptación')
    no_conformidad = TextAreaField('Notas')


class LeadershipForm(BaseForm):
    date = DateField('Fecha de evidencia', validators=[DataRequired()])
    person_id = SelectField('Persona de alta dirección', coerce=optional_id,
                            choices=[], validators=[DataRequired()])
    subclause = SelectField('Apartado', choices=[(code, LEADERSHIP_LABELS.get(code, code))
                                                 for code in LEADERSHIP_SUBCLAUSES])
    description = TextAreaField('Descripción', validators=[DataRequired()])
    reference = TextAreaField('Documento o referencia (opcional)')
    review_ids = SelectMultipleField('Revisiones por la dirección citadas', coerce=int, choices=[])
    communication_ids = SelectMultipleField('Comunicaciones registradas citadas', coerce=int, choices=[])
    objective_ids = SelectMultipleField('Objetivos de calidad citados', coerce=int, choices=[])


class LeadershipAnnulmentForm(BaseForm):
    reason = TextAreaField('Motivo de anulación', validators=[DataRequired()])


class RolForm(BaseForm):
    rol = StringField('Nombre', validators=[DataRequired(), Length(max=50)])
    reporta_a_id = SelectField('Reporta a', coerce=optional_id, choices=[NO_MANAGER])
    procesos = SelectMultipleField('Procesos de los que es responsable', coerce=int, choices=[])
    # One item per line; the old free text is shown read-only by the page, never edited.
    lista_responsabilidades = TextAreaField('Responsabilidades (una por línea)')
    lista_autoridades = TextAreaField('Autoridades (una por línea)')
    compromiso_calidad = BooleanField('Compromiso con la calidad')
    alta_direccion = BooleanField('Alta dirección')
    descripcion_politica_calidad = TextAreaField('Política de calidad')


class RecursoCapacitacionForm(BaseForm):
    """A training resource (clause 7.1): its current fields only (decision PR4)."""

    recurso_necesario = TextAreaField('Recurso necesario', validators=[DataRequired()])
    # D15: the type is optional, the owner is a person and the status is required.
    tipo = optional_enum_field('Tipo', TipoRecursoCapacitacion, '— Sin tipo —')
    responsable_id = person_field('Responsable')
    estado = SelectField('Estado', coerce=member_name,
                         choices=[(m.name, m.value) for m in EstadoRecursoCapacitacion],
                         default=EstadoRecursoCapacitacion.activo.name,
                         validators=[DataRequired()])
    capacitacion_personal = BooleanField('Requiere capacitación del personal')
    descripcion_documentacion = TextAreaField('Descripción y documentación')


# External providers and their evaluations (``external-providers``, EP-2). The
# routes fill the process and evaluator pickers; the service has the last word
# (unique name and tax id, the tax id's shape, the dates, an active evaluator).
EVALUATION_SCALE = range(1, 6)  # mirrors SCORE_MIN and SCORE_MAX of ``services.providers``


def _evaluation_score(label):
    return SelectField(label, coerce=optional_id, validators=[DataRequired()],
                       choices=[('', '— Elige —'), *((n, str(n)) for n in EVALUATION_SCALE)])


class ProveedorForm(BaseForm):
    """An external provider (clause 8.4.1); its state is decided apart (EP2)."""

    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=200)])
    nif = StringField('NIF')
    contacto = StringField('Persona de contacto', validators=[Length(max=150)])
    email = StringField('Correo electrónico')
    telefono = StringField('Teléfono', validators=[Length(max=30)])
    tipo_suministro = _choice('Tipo de suministro', TipoSuministro)
    descripcion_suministro = TextAreaField('Qué suministra')
    procesos = SelectMultipleField('Procesos afectados', coerce=int, choices=[])
    criterios_seleccion = TextAreaField('Criterios de selección')
    fecha_proxima_evaluacion = DateField('Próxima evaluación', validators=[Optional()])
    notas = TextAreaField('Notas')


class CustomerOrderRevisionForm(BaseForm):
    """Draft requirements; historical revisions are read-only."""

    requirements = TextAreaField('Requisitos', validators=[DataRequired()])
    delivery_requirements = TextAreaField('Requisitos de entrega')
    post_delivery_requirements = TextAreaField('Requisitos de posventa')
    change_reason = TextAreaField('Motivo del cambio (obligatorio desde la revisión 2)')
    communicated_to = TextAreaField('Cambio comunicado a (obligatorio desde la revisión 2)')


class CustomerOrderForm(CustomerOrderRevisionForm):
    """First draft identity and requirements are saved together."""

    code = StringField('Código interno', validators=[DataRequired(), Length(max=50)])
    customer_id = SelectField('Cliente', coerce=optional_id, choices=[], validators=[DataRequired()])
    kind = _choice('Tipo', CustomerOrderKind)
    customer_reference = StringField('Referencia del cliente')
    received_date = DateField('Fecha de recepción', validators=[DataRequired()])


ORDER_CHECKS = dict(a='a) Requisitos del cliente', b='b) Entrega y posventa',
    c='c) No declarados pero necesarios', d='d) Legales y reglamentarios', e='e) Propios')


class CustomerOrderReviewForm(BaseForm):
    """Immutable decision; reviewer and day never enter the posted form."""

    differences_resolved = SelectField('Diferencias resueltas', choices=[('false', 'No'), ('true', 'Sí')])
    undocumented = SelectField('Sin declaración documentada del cliente', choices=[('false', 'No'), ('true', 'Sí')])
    confirmation_date = DateField('Fecha de confirmación del cliente', validators=[Optional()])
    confirmation_means = StringField('Medio o referencia de confirmación')
    result = _choice('Resultado', OrderReviewResult)


for _letter, _label in ORDER_CHECKS.items():
    setattr(CustomerOrderReviewForm, f'check_{_letter}', _choice(_label, RequirementCheck))
    setattr(CustomerOrderReviewForm, f'note_{_letter}', TextAreaField(f'Nota {_letter})'))


class CustomerOrderLinksForm(BaseForm):
    """Evidence remains editable after acceptance, but not cancellation."""

    communication_ids = SelectMultipleField('Comunicaciones (elige «Sin comunicaciones» para vaciar)', coerce=optional_id, choices=[])
    complaint_ids = SelectMultipleField('Reclamaciones (elige «Sin reclamaciones» para vaciar)', coerce=optional_id, choices=[])


class CustomerOrderCancellationForm(BaseForm):
    """Web-only cancellation justification."""

    reason = TextAreaField('Motivo de cancelación', validators=[DataRequired()])


class ClienteForm(BaseForm):
    """Customer master data; service validators normalize the NIF and email."""

    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=200)])
    nif = StringField('NIF')
    contacto = StringField('Persona de contacto', validators=[Length(max=150)])
    email = StringField('Correo electrónico')
    telefono = StringField('Teléfono', validators=[Length(max=30)])
    notas = TextAreaField('Notas')


class ReclamacionForm(BaseForm):
    """Lifecycle columns are deliberately absent: only transition routes write them."""

    cliente_id = SelectField('Cliente', coerce=optional_id, choices=[], validators=[DataRequired()])
    fecha_recepcion = DateField('Fecha de recepción', validators=[DataRequired()])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    canal = _choice('Canal', CanalContacto, empty='— Sin indicar —')
    no_conformidad_id = SelectField('No conformidad relacionada', coerce=optional_id, choices=[])


class EvaluacionProveedorForm(BaseForm):
    """A scored evaluation (EP3): the four scores from 1 to 5 and the next date."""

    fecha = DateField('Fecha de la evaluación', validators=[DataRequired()])
    evaluador_id = required_person_field('Evaluador')
    calidad = _evaluation_score('Calidad (1-5)')
    plazo = _evaluation_score('Plazo de entrega (1-5)')
    servicio = _evaluation_score('Servicio (1-5)')
    documentacion = _evaluation_score('Documentación (1-5)')
    comentario = TextAreaField('Comentario')
    fecha_proxima = DateField('Próxima evaluación', validators=[Optional()])


class VerificacionProveedorForm(BaseForm):
    """A verification of what a provider supplied (8.4.2 d, D17)."""

    fecha = DateField('Fecha de la verificación', validators=[DataRequired()])
    descripcion = TextAreaField('Qué se ha verificado', validators=[DataRequired()])
    metodo = _choice('Método', MetodoVerificacionProveedor)
    resultado = _choice('Resultado', ResultadoVerificacionProveedor)
    verificador_id = required_person_field('Verificado por')
    no_conformidad_id = SelectField('No conformidad que originó (opcional)', coerce=optional_id,
                                    choices=[])
    comentario = TextAreaField('Comentario')


# Context issues, interested parties and the QMS scope (``organization-context``,
# OC-3; clauses 4.1 to 4.3). The routes fill the people pickers; the service has
# the last word (the category matches the type, a justification when not
# relevant, the dates), and the routes show its refusals on the field.
RELEVANCE = {'1': True, '0': False}
NOT_EVALUATED = ('', 'Sin evaluar')


def relevance(value):
    """Select value to ``True``, ``False`` or ``None`` (not evaluated); stored values pass."""
    if value is None or isinstance(value, bool):
        return value
    return RELEVANCE.get(value)


def _relevance_field(label, empty=None):
    """Relevant (yes or no); with ``empty``, it may stay not evaluated."""
    choices = [('1', 'Sí'), ('0', 'No')]
    if empty is None:
        return SelectField(label, coerce=relevance, choices=choices,
                           validators=[InputRequired()])
    return SelectField(label, coerce=relevance, choices=[empty, *choices])


# Both groups of categories are offered whatever the type: the service decides.
CATEGORY_GROUPS = {tipo.value: [(c.name, c.value) for c in categories]
                   for tipo, categories in CATEGORIAS_POR_TIPO.items()}


class CuestionContextoForm(BaseForm):
    """A context issue (clause 4.1, OC1): what it is, its relevance, owner and dates."""

    tipo = _choice('Tipo', TipoContexto)
    categoria = SelectField('Categoría (según el tipo)', coerce=member_name,
                            choices=CATEGORY_GROUPS, validators=[DataRequired()])
    titulo = StringField('Título', validators=[DataRequired(), Length(max=200)])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    efecto = _choice('Efecto', EfectoCuestion)
    pertinente = _relevance_field('Pertinente para el SGC')
    justificacion_pertinencia = TextAreaField(
        'Justificación de la pertinencia (obligatoria si no es pertinente)')
    cambio_climatico = BooleanField('Relacionada con el cambio climático')
    responsable_id = person_field('Responsable')
    fecha_identificacion = DateField('Fecha de identificación', validators=[DataRequired()])
    fecha_revision = DateField('Próxima revisión', validators=[Optional()])
    estado = _choice('Estado', EstadoCuestion)
    notas = TextAreaField('Notas')


class ParteInteresadaForm(BaseForm):
    """An interested party (clause 4.2): its texts and the context fields of OC2."""

    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=50)])
    tipo = _choice('Tipo', TipoContexto, '— Sin indicar —')
    pertinente = _relevance_field('Pertinente para el SGC', NOT_EVALUATED)
    responsable_id = person_field('Responsable')
    fecha_revision = DateField('Próxima revisión', validators=[Optional()])
    requisitos_climaticos = BooleanField('Tiene requisitos relacionados con el cambio climático')
    necesidades_expectativas = TextAreaField('Necesidades y Expectativas')
    requisitos_identificados = TextAreaField('Requisitos Identificados')
    objetivo_estrategico = TextAreaField('Objetivo Estratégico')
    submit = SubmitField('Guardar')


class StakeholderRequirementForm(BaseForm):
    """A requirement of an interested party (4.2 c); the URL supplies the party."""

    requirement = TextAreaField('Requisito', validators=[DataRequired()])
    addressed = SelectField('¿Lo aborda el SGC?', coerce=optional_answer, choices=YES_NO)
    how_addressed = TextAreaField('Cómo lo aborda el SGC o por qué no',
                                  validators=[DataRequired()])

    def validate_addressed(self, field):
        if field.data is None:
            raise ValidationError('Indica si el SGC aborda el requisito.')


class AlcanceForm(BaseForm):
    """The texts of a scope draft (clause 4.3, OC3); the routes add the applicability rows."""

    declaracion = TextAreaField('Declaración del alcance', validators=[DataRequired()])
    productos_servicios = TextAreaField('Productos y servicios')
    centros = TextAreaField('Centros')
    notas = TextAreaField('Notas')


class AlcanceBorradorForm(AlcanceForm):
    """A draft's form: the texts plus what the version covers (decision D10).

    The lines are typed one per row, ``nombre | descripción`` (the description is optional);
    the routes fill the pickers.
    """

    procesos = SelectMultipleField('Procesos que cubre', coerce=int, choices=[])
    documentos = SelectMultipleField('Documentos que cita', coerce=int, choices=[])
    lineas_productos_servicios = TextAreaField(
        'Productos y servicios (uno por línea: nombre | descripción)')
    lineas_centros = TextAreaField('Centros (uno por línea: nombre | descripción)')


# Changes to the QMS and their tasks (``change-planning``, CP-3; clause 6.3). The
# routes fill the owner, origin record, process and document pickers and drop the
# fields an approved change keeps fixed (CP3); the service has the last word.
NO_ORIGIN_RECORD = ('', '— Sin registro de origen —')
ORIGIN_MISMATCH = ('El registro elegido no corresponde al origen «{origen}»; elige uno de ese '
                   'origen o ninguno.')


class GroupedSelect(widgets.Select):
    """A select over grouped choices (``{group: [(value, label), ...]}``).

    Each group is an ``<optgroup>``, except the group ``''``, whose options (the
    empty choice) come first and ungrouped.
    """

    def __call__(self, field, **kwargs):
        kwargs.setdefault('id', field.id)
        if 'required' not in kwargs and 'required' in getattr(field, 'flags', {}):
            kwargs['required'] = True
        html = [f'<select {widgets.html_params(name=field.name, **kwargs)}>']
        for group, choices in field.iter_groups():
            options = ''.join(self.render_option(value, label, selected, **render_kw)
                              for value, label, selected, render_kw in choices)
            if group:
                html.append(f'<optgroup {widgets.html_params(label=group)}>{options}</optgroup>')
            else:
                html.append(options)
        html.append('</select>')
        return Markup(''.join(html))


class CambioSGCForm(BaseForm):
    """A change to the QMS (CP1): its plan, the 6.3 considerations, owner and dates.

    ``registro_origen`` names the record behind the change as ``<link column>:<id>``
    (``accion_revision_id:5``), grouped by origin; it must be of the chosen origin.
    """

    titulo = StringField('Título', validators=[DataRequired(), Length(max=200)])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    origen = _choice('Origen', OrigenCambio)
    registro_origen = SelectField('Registro que lo origina (del origen elegido)',
                                  choices={'': [NO_ORIGIN_RECORD]}, default='',
                                  widget=GroupedSelect())
    proposito = TextAreaField('a) Propósito del cambio', validators=[DataRequired()])
    consecuencias = TextAreaField('a) Consecuencias potenciales')
    integridad = TextAreaField('b) Integridad del SGC')
    recursos = TextAreaField('c) Disponibilidad de recursos')
    responsabilidades = TextAreaField('d) Asignación de responsabilidades y autoridades')
    comunicacion = TextAreaField('Comunicación (a quién y cómo)')
    responsable_id = required_person_field('Responsable')
    fecha_propuesta = DateField('Fecha de propuesta', validators=[DataRequired()])
    fecha_prevista = DateField('Fecha prevista de implantación', validators=[Optional()])
    motivo_fecha_prevista = StringField(
        'Motivo del cambio de la fecha prevista (obligatorio si el cambio está aprobado)',
        validators=[Length(max=500)])
    procesos = SelectMultipleField('Procesos afectados', coerce=int, choices=[])
    documentos = SelectMultipleField('Documentos afectados', coerce=int, choices=[])
    roles = SelectMultipleField('Roles afectados', coerce=int, choices=[])

    def validate_registro_origen(self, field):
        """The record behind the change is of the chosen origin (CP1)."""
        column = (field.data or '').partition(':')[0]
        if not column:
            return
        origen = OrigenCambio.__members__.get(self.origen.data)
        if column not in CHANGE_LINKS or CHANGE_LINKS[column][0] is not origen:
            raise ValidationError(ORIGIN_MISMATCH.format(
                origen=origen.value if origen else self.origen.data))


class TareaCambioForm(BaseForm):
    """A task that carries out a change (CP4): its owner, deadline and follow-up."""

    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    responsable_id = required_person_field('Responsable')
    fecha_limite = DateField('Fecha límite', validators=[DataRequired()])
    estado = _choice('Estado', EstadoTareaCambio)
    fecha_completada = DateField('Fecha de finalización (solo si está completada)',
                                 validators=[Optional()])
    resultado = TextAreaField('Resultado')


class ImplantacionCambioForm(BaseForm):
    fecha_implantacion = DateField('Fecha de implantación', validators=[DataRequired()])


class EficaciaCambioForm(BaseForm):
    eficacia = SelectField('Resultado', coerce=member_name, validators=[DataRequired()],
                           choices=[('', '— Elige un resultado —'),
                                    *((e.name, e.value) for e in EficaciaCambio)])
    fecha_eficacia = DateField('Fecha de la revisión', validators=[DataRequired()])
    comentario_eficacia = TextAreaField('Comentario (obligatorio si no ha sido eficaz)')


class CancelacionCambioForm(BaseForm):
    motivo_cancelacion = TextAreaField('Motivo de la cancelación', validators=[DataRequired()])
