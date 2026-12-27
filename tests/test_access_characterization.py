"""Characterization of the HTTP access rules, plus policy consistency.

The endpoint table below locks the observed behaviour of every blueprint so
refactors (services, policy-driven routes) cannot change who may do what by
accident; the role table is the approved matrix, written by hand. ``test_policy_agrees_with_http`` keeps the policy module
and the routes from drifting apart.
"""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field
from datetime import date

import test_auth_bootstrap as bootstrap
from werkzeug.security import generate_password_hash

from app import session_lifetime
from app.extensions import db
from app.models import (
    AwarenessSession, AwarenessAttendee,
    AccionCorrectiva,
    AccionRevision,
    AccionRiesgo,
    AlcanceSGC,
    Auditoria,
    AuditoriaIndicador,
    CambioSGC,
    Capacitacion,
    Cliente,
    Reclamacion, MetaSatisfaccion, IndicadorSatisfaccion, SentidoMetaSatisfaccion,
    CategoriaCuestion,
    CompetenceRecord,
    CompetenceRequirement,
    ConfirmacionLectura,
    TipoConfirmacion,
    CompetenceType,
    CuestionContexto,
    Document,
    DocumentCategory,
    DocumentRevision,
    EfectoCuestion,
    EstadoAccionRiesgo,
    EstadoAlcance,
    EstadoRevision,
    EstadoRevisionDireccion,
    EvaluacionProveedor,
    FrecuenciaMedicion,
    HallazgoAuditoria,
    MedicionObjetivo,
    Mejora,
    NoConformidad,
    ObjetivoCalidad,
    Oportunidad,
    OrigenCambio,
    OrigenRiesgo,
    ParteInteresada,
    Person,
    ProcesoOperacion,
    ProgramaAuditoria,
    Proveedor,
    RecursoCapacitacion,
    RevisionDireccion,
    Riesgo,
    RoleEnum,
    RolResponsabilidad,
    SatisfaccionCliente,
    SentidoObjetivo,
    TareaCambio,
    TipoAccionRevision,
    TipoContexto,
    TipoHallazgo,
    TipoSuministro,
    User,
)
from app.services.qms_scope import CATALOGUE
from mcp_support import survey_values

PASSWORD_HASH = generate_password_hash("StrongPassword123!")  # hashed once: scrypt is slow
DASHBOARD = "/dashboard/"


@dataclass(frozen=True)
class Endpoint:
    """One characterized route: what it does and what a success looks like."""

    resource: str  # policy Resource member name
    action: str  # policy Action member value
    method: str
    url: str
    ok_status: int
    body: dict = field(default_factory=dict)
    as_json: bool = False



NC = dict(
    descripcion="Desviacion",
    fecha_detectada="2026-10-05",
    responsable="Ana",
    estado="Abierta",
    accion_correctiva="",
)
AUDIT = dict(
    area_auditada="Compras",
    fecha="2026-10-05",
    auditor="Luis",
    resultado="OK",
    accion_correctiva="",
    estado="PENDIENTE",
)
PROGRAMME = dict(anio="2027", objetivos="Objetivos", alcance="Alcance")
PROGRAMME_EDIT = PROGRAMME | {"anio": "2026"}
FINDING = dict(tipo="observacion", clausula="8.5.1", descripcion="Hallazgo", evidencia="")
DOC = dict(
    title="Manual",
    code="DOC-NEW",
    category="MANUAL_CALIDAD",
    owner_id="1",
    next_review_date="",
    author_id="1",
    content="Texto",
)
# Document 1 has a revision in force, so its code is locked (DC-4): the edit keeps it.
DOC_EDIT = DOC | {"code": "DOC-1"}
DRAFT = dict(content="Texto nuevo", change_summary="Cambio", author_id="1")
IMPROVEMENT = dict(descripcion="NC", origen="otro", fecha_identificacion="2026-10-05", beneficio="b")
CUSTOMER = dict(nombre="Cliente nuevo", nif="", contacto="", email="", telefono="", notas="")
COMPLAINT = dict(cliente_id="1", fecha_recepcion="2026-02-01", descripcion="Retraso",
                 canal="web", no_conformidad_id="")
SURVEY = dict(
    cliente_id="1", tipo_encuesta="otra", canal="otro",
    fecha_encuesta="2026-10-05", puntuacion="8", comentarios=""
)
TRAINING = dict(
    tema="Calidad",
    fecha="2026-10-05",
    personal="Ana",
    duracion_horas="2",
    evaluacion_final="A",
)
PARTY = dict(nombre="Clientes new")
NEW_USER = dict(
    username="persona.nueva",
    email="persona.nueva@example.com",
    role="OPERATIVO",
    password="ClaveNueva2026",
    confirm_password="ClaveNueva2026",
)
USER_EDIT = dict(email="operativo.nuevo@example.com", role="OPERATIVO")
PERSON = dict(nombre="Persona nueva", email="", rol_ids="1", user_id="", activo="y",
              notas="")
REQUIREMENT = dict(rol_id="1", tipo="formacion", descripcion="Curso", criterio="")
RECORD = dict(
    requisito_id="",
    evidencia="Certificado",
    capacitacion_id="",
    fecha_obtencion="2026-10-05",
    fecha_caducidad="",
    evaluacion_eficacia="pendiente",
    fecha_evaluacion="",
    evaluador_id="",
)


ACTION = dict(descripcion="Afilar el molde", responsable_id="1", fecha_prevista="2026-10-20",
              fecha_realizada="")
OBJECTIVE = dict(titulo="Entregas", descripcion="", proceso_id="", indicador="% a tiempo",
                 unidad="%", meta="95", sentido="mayor_igual", valor_inicial="",
                 responsable_id="1", anio="", fecha_inicio="2026-01-01",
                 fecha_limite="2026-12-31", frecuencia="mensual", recursos="", evaluacion="")
# Dated well before any day the suite runs on: a measurement is never in the future.
MEASUREMENT = dict(fecha="2026-02-28", valor="96", comentario="", registrado_por_id="")
REVIEW = dict(fecha="2026-07-10", periodo_desde="2026-04-01", periodo_hasta="2026-06-30",
              asistente_ids="1", comentario_contexto="Cambio")
REVIEW_ACTION = dict(tipo="mejora", descripcion="Seguir", responsable_id="1",
                     fecha_limite="2026-12-31", estado="pendiente", fecha_completada="",
                     resultado="")

# Risks and opportunities (RO-3); dated well before any day the suite runs on.
REGISTER = dict(descripcion="Descripción", origen="interno", parte_interesada_id="",
                proceso_id="", responsable_id="1", estado="", fecha_identificacion="2026-02-01",
                fecha_revision="", notas="")
RISK = REGISTER | dict(titulo="Riesgo", estado="identificado", probabilidad="4", impacto="5",
                       tratamiento="mitigar", probabilidad_residual="", impacto_residual="")
OPPORTUNITY = REGISTER | dict(titulo="Oportunidad", estado="identificada", beneficio="3",
                              viabilidad="4", decision="")
RISK_ACTION = dict(descripcion="Seguir", responsable_id="1", fecha_limite="2026-12-31",
                   estado="completada", fecha_completada="2026-02-28")
EVALUATION = dict(eficacia="eficaz", fecha_evaluacion="2026-03-01", comentario_eficacia="")
# Processes and roles (RG-2 of process-role-registers); role 2 is seeded.
PROCESS = dict(proceso="Proceso nuevo", tipo="operativo", responsable_id="1", entradas="",
               salidas="", recursos="", criterio_calidad="", criterios_aceptacion="",
               control_proveedor="y", no_conformidad="")
ROLE = dict(rol="Rol nuevo", reporta_a_id="2", responsabilidades="", autoridades="",
            compromiso_calidad="y", descripcion_politica_calidad="")
# Training resources and audit indicators (RG-3); record 1 of each is seeded.
TRAINING_RESOURCE = dict(recurso_necesario="Sala", capacitacion_personal="y",
                         descripcion_documentacion="")
INDICATOR = dict(area_auditoria="Ventas", fecha_auditoria="2026-10-05", resultado="",
                 accion_correctiva="", indicador_desempeno="")
# External providers (EP-2 of external-providers); the evaluation is dated well
# before any day the suite runs on.
PROVIDER = dict(nombre="Proveedor nuevo", nif="", contacto="", email="", telefono="",
                tipo_suministro="servicio", descripcion_suministro="", criterios_seleccion="",
                fecha_proxima_evaluacion="", notas="")
PROVIDER_EVALUATION = dict(fecha="2026-02-28", evaluador_id="1", calidad="4", plazo="4",
                           servicio="3", documentacion="5", comentario="", fecha_proxima="")
# Context issues and the QMS scope (OC-3 of organization-context). Issue 1 is cited by
# nothing; scope version 1 is in force and version 2 is the draft.
ISSUE = dict(tipo="interna", categoria="recursos", titulo="Cuestión nueva", descripcion="d",
             efecto="neutro", pertinente="1", justificacion_pertinencia="",
             cambio_climatico="", responsable_id="", fecha_identificacion="2026-02-01",
             fecha_revision="", estado="vigente", notas="")
SCOPE_TEXTS = dict(declaracion="Alcance", productos_servicios="", centros="", notas="")
# Changes to the QMS (CP-3 of change-planning); change 1 has task 1, change 2 none.
CHANGE = dict(titulo="Cambio nuevo", descripcion="d", origen="otro", registro_origen="",
              proposito="p", consecuencias="", integridad="", recursos="", responsabilidades="",
              comunicacion="", responsable_id="1", fecha_propuesta="2026-02-01",
              fecha_prevista="")
CHANGE_TASK = dict(descripcion="Tarea", responsable_id="1", fecha_limite="2026-12-31",
                   estado="pendiente", fecha_completada="", resultado="")
SCOPE_DRAFT = SCOPE_TEXTS | {f"aplica-{code}": "y" for code, _ in CATALOGUE}


def _register(base, new, action_id):
    """A risk or opportunity register: record 1 has action ``action_id``; record 2 none."""
    item = f"{base}1/acciones/{action_id}"
    form = RISK if base == "/riesgos/" else OPPORTUNITY
    return [
        *_html("RISKS_OPPORTUNITIES", base, (new, form), ("1/editar", form), "2/eliminar"),
        Endpoint("RISKS_OPPORTUNITIES", "read", "GET", f"{base}1", 200),
        Endpoint("RISKS_OPPORTUNITIES", "read", "GET", f"{base}pdf", 200),  # RO-4
        Endpoint("RISKS_OPPORTUNITIES", "create", "POST", f"{base}1/acciones/nueva", 302,
                 RISK_ACTION),
        Endpoint("RISKS_OPPORTUNITIES", "update", "POST", f"{item}/editar", 302, RISK_ACTION),
        Endpoint("RISKS_OPPORTUNITIES", "update", "POST", f"{item}/eficacia", 302, EVALUATION),
        Endpoint("RISKS_OPPORTUNITIES", "delete", "POST", f"{item}/eliminar", 302),
    ]


def _html(resource, base, create, update, delete):
    """Endpoints for a classic HTML register (list/new/edit/delete).

    ``delete=None`` for a register without a delete route.
    """
    return [
        Endpoint(resource, "read", "GET", base, 200),
        Endpoint(resource, "create", "POST", f"{base}{create[0]}", 302, create[1]),
        Endpoint(resource, "update", "POST", f"{base}{update[0]}", 302, update[1]),
        *([Endpoint(resource, "delete", "POST", f"{base}{delete}", 302)] if delete else []),
    ]


def _json(resource, base, create, update):
    """Endpoints for a JSON register under ``base`` (trailing slash)."""
    return [
        Endpoint(resource, "read", "GET", base, 200),
        Endpoint(resource, "create", "POST", base, 201, create, True),
        Endpoint(resource, "update", "PUT", f"{base}1", 200, update, True),
        Endpoint(resource, "delete", "DELETE", f"{base}1", 200),
    ]


CONFIRMATION = dict(persona_id='1', tipo='objetivos', document_revision_id='',
                    fecha_confirmacion='2020-01-01', notas='Evidence')

KNOWLEDGE = dict(kind='conocimiento', title='Tool set-up', summary='Keep evidence',
                 source='Workshop', owner_id='1', next_review_date='')

COMMUNICATION = dict(title='Quality results', content='Explain performance', scope='ambas',
                     channel='web', owner_id='1', frequency='Every month',
                     next_date='2026-12-01', audience_text='All staff')

DESIGN = dict(title='New design', description='Product', owner_id='1')
DESIGN_STAGE = dict(name='Stage', owner_id='1')

INFRASTRUCTURE = dict(codigo='INF-NEW', nombre='Prensa', tipo='equipo_proceso',
                      frecuencia='Cada mes', fecha_proxima='2099-01-01', responsable_id='')

ENVIRONMENT = dict(proceso_id='2', factor='fisico', descripcion='Temperature', criterio='18–25 °C',
                   frecuencia='Monthly', fecha_proxima='2099-01-01', responsable_id='')

CONTROL = dict(proceso_id='2', descripcion='Inspection', criterio='1 mm', frecuencia='Every batch',
               registro_esperado='Report', fecha_proxima='2099-01-01', responsable_id='')

SATISFACTION_TARGET = dict(periodo_desde='2026-01-01', periodo_hasta='2026-12-31',
                           indicador='media_encuestas', valor_objetivo='8', sentido='minimo')

ENDPOINTS = [
    *[Endpoint('LEADERSHIP', 'read', 'GET', url, 200)
      for url in ('/liderazgo/', '/liderazgo/alta-direccion', '/liderazgo/cobertura', '/liderazgo/1')],
    Endpoint('LEADERSHIP', 'create', 'GET', '/liderazgo/nueva', 200),
    Endpoint('LEADERSHIP', 'create', 'POST', '/liderazgo/nueva', 302,
             dict(date='2020-01-02', person_id='1', subclause='5.1.1 a', description='Minutes')),
    Endpoint('LEADERSHIP', 'delete', 'GET', '/liderazgo/1/anular', 200),
    Endpoint('LEADERSHIP', 'delete', 'POST', '/liderazgo/1/anular', 302, {'reason': 'Duplicate'}),
    *_html('SATISFACTION_TARGETS', '/metas-satisfaccion/', ('nueva', SATISFACTION_TARGET),
           ('1/editar', SATISFACTION_TARGET), None),
    Endpoint('CUSTOMER_SATISFACTION', 'read', 'GET', '/analisis-satisfaccion/', 200),
    *_html('OPERATIONAL_CONTROLS', '/controles/', ('nuevo', CONTROL),
           ('1/editar', CONTROL), '1/eliminar'),
    Endpoint('OPERATIONAL_CONTROLS', 'read', 'GET', '/controles/1', 200),
    Endpoint('OPERATIONAL_CONTROLS', 'create', 'POST', '/controles/1/ejecuciones/nueva',
             302, dict(fecha='2020-01-01', resultado='conforme', realizado_por='Ana',
                       evidencia='Report R-1', fecha_proxima='2099-01-01', no_conformidad_id='')),
    *_html('PROCESS_ENVIRONMENT', '/ambiente/', ('nuevo', ENVIRONMENT),
           ('1/editar', ENVIRONMENT), '1/eliminar'),
    Endpoint('PROCESS_ENVIRONMENT', 'read', 'GET', '/ambiente/1', 200),
    Endpoint('PROCESS_ENVIRONMENT', 'create', 'POST', '/ambiente/1/comprobaciones/nueva',
             302, dict(fecha='2020-01-01', resultado='conforme', realizado_por='Ana',
                       evidencia='21 °C', fecha_proxima='2099-01-01')),
    *_html('INFRASTRUCTURE', '/infraestructura/', ('nuevo', INFRASTRUCTURE),
           ('1/editar', INFRASTRUCTURE | {'codigo': 'INF-1'}), '1/eliminar'),
    Endpoint('INFRASTRUCTURE', 'read', 'GET', '/infraestructura/1', 200),
    Endpoint('INFRASTRUCTURE', 'create', 'POST', '/infraestructura/1/mantenimientos/nuevo',
             302, dict(fecha='2020-01-01', tipo='preventivo', resultado='conforme',
                       realizado_por='Ana', evidencia='Parte M-1', fecha_proxima='2099-01-01',
                       no_conformidad_id='')),
    Endpoint('CUSTOMER_ORDER', 'read', 'GET', '/pedidos/', 200),
    Endpoint('CUSTOMER_ORDER', 'create', 'GET', '/pedidos/nuevo', 200),    Endpoint('RELEASE', 'read', 'GET', '/liberacion/', 200),
    Endpoint('RELEASE', 'create', 'GET', '/liberacion/nueva', 200),
    *_html('PRODUCTION', '/produccion/',
           ('nuevo', dict(code='O-NEW', kind='production', title='Container', process_id='1')),
           ('1/editar', dict(code='O-1', kind='service', title='Service', process_id='1')), '1/eliminar'),
    Endpoint('PRODUCTION', 'read', 'GET', '/produccion/1', 200),
    Endpoint('PRODUCTION', 'update', 'POST', '/produccion/1/transicion', 302, {'target': 'in_progress'}),
    *_html('DESIGN', '/diseno/', ('nuevo', DESIGN), ('1/editar', DESIGN), '2/eliminar'),
    Endpoint('DESIGN', 'read', 'GET', '/diseno/1', 200),
    Endpoint('DESIGN', 'create', 'POST', '/diseno/1/etapas/nueva', 302, DESIGN_STAGE),
    Endpoint('DESIGN', 'update', 'POST', '/diseno/1/etapas/1/editar', 302, DESIGN_STAGE),
    Endpoint('DESIGN', 'update', 'POST', '/diseno/1/etapas/1/eliminar', 302),
    Endpoint('DESIGN', 'update', 'POST', '/diseno/1/transicion', 302, {'target': 'planificado'}),
    *_html('COMMUNICATION', '/comunicaciones/', ('nuevo', COMMUNICATION),
           ('1/editar', COMMUNICATION), '1/eliminar'),
    Endpoint('COMMUNICATION', 'read', 'GET', '/comunicaciones/1', 200),
    *_html('KNOWLEDGE', '/conocimientos/', ('nuevo', KNOWLEDGE),
           ('1/editar', KNOWLEDGE), '1/eliminar'),
    Endpoint('KNOWLEDGE', 'read', 'GET', '/conocimientos/1', 200),
    *_html('MEASURING_EQUIPMENT', '/equipos/', ('nuevo', dict(codigo='NEW', nombre='Nuevo')),
           ('1/editar', dict(codigo='EQ-1', nombre='Equipo editado')), '1/eliminar'),
    Endpoint('MEASURING_EQUIPMENT', 'read', 'GET', '/equipos/1', 200),
    Endpoint('MEASURING_EQUIPMENT', 'create', 'POST', '/equipos/1/comprobaciones/nueva',
             302, dict(fecha='2020-01-01', tipo='calibracion', resultado='apto',
                       realizado_por='Lab', referencia='Patrón', fecha_proxima='2099-01-01',
                       etiqueta_actualizada='si', proteccion_intacta='si')),
    *_html('AWARENESS', '/sensibilizacion/',
           ('nueva', dict(fecha='2026-10-05', presenter_id='1', topic_a='y', attendee_ids='1')),
           ('1/editar', dict(fecha='2026-10-05', presenter_id='1', topic_a='y', attendee_ids='1')),
           '1/eliminar'),
    Endpoint('AWARENESS', 'read', 'GET', '/sensibilizacion/1', 200),
    Endpoint('AWARENESS', 'update', 'POST', '/sensibilizacion/1/cerrar', 302),
    Endpoint('AWARENESS', 'update', 'POST', '/sensibilizacion/1/resultados/1', 302,
             dict(result='comprende', method='pregunta')),
    *_html('READ_CONFIRMATIONS', '/confirmaciones/', ('nueva', CONFIRMATION),
           ('1/editar', CONFIRMATION), '1/eliminar'),
    Endpoint('READ_CONFIRMATIONS', 'read', 'GET', '/confirmaciones/1', 200),
    *_html("NONCONFORMITIES", "/no_conformidades/", ("nueva", NC),
           ("editar/1", NC), "eliminar/1"),
    # Corrective actions live under their nonconformity (NC-3 of nc-capa-loop);
    # its page lists them. Verifying and closing narrow the role in the service
    # (administrators and auditors), so tests/test_corrective_action_routes.py
    # characterizes them, like cancel and reopen.
    Endpoint("CORRECTIVE_ACTIONS", "read", "GET", "/no_conformidades/1", 200),
    Endpoint("CORRECTIVE_ACTIONS", "create", "POST", "/no_conformidades/1/acciones/nueva",
             302, ACTION),
    Endpoint("CORRECTIVE_ACTIONS", "update", "POST",
             "/no_conformidades/1/acciones/1/editar", 302, ACTION),
    Endpoint("CORRECTIVE_ACTIONS", "delete", "POST",
             "/no_conformidades/1/acciones/1/eliminar", 302),
    *_html("AUDITS", "/auditorias/", ("nueva", AUDIT), ("editar/1", AUDIT),
           "eliminar/1"),
    Endpoint("AUDITS", "read", "GET", "/auditorias/1", 200),
    # Findings live under their audit (AP-3 of audit-programme); audit 2 holds
    # finding 1, so audit 1 stays deletable.
    Endpoint("AUDITS", "create", "POST", "/auditorias/2/hallazgos/nuevo", 302, FINDING),
    Endpoint("AUDITS", "update", "POST", "/auditorias/2/hallazgos/1/editar", 302, FINDING),
    Endpoint("AUDITS", "delete", "POST", "/auditorias/2/hallazgos/1/eliminar", 302),
    # Programme 1 (2026) has no audits, so deleting it succeeds. Approving narrows
    # the role to administrators, so tests/test_audit_screens.py characterizes it.
    *_html("AUDITS", "/programas-auditoria/", ("nuevo", PROGRAMME),
           ("1/editar", PROGRAMME_EDIT), "1/eliminar"),
    Endpoint("AUDITS", "read", "GET", "/programas-auditoria/1", 200),
    # Documents are withdrawn, never deleted (DC6); document 1 is in force, so
    # every role reads its page. The workflow narrows roles in its service.
    *_html("DOCUMENTS", "/documents/", ("new", DOC), ("edit/1", DOC_EDIT), None),
    Endpoint("DOCUMENTS", "read", "GET", "/documents/1", 200),
    # The revision workflow (DC-3). Revision 2 is a draft: editing and
    # submitting it succeed, the form pages answer 200, and publishing a draft
    # is refused with a flash on the document's page. Revision 3 (document 2)
    # is in review, which the reject page needs (DC-4). Approving and
    # withdrawing narrow the role to administrators, so
    # tests/test_document_screens.py characterizes them.
    Endpoint("DOCUMENTS", "create", "GET", "/documents/1/revisions/new", 200),
    Endpoint("DOCUMENTS", "update", "POST", "/documents/1/revisions/2/edit", 302, DRAFT),
    Endpoint("DOCUMENTS", "update", "POST", "/documents/1/revisions/2/submit", 302),
    Endpoint("DOCUMENTS", "update", "GET", "/documents/2/revisions/3/reject", 200),
    Endpoint("DOCUMENTS", "update", "POST", "/documents/1/revisions/2/publish", 302),
    *_html("IMPROVEMENTS", "/mejoras/", ("nueva", IMPROVEMENT),
           ("editar/1", IMPROVEMENT), "eliminar/1"),
    # Customer 1 holds survey 1 and complaint 1; customer 2 is deletable.
    *_html("CUSTOMERS", "/clientes/", ("nuevo", CUSTOMER), ("1/editar", CUSTOMER), "2/eliminar"),
    Endpoint("CUSTOMERS", "read", "GET", "/clientes/1", 200),
    *_html("COMPLAINTS", "/reclamaciones/", ("nueva", COMPLAINT),
           ("1/editar", COMPLAINT), None),
    Endpoint("COMPLAINTS", "read", "GET", "/reclamaciones/1", 200),
    Endpoint("COMPLAINTS", "update", "POST", "/reclamaciones/1/responder", 302,
             dict(respuesta="Enviado")),
    Endpoint("COMPLAINTS", "update", "POST", "/reclamaciones/1/cancelar", 302,
             dict(motivo_cancelacion="Duplicada")),
    *_html("CUSTOMER_SATISFACTION", "/satisfaccion_cliente/", ("nueva", SURVEY),
           ("editar/1", SURVEY), "eliminar/1"),
    *_html("TRAINING", "/capacitaciones/", ("nueva", TRAINING),
           ("editar/1", TRAINING), "eliminar/1"),
    *_html("INTERESTED_PARTIES", "/partes_interesadas/", ("nueva", PARTY),
           ("editar/1", PARTY), "eliminar/1"),
    # Users are deactivated, never deleted (U2): no delete route. User 3 is
    # the seeded "operativo" account (one user per role, in RoleEnum order).
    *_html("USERS", "/usuarios/", ("nuevo", NEW_USER), ("3/editar", USER_EDIT), None),
    # Account actions are updates too; without a reset base URL the link
    # action answers with a flash on the list, so nothing is mailed.
    *[Endpoint("USERS", "update", "POST", f"/usuarios/3/{action}", 302)
      for action in ("desactivar", "reactivar", "enviar-enlace")],
    # One settings row per installation: read the page, save the company data.
    Endpoint("SETTINGS", "read", "GET", "/configuracion/", 200),
    Endpoint("SETTINGS", "update", "POST", "/configuracion/empresa", 302,
             dict(razon_social="Talleres Norte S.L.")),
    Endpoint("SETTINGS", "update", "POST", "/configuracion/correo", 302,
             dict(smtp_servidor="", smtp_seguridad="starttls")),
    # Without a sender anywhere, the test message answers with a flash: nothing is mailed.
    Endpoint("SETTINGS", "update", "POST", "/configuracion/correo/prueba", 302),
    # Person 1 and competence record 1 are seeded; nothing cites requirement 1
    # or person 2, so the deletes succeed.
    *_html("PEOPLE", "/personas/", ("nueva", PERSON), ("1/editar", PERSON), "2/eliminar"),
    Endpoint("PEOPLE", "read", "GET", "/personas/1", 200),
    *_html("COMPETENCE", "/competencias/requisitos/", ("nuevo", REQUIREMENT),
           ("1/editar", REQUIREMENT), "1/eliminar"),
    Endpoint("COMPETENCE", "create", "POST", "/competencias/personas/1/nueva", 302, RECORD),
    Endpoint("COMPETENCE", "update", "POST", "/competencias/1/editar", 302, RECORD),
    Endpoint("COMPETENCE", "delete", "POST", "/competencias/1/eliminar", 302),
    Endpoint("COMPETENCE", "read", "GET", "/competencias/matriz", 200),
    # Objective 1 has measurement 1, so its target is fixed and it cannot be
    # deleted; objective 2 has none, so deleting it succeeds (QO-2).
    *_html("QUALITY_OBJECTIVES", "/objetivos-calidad/", ("nuevo", OBJECTIVE),
           ("1/editar", OBJECTIVE), "2/eliminar"),
    Endpoint("QUALITY_OBJECTIVES", "read", "GET", "/objetivos-calidad/1", 200),
    # The yearly PDF (QO-3) is rendered for real, so the print template is exercised.
    Endpoint("QUALITY_OBJECTIVES", "read", "GET", "/objetivos-calidad/pdf?anio=2026", 200),
    Endpoint("QUALITY_OBJECTIVES", "update", "POST", "/objetivos-calidad/1/estado/alcanzado",
             302),
    Endpoint("QUALITY_OBJECTIVES", "create", "POST", "/objetivos-calidad/1/mediciones/nueva",
             302, MEASUREMENT),
    Endpoint("QUALITY_OBJECTIVES", "update", "POST",
             "/objetivos-calidad/1/mediciones/1/editar", 302, MEASUREMENT),
    Endpoint("QUALITY_OBJECTIVES", "delete", "POST",
             "/objetivos-calidad/1/mediciones/1/eliminar", 302),
    # Review 1 is a draft with action 1; review 2 a draft without actions, so
    # deleting it succeeds; review 3 is held, so it takes conclusions (MR-2).
    # Holding and closing narrow the role to administrators, so
    # tests/test_management_review_screens.py characterizes them.
    *_html("MANAGEMENT_REVIEW", "/revisiones-direccion/", ("nueva", REVIEW),
           ("1/editar", REVIEW), "2/eliminar"),
    Endpoint("MANAGEMENT_REVIEW", "read", "GET", "/revisiones-direccion/1", 200),
    Endpoint("MANAGEMENT_REVIEW", "read", "GET", "/revisiones-direccion/acciones", 200),
    # The minutes PDF (MR-3) is rendered for real: draft 1 computes its inputs
    # live, held review 3 shows its frozen ones.
    Endpoint("MANAGEMENT_REVIEW", "read", "GET", "/revisiones-direccion/1/pdf", 200),
    Endpoint("MANAGEMENT_REVIEW", "read", "GET", "/revisiones-direccion/3/pdf", 200),
    Endpoint("MANAGEMENT_REVIEW", "update", "POST", "/revisiones-direccion/3/conclusiones",
             302, dict(conclusiones="Conforme")),
    Endpoint("MANAGEMENT_REVIEW", "create", "POST", "/revisiones-direccion/1/acciones/nueva",
             302, REVIEW_ACTION),
    Endpoint("MANAGEMENT_REVIEW", "update", "POST",
             "/revisiones-direccion/1/acciones/1/editar", 302, REVIEW_ACTION),
    Endpoint("MANAGEMENT_REVIEW", "delete", "POST",
             "/revisiones-direccion/1/acciones/1/eliminar", 302),
    # Risk 1 holds the completed action 1 and opportunity 1 the completed action 2;
    # risk 2 and opportunity 2 have none, so deleting them succeeds (RO-3).
    *_register("/riesgos/", "nuevo", 1),
    *_register("/oportunidades/", "nueva", 2),
    # Process 1 is related to and cited by nothing, and role 1 has neither
    # competence requirements nor subordinates (test_the_seeded_role_1_is_deletable),
    # so deleting them succeeds (RG-2). Their JSON registers stay below.
    *_html("PROCESS_OPERATIONS", "/procesos/", ("nuevo", PROCESS), ("1/editar", PROCESS),
           "1/eliminar"),
    Endpoint("PROCESS_OPERATIONS", "read", "GET", "/procesos/1", 200),
    *_html("ROLES_RESPONSIBILITIES", "/roles/", ("nuevo", ROLE), ("1/editar", ROLE),
           "1/eliminar"),
    Endpoint("ROLES_RESPONSIBILITIES", "read", "GET", "/roles/1", 200),
    # Nothing cites a training resource or an audit indicator (RG-3); their JSON
    # registers stay below.
    *_html("TRAINING_RESOURCES", "/recursos-formacion/", ("nuevo", TRAINING_RESOURCE),
           ("1/editar", TRAINING_RESOURCE), "1/eliminar"),
    Endpoint("TRAINING_RESOURCES", "read", "GET", "/recursos-formacion/1", 200),
    *_html("AUDIT_INDICATORS", "/indicadores-auditoria/", ("nuevo", INDICATOR),
           ("1/editar", INDICATOR), "1/eliminar"),
    Endpoint("AUDIT_INDICATORS", "read", "GET", "/indicadores-auditoria/1", 200),
    # Provider 1 holds evaluation 1; provider 2 has none, so deleting it succeeds.
    # Approving, conditioning and blocking narrow the role to administrators, so
    # tests/test_provider_screens.py characterizes them (EP-2).
    *_html("EXTERNAL_PROVIDERS", "/proveedores/", ("nuevo", PROVIDER), ("1/editar", PROVIDER),
           "2/eliminar"),
    Endpoint("EXTERNAL_PROVIDERS", "read", "GET", "/proveedores/1", 200),
    # The approved-providers PDF (EP-3) is rendered for real, so its template is exercised.
    Endpoint("EXTERNAL_PROVIDERS", "read", "GET", "/proveedores/pdf", 200),
    Endpoint("EXTERNAL_PROVIDERS", "create", "POST", "/proveedores/1/evaluaciones/nueva", 302,
             PROVIDER_EVALUATION),
    Endpoint("EXTERNAL_PROVIDERS", "update", "POST", "/proveedores/1/evaluaciones/1/editar", 302,
             PROVIDER_EVALUATION),
    Endpoint("EXTERNAL_PROVIDERS", "delete", "POST", "/proveedores/1/evaluaciones/1/eliminar",
             302),
    *_html("ORGANIZATION_CONTEXT", "/contexto/", ("nueva", ISSUE), ("1/editar", ISSUE),
           "1/eliminar"),
    Endpoint("ORGANIZATION_CONTEXT", "read", "GET", "/contexto/1", 200),
    # Every role reads every scope version. A draft exists, so «Nuevo borrador» goes to
    # it; deleting a draft is for its writers (an update). Approving narrows the role to
    # administrators, so tests/test_scope_screens.py characterizes it.
    *[Endpoint("ORGANIZATION_CONTEXT", "read", "GET", url, 200)
      for url in ("/alcance/", "/alcance/historial", "/alcance/1", "/alcance/2")],
    # The scope PDF (OC-4): the current version and any version, the draft included.
    *[Endpoint("ORGANIZATION_CONTEXT", "read", "GET", url, 200)
      for url in ("/alcance/pdf", "/alcance/1/pdf", "/alcance/2/pdf")],
    Endpoint("ORGANIZATION_CONTEXT", "create", "POST", "/alcance/nuevo", 302, SCOPE_TEXTS),
    Endpoint("ORGANIZATION_CONTEXT", "update", "POST", "/alcance/2/editar", 302, SCOPE_DRAFT),
    Endpoint("ORGANIZATION_CONTEXT", "update", "POST", "/alcance/2/eliminar", 302),
    # Changes to the QMS (CP-3 of change-planning): change 2 has no tasks, so deleting it
    # succeeds. Approving, implementing, reviewing and cancelling narrow the role, so
    # tests/test_change_screens.py characterizes them.
    *_html("QMS_CHANGES", "/cambios/", ("nuevo", CHANGE), ("1/editar", CHANGE), "2/eliminar"),
    Endpoint("QMS_CHANGES", "read", "GET", "/cambios/1", 200),
    # The change register and a change's plan as PDFs (CP-4), rendered for real.
    *[Endpoint("QMS_CHANGES", "read", "GET", url, 200)
      for url in ("/cambios/pdf", "/cambios/1/pdf")],
    Endpoint("QMS_CHANGES", "create", "POST", "/cambios/1/tareas/nueva", 302, CHANGE_TASK),
    Endpoint("QMS_CHANGES", "update", "POST", "/cambios/1/tareas/1/editar", 302, CHANGE_TASK),
    Endpoint("QMS_CHANGES", "delete", "POST", "/cambios/1/tareas/1/eliminar", 302),
    *_json("IMPROVEMENTS", "/mejoras/api/",
           {"descripcion": "NC", "fecha_identificacion": "2026-10-05"}, {"beneficio": "x"}),
    Endpoint("IMPROVEMENTS", "read", "GET", "/mejoras/1", 200),
    # Read-only legacy register (D19): writes are refused with 422, an administrator deletes.
    Endpoint("AUDIT_INDICATORS", "read", "GET", "/auditoria_indicador/", 200),
    Endpoint("AUDIT_INDICATORS", "create", "POST", "/auditoria_indicador/", 422,
             {"area_auditoria": "Ventas"}, True),
    Endpoint("AUDIT_INDICATORS", "update", "PUT", "/auditoria_indicador/1", 422,
             {"resultado": "ok"}, True),
    Endpoint("AUDIT_INDICATORS", "delete", "DELETE", "/auditoria_indicador/1", 200),
    *_json("ROLES_RESPONSIBILITIES", "/rol_responsabilidad/", {"rol": "Nuevo"},
           {"descripcion_politica_calidad": "x"}),
    *_json("TRAINING_RESOURCES", "/recurso_capacitacion/",
           {"recurso_necesario": "Sala"}, {"descripcion_documentacion": "x"}),
    *_json("PROCESS_OPERATIONS", "/proceso_operacion/", {"proceso": "Nuevo"},
           {"criterio_calidad": "x"}),
]

ADMIN, AUDITOR, OPERATIVO = (
    RoleEnum.ADMINISTRADOR,
    RoleEnum.AUDITOR,
    RoleEnum.OPERATIVO,
)
ADMIN_AUDITOR = {ADMIN, AUDITOR}

# The approved matrix (D1) as HTTP behaviour, written by hand: roles allowed
# per resource for (read, create/update, delete).  Everything else is denied.
ALL = set(RoleEnum)
JSON_REGISTER = (ALL, ADMIN_AUDITOR, {ADMIN})
ALLOWED = {
    'LEADERSHIP': JSON_REGISTER,
    'OPERATIONAL_CONTROLS': JSON_REGISTER,
    'PROCESS_ENVIRONMENT': JSON_REGISTER,
    'INFRASTRUCTURE': JSON_REGISTER,
    'CUSTOMER_ORDER': JSON_REGISTER,    'RELEASE': JSON_REGISTER,
    'PRODUCTION': JSON_REGISTER,
    'DESIGN': JSON_REGISTER,
    "COMMUNICATION": JSON_REGISTER,
    "KNOWLEDGE": JSON_REGISTER,
    "MEASURING_EQUIPMENT": JSON_REGISTER,
    "NONCONFORMITIES": (ALL, ALL, {ADMIN}),
    "IMPROVEMENTS": (ALL, ALL, {ADMIN}),
    "CUSTOMER_SATISFACTION": (ALL, ALL, {ADMIN}),
    "SATISFACTION_TARGETS": (ALL, ALL, {ADMIN}),
    "CUSTOMERS": JSON_REGISTER,
    "COMPLAINTS": (ALL, ALL, {ADMIN}),
    "TRAINING": (ALL, ALL, {ADMIN}),
    "READ_CONFIRMATIONS": (ALL, ALL, {ADMIN}),
    "AWARENESS": (ALL, ALL, {ADMIN}),
    "INTERESTED_PARTIES": (ALL, ALL, {ADMIN}),
    "AUDITS": (ADMIN_AUDITOR, ADMIN_AUDITOR, {ADMIN}),
    "DOCUMENTS": (ALL, ADMIN_AUDITOR, set()),  # DC4 and DC6 of document-control
    "USERS": (ADMIN_AUDITOR, {ADMIN}, set()),  # nobody deletes; test_policy pins it
    "SETTINGS": ({ADMIN}, {ADMIN}, set()),  # D1 of company-settings
    "AUDIT_INDICATORS": JSON_REGISTER,
    "ROLES_RESPONSIBILITIES": JSON_REGISTER,
    "RISKS_OPPORTUNITIES": JSON_REGISTER,
    "TRAINING_RESOURCES": JSON_REGISTER,
    "PROCESS_OPERATIONS": JSON_REGISTER,
    "PEOPLE": JSON_REGISTER,  # decision Q1 of qms-people
    "COMPETENCE": JSON_REGISTER,
    "CORRECTIVE_ACTIONS": (ALL, ALL, {ADMIN}),
    "QUALITY_OBJECTIVES": JSON_REGISTER,  # decision QO4 of quality-objectives
    "MANAGEMENT_REVIEW": (ADMIN_AUDITOR, ADMIN_AUDITOR, {ADMIN}),  # MR5 of management-review
    "EXTERNAL_PROVIDERS": JSON_REGISTER,  # EP5 of external-providers
    "ORGANIZATION_CONTEXT": JSON_REGISTER,  # OC4 of organization-context
    "QMS_CHANGES": JSON_REGISTER,  # CP5 of change-planning
}
# Policy entries without routes. AUDIT_LOG has no adapter yet. The API_TOKENS
# matrix (issue, list, revoke any token) stays CLI-only; "Mi perfil" bypasses it
# with an ownership check, so tests/test_profile_routes.py characterizes it.
NO_ROUTES = {"AUDIT_LOG", "API_TOKENS"}


def allowed_roles(endpoint: Endpoint) -> set:
    read, write, delete = ALLOWED[endpoint.resource]
    return {"read": read, "delete": delete}.get(endpoint.action, write)


_OBSERVED: dict = {}  # (role, method, url) -> allowed; shared by two tests


class AccessCharacterizationTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = bootstrap.build_app()

    def tearDown(self) -> None:
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def _fresh(self, role: RoleEnum | None):
        """Reset the database, seed one record of everything, log in as role."""
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
            for r in RoleEnum:
                db.session.add(
                    User(
                        username=r.name.lower(),
                        email=f"{r.name.lower()}@example.com",
                        password=PASSWORD_HASH,
                        role=r,
                    )
                )
            db.session.add_all(
                [
                    NoConformidad(descripcion="NC", fecha_detectada=date(2026, 10, 5)),
                    Auditoria(
                        area_auditada="A", fecha=date(2026, 10, 5), auditor="x",
                        resultado="r",
                    ),
                    Auditoria(
                        area_auditada="B", fecha=date(2026, 10, 6), auditor="y",
                        resultado="r",
                    ),
                    ProgramaAuditoria(anio=2026, objetivos="O", alcance="A"),
                    Document(title="T", code="DOC-1", category=DocumentCategory.OTRO),
                    Document(title="T2", code="DOC-2", category=DocumentCategory.OTRO),
                    Mejora(descripcion="NC", fecha_identificacion=date(2026, 10, 5)),
                    SatisfaccionCliente(
                        **survey_values("C"), fecha_encuesta=date(2026, 10, 5), puntuacion=5
                    ),
                    MetaSatisfaccion(periodo_desde=date(2026, 1, 1), periodo_hasta=date(2026, 12, 31),
                        indicador=IndicadorSatisfaccion.media_encuestas, valor_objetivo=8,
                        sentido=SentidoMetaSatisfaccion.minimo),
                    Capacitacion(tema="T", fecha=date(2026, 10, 5), personal="P"),
                    ParteInteresada(nombre="Seed"),
                    AuditoriaIndicador(area_auditoria="Seed"),
                    RolResponsabilidad(rol="Seed"),
                    RecursoCapacitacion(recurso_necesario="Seed"),
                    ProcesoOperacion(proceso="Seed"),
                    ProcesoOperacion(proceso="Environment process"),
                    RolResponsabilidad(rol="Seed 2"),  # role 1 stays deletable
                    Person(nombre="Seed"),
                    Person(nombre="Unreferenced"),
                    *(Proveedor(nombre=nombre, tipo_suministro=TipoSuministro.producto)
                      for nombre in ("Seed", "Sin evaluaciones")),
                    CuestionContexto(tipo=TipoContexto.interna,
                                     categoria=CategoriaCuestion.recursos, titulo="Seed",
                                     descripcion="d", efecto=EfectoCuestion.neutro,
                                     pertinente=True, fecha_identificacion=date(2026, 2, 1)),
                ]
            )
            db.session.flush()  # the competence rows cite role 2 and person 1
            db.session.add(Cliente(nombre="Sin referencias"))
            db.session.add(Reclamacion(cliente_id=1, fecha_recepcion=date(2026, 2, 1),
                                        descripcion="Pedido incompleto"))
            db.session.add_all(
                [
                    AwarenessSession(
                        fecha=date(2026, 10, 5), presenter_id=1, topic_a=True, evidence='Minutes',
                        attendees=[AwarenessAttendee(
                            persona_id=1, result='comprende', method='pregunta')]),
                    ConfirmacionLectura(persona_id=1, tipo=TipoConfirmacion.objetivos,
                                        fecha_confirmacion=date(2020, 1, 1)),
                    HallazgoAuditoria(
                        auditoria_id=2, tipo=TipoHallazgo.observacion, descripcion="Seed"
                    ),
                    EvaluacionProveedor(
                        proveedor_id=1, fecha=date(2026, 2, 1), evaluador_id=1, calidad=4,
                        plazo=4, servicio=4, documentacion=4,
                    ),
                    CompetenceRequirement(
                        rol_id=2, tipo=CompetenceType.formacion, descripcion="Seed"
                    ),
                    CompetenceRecord(
                        persona_id=1, evidencia="Seed", fecha_obtencion=date(2026, 10, 5)
                    ),
                    AccionCorrectiva(
                        no_conformidad_id=1, descripcion="Seed", responsable_id=1,
                        fecha_prevista=date(2026, 10, 20),
                    ),
                    AlcanceSGC(version=1, estado=EstadoAlcance.vigente, declaracion="Seed",
                               aprobado_por_id=1, fecha_aprobacion=date(2026, 2, 1)),
                    AlcanceSGC(version=2, estado=EstadoAlcance.borrador, declaracion="Seed 2"),
                    DocumentRevision(
                        document_id=1, numero=1, estado=EstadoRevision.vigente,
                        content="c", effective_from=date(2026, 10, 5),
                    ),
                    DocumentRevision(
                        document_id=1, numero=2, estado=EstadoRevision.borrador,
                        content="c", change_summary="Cambio", author_id=1,
                    ),
                    DocumentRevision(
                        document_id=2, numero=1, estado=EstadoRevision.en_revision,
                        content="c", change_summary="Alta", author_id=1,
                    ),
                    *(
                        ObjetivoCalidad(
                            titulo=titulo, indicador="% a tiempo", meta=95,
                            sentido=SentidoObjetivo.mayor_igual, responsable_id=1, anio=2026,
                            fecha_inicio=date(2026, 1, 1), fecha_limite=date(2026, 12, 31),
                            frecuencia=FrecuenciaMedicion.mensual,
                        )
                        for titulo in ("Seed", "Unmeasured")
                    ),
                    *(
                        RevisionDireccion(
                            fecha=date(2026, 7, 10), periodo_desde=date(2026, 4, 1),
                            periodo_hasta=date(2026, 6, 30), **held,
                        )
                        for held in ({}, {}, dict(estado=EstadoRevisionDireccion.celebrada,
                                                  datos_entrada={}))
                    ),
                    *(
                        model(titulo=titulo, descripcion="d", origen=OrigenRiesgo.interno,
                              responsable_id=1, fecha_identificacion=date(2026, 2, 1))
                        for model in (Riesgo, Oportunidad) for titulo in ("Seed", "Sin acciones")
                    ),
                    *(
                        CambioSGC(titulo=titulo, descripcion="d", origen=OrigenCambio.otro,
                                  proposito="p", responsable_id=1,
                                  fecha_propuesta=date(2026, 2, 1))
                        for titulo in ("Seed", "Sin tareas")
                    ),
                ]
            )
            from app.models import (CommunicationPlan, CommunicationScope, CommunicationChannel,
                                    EquipoMedicion, KnowledgeItem, KnowledgeType)
            db.session.add(CommunicationPlan(
                title='Quality results', content='Explain performance', scope=CommunicationScope.ambas,
                channel=CommunicationChannel.web, owner_id=1, frequency='Every month',
                next_date=date(2026, 12, 1), audience_text='All staff'))
            from app.models import ControlOperacional
            db.session.add(ControlOperacional(proceso_id=2, descripcion='Inspection', criterio='1 mm',
                frecuencia='Every batch', registro_esperado='Report', fecha_proxima=date(2026, 12, 1)))
            from app.models import CondicionAmbiente, FactorAmbiente
            db.session.add(CondicionAmbiente(proceso_id=2, factor=FactorAmbiente.fisico,
                descripcion='Temperature', criterio='18–25 °C', frecuencia='Monthly',
                fecha_proxima=date(2026, 12, 1)))
            from app.models import ElementoInfraestructura, TipoInfraestructura
            db.session.add(ElementoInfraestructura(codigo='INF-1', nombre='Prensa',
                tipo=TipoInfraestructura.equipo_proceso, frecuencia='Cada mes',
                fecha_proxima=date(2026, 12, 1)))
            db.session.add(EquipoMedicion(codigo='EQ-1', nombre='Balanza'))
            db.session.add(KnowledgeItem(kind=KnowledgeType.conocimiento,
                                        title='Tool set-up', summary='Keep evidence', owner_id=1))
            from app.models import DesignProject, DesignStage, ProductionOrder, ProductionKind
            db.session.add(ProductionOrder(code='O-1', kind=ProductionKind.service,
                                           title='Service', process_id=1))
            db.session.add_all([
                DesignProject(title='Seed', description='Product', owner_id=1),
                DesignProject(title='Empty draft', description='Product', owner_id=1),
            ])
            db.session.flush()
            db.session.add(DesignStage(project_id=1, name='Prototype', owner_id=1, position=1))
            db.session.flush()  # the measurement cites objective 1, the action review 1
            db.session.add(
                MedicionObjetivo(objetivo_id=1, fecha=date(2026, 1, 31), valor=90)
            )
            db.session.add(
                AccionRevision(revision_id=1, tipo=TipoAccionRevision.mejora, descripcion="Seed",
                               responsable_id=1, fecha_limite=date(2026, 12, 31))
            )
            db.session.add(TareaCambio(cambio_id=1, descripcion="Seed", responsable_id=1,
                                       fecha_limite=date(2026, 12, 31)))
            db.session.add_all([
                AccionRiesgo(descripcion="Seed", responsable_id=1, fecha_limite=date(2026, 12, 31),
                             estado=EstadoAccionRiesgo.completada,
                             fecha_completada=date(2026, 2, 28), **parent)
                for parent in (dict(riesgo_id=1), dict(oportunidad_id=1))
            ])
            db.session.commit()
        client = self.app.test_client()
        if role is not None:
            with self.app.app_context():
                user_id = User.query.filter_by(username=role.name.lower()).one().id
            # Same session keys Flask-Login writes on a real login.
            with client.session_transaction() as session:
                session["_user_id"] = str(user_id)
                session_lifetime.start(session)
                session["_fresh"] = True
        return client

    def _request(self, client, endpoint: Endpoint):
        if endpoint.resource == 'LEADERSHIP':
            # Keep leadership fixtures local: existing role/person delete cases
            # retain exactly their prior relationships and deletion behaviour.
            from app.services import leadership, people, roles_responsibilities
            from app.services.actor import Actor
            with self.app.app_context():
                actor = Actor(None, 'leadership fixture', ADMIN, 'cli', reason="Motivo de prueba")
                role = roles_responsibilities.create(db.session, actor,
                    {'rol': 'Leadership fixture', 'alta_direccion': True})
                people.update(db.session, actor, 1, {'rol_ids': [role.id_rol]})
                leadership.create(db.session, actor, {
                    'date': date(2020, 1, 1), 'person_id': 1, 'subclause': '5.1.1 a',
                    'description': 'Seed leadership evidence'}, today=date(2020, 1, 2))
                db.session.commit()
        kwargs = {}
        if endpoint.as_json:
            kwargs["json"] = endpoint.body
        elif endpoint.body:
            kwargs["data"] = endpoint.body
        return client.open(endpoint.url, method=endpoint.method, **kwargs)

    @staticmethod
    def _is_denied(response) -> bool:
        """HTML refusals redirect to the dashboard; JSON bodies get a 403."""
        if response.status_code == 403:
            return "error" in response.get_json()
        return response.status_code == 302 and response.headers[
            "Location"
        ].endswith(DASHBOARD)

    def _observed_allowed(self, role, endpoint: Endpoint) -> bool:
        key = (role, endpoint.method, endpoint.url)
        if key not in _OBSERVED:
            _OBSERVED[key] = self._observe(role, endpoint)
        return _OBSERVED[key]

    def _observe(self, role, endpoint: Endpoint) -> bool:
        client = self._fresh(role)
        response = self._request(client, endpoint)
        if self._is_denied(response):
            if response.status_code == 302:
                with client.session_transaction() as session:
                    self.assertIn(
                        ("danger", "No tienes permiso para acceder a esta página."),
                        session["_flashes"],
                    )
            return False
        self.assertEqual(
            endpoint.ok_status,
            response.status_code,
            f"{role.name} {endpoint.method} {endpoint.url}",
        )
        return True

    def test_unauthenticated_requests_redirect_to_login(self) -> None:
        for endpoint in ENDPOINTS:
            with self.subTest(method=endpoint.method, url=endpoint.url):
                response = self._request(self._fresh(None), endpoint)
                self.assertEqual(302, response.status_code)
                self.assertIn("/login", response.headers["Location"])

    def test_role_outcomes_match_the_approved_matrix(self) -> None:
        for endpoint in ENDPOINTS:
            for role in RoleEnum:
                with self.subTest(
                    role=role.name, method=endpoint.method, url=endpoint.url
                ):
                    self.assertEqual(
                        role in allowed_roles(endpoint),
                        self._observed_allowed(role, endpoint),
                    )

    def test_policy_agrees_with_http(self) -> None:
        from app.services.actor import Actor
        from app.services.policy import Action, Resource, can

        for endpoint in ENDPOINTS:
            for role in RoleEnum:
                with self.subTest(
                    role=role.name, method=endpoint.method, url=endpoint.url
                ):
                    actor = Actor(
                        user_id=1, label=role.name, role=role, channel="web",
                        scopes=None,
                    )
                    self.assertEqual(
                        self._observed_allowed(role, endpoint),
                        can(
                            actor,
                            Action(endpoint.action),
                            Resource[endpoint.resource],
                        ),
                    )

    def test_the_seeded_role_1_is_deletable(self) -> None:
        """Role 2 holds the seeded competence requirement and nobody reports to role 1."""
        self._fresh(None)
        with self.app.app_context():
            requirement = CompetenceRequirement.query.one()
            self.assertEqual((2, "Seed 2"), (requirement.rol_id,
                                             db.session.get(RolResponsabilidad, 2).rol))
            self.assertEqual("Seed", db.session.get(RolResponsabilidad, 1).rol)
            self.assertEqual(0, RolResponsabilidad.query.filter_by(reporta_a_id=1).count())

    def test_every_resource_has_a_characterized_endpoint(self) -> None:
        from app.services.policy import Resource

        self.assertEqual(
            {r.name for r in Resource} - NO_ROUTES, {e.resource for e in ENDPOINTS}
        )


if __name__ == "__main__":
    unittest.main()
