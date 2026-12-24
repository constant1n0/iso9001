"""The QMS modules an agent can reach: slug, policy resource, service and fields.

One generic tool surface serves every module, so this table is what tells an
agent (through ``qms_modules``) which fields, allowed values and filters each
module has. Tests keep the declared fields in step with the services.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timezone
from enum import Enum
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.orm import object_session

from .context import current_actor
from ..audit_notifications import local_today
from ..models import (
    CATEGORIAS_POR_TIPO, CambioSGC, CanalContacto, CategoriaCuestion, CompetenceEvaluation, CompetenceType,
    ConclusionAuditoria, EstadoReclamacion, TipoConfirmacion, TipoEncuesta, IndicadorSatisfaccion, SentidoMetaSatisfaccion,
    DecisionOportunidad, DocumentCategory, EfectoCuestion, EficaciaAccion, EstadoAccionCorrectiva,
    EstadoAccionRevision, EstadoAccionRiesgo, EstadoAlcance, EstadoAuditoriaEnum, EstadoCambio,
    EstadoAccionObjetivo, EstadoCuestion, EstadoMejora, OrigenMejora, EstadoNoConformidad, EstadoObjetivo, EstadoOportunidad,
    EstadoProgramaAuditoria, EstadoProveedor, EstadoRevision, EstadoRevisionDireccion, EstadoRiesgo,
    EstadoTareaCambio, FrecuenciaMedicion, GravedadNoConformidad, NivelRiesgo, OrigenCambio,
    OrigenNoConformidad, OrigenRiesgo, PrioridadOportunidad, ResultadoEvaluacion, SentidoObjetivo,
    TipoAccionRevision, TipoContexto, TipoHallazgo, TipoProceso, TipoSuministro, TratamientoRiesgo,
    TratamientoSalidaNoConforme, TipoComprobacionEquipo, ResultadoComprobacionEquipo,
    KnowledgeType, CommunicationChannel, CommunicationScope, DesignState,
    TipoInfraestructura, TipoMantenimiento, ResultadoMantenimiento, FactorAmbiente,
    DesignInputType, DesignOutputType, DesignControlKind, DesignControlResult,
    DesignChangeState, ProductionKind, ProductionState,
    ProductionControlKind, PreservationAspect, ProductionResult, PropertyStatus, PropertyIncidentKind,
    PostDeliveryKind, PostDeliveryStatus, ReleaseStatus, CustomerOrderKind, CustomerOrderStatus,
    EstadoRecursoCapacitacion, ResultadoEvaluacionCapacitacion, TipoRecursoCapacitacion,
    MetodoVerificacionProveedor, ResultadoVerificacionProveedor,
)
from ..services import (
    audit, audit_findings, audit_indicators, audit_log, audit_programmes, audits, clientes, competence, context_issues,
    awareness, leadership, reclamaciones, read_confirmations, equipment, equipment_certificates, infrastructure, process_environment,
    operational_controls, knowledge, communication, communication_log,
    corrective_actions, document_revisions, documents, improvements, management_reviews,
    nonconformities, people, process_operations, providers, qms_changes, qms_scope,
    quality_objectives, risks, roles_responsibilities, satisfaction, stakeholders, training,
    training_resources, design, design_changes, design_controls, design_io, production,
    production_records, production_changes, production_property, production_post_delivery, product_release,
    customer_orders, satisfaction_targets, stakeholder_requirements,
)
from ..services.policy import Action, Resource, can


@dataclass(frozen=True)
class FieldDef:
    """One writable field or list filter, as described to an agent.

    ``type`` is ``string``, ``date`` (YYYY-MM-DD), ``datetime`` (ISO 8601),
    ``integer``, ``integer_list`` (a JSON array of integers), ``string_list`` (a JSON array of
    texts), ``number`` (a
    JSON number or decimal text; records return it as decimal text with the
    decimals of its column, e.g. ``"95.0000"`` or ``"12.500"``), ``boolean``, ``enum`` (one of ``allowed``) or
    ``object`` (a JSON object, shaped as ``note`` says) or ``object_list`` (a JSON array of
    objects, shaped as ``note`` says).
    ``members`` names the Python enum a filter must be turned into before the
    service sees it; without it an enum filter is passed on as the plain string.
    ``note`` is a short hint shown to the agent when the type and flags do not
    say enough.
    """

    name: str
    type: str = "string"
    required: bool = False
    allowed: tuple[str, ...] = ()
    members: type[Enum] | None = None
    note: str = ""


@dataclass(frozen=True)
class Module:
    """One register as the tools expose it.

    ``extras`` adds values that are not columns of the record (for example the
    ids of a many-to-many relation) to what the tools return. ``service`` is a
    service module, or an object with the same functions (``competence``).
    """

    slug: str
    label: str
    resource: Resource
    service: Any
    fields: tuple[FieldDef, ...]
    filters: tuple[FieldDef, ...] = ()
    extras: Callable[[Any], dict[str, Any]] | None = None
    #: A read-only module is never written through the tools: ``qms_create`` and
    #: ``qms_update`` refuse it before the service, and ``qms_modules`` reports read only.
    read_only: bool = False
    #: Appended to the refusal of a write on a read-only module: where to write instead.
    read_only_note: str = ""
    #: Turns a row into the record the tools return, instead of its plain columns.
    render: Callable[[Any], dict[str, Any]] | None = None


def _person_extras(person: Any) -> dict[str, Any]:
    actor = current_actor()
    return {"rol_ids": person.rol_ids,
            "read_status": read_confirmations.person_status(object_session(person), actor, person.id)
                if can(actor, Action.READ, Resource.READ_CONFIRMATIONS) else []}


def _readable_document_ids(session: Any, ids: list[int]) -> list[int]:
    """The cited documents the caller may read, by the rule of the web pages (drafts only
    for administrators and auditors); outside a tool call the caller is not privileged."""
    try:
        actor = current_actor()
    except ToolError:
        return [i for i in ids if document_revisions.in_force(session, i) is not None]
    if not can(actor, Action.READ, Resource.DOCUMENTS):
        return []
    readable = {document.id for document in documents.list_(session, actor)}
    return [i for i in ids if i in readable]


def _process_extras(process: Any) -> dict[str, Any]:
    """The ids of the related processes (mutual), the previous and next ones and the documents."""
    session = object_session(process)
    previous, following = process_operations.sequence_ids(session, process.id_proceso)
    cited_by = process_operations.provider_ids(session, process.id_proceso)
    return {"relacionados": process_operations.related_ids(session, process.id_proceso),
            "anteriores": previous, "siguientes": following,
            "documentos": _readable_document_ids(session, process.documento_ids),
            # Derived (D17): under provider control when a provider cites the process.
            "control_proveedor": bool(cited_by), "proveedores": cited_by}


def _role_extras(role: Any) -> dict[str, Any]:
    """The processes the role is responsible for and its responsibilities and authorities as
    list items (the old free text stays in its own columns)."""
    return {"procesos": role.proceso_ids,
            **roles_responsibilities.items_of(object_session(role), role.id_rol)}


def _competence_record_extras(record: Any) -> dict[str, Any]:
    """The certificates of a record by name, size, type and checksum; the files are web-only
    and the stored names never leave the server."""
    return {"certificados": [
        {"id": c.id, "nombre": c.attachment_name, "tamano": c.attachment_size,
         "tipo": c.attachment_mime, "sha256": c.attachment_sha256}
        for c in record.certificados]}


def _audit_extras(found: Any) -> dict[str, Any]:
    return {"equipo_ids": found.equipo_ids, "proceso_ids": found.proceso_ids}


def _programme_extras(programme: Any) -> dict[str, Any]:
    """The processes the programme plans, by process id, shaped as ``lineas`` is written."""
    return {audit_programmes.LINES: {
        str(line.proceso_id): {"frecuencia": line.frecuencia.value, "metodo": line.metodo.value,
                               "importancia": line.importancia}
        for line in audit_programmes.lines_of(object_session(programme), programme.id)}}


def _action_extras(action: Any) -> dict[str, Any]:
    return {"estado": action.estado}  # derived, never stored


def _document_extras(document: Any) -> dict[str, Any]:
    """The revision in force, which every role reads; drafts never leave the web.

    Administrators and auditors, who read obsolete revisions, also get them with the
    end of their retention and their disposition (7.5.3).
    """
    session = object_session(document)
    revision = document_revisions.in_force(session, document.id)
    extras: dict[str, Any] = {"effective_revision": None if revision is None else {
        "id": revision.id, "numero": revision.numero, "content": revision.content,
        "effective_from": revision.effective_from, "legacy_version": revision.legacy_version,
    }}
    try:
        actor = current_actor()
    except ToolError:  # serialised outside a tool call: the caller is not privileged
        return extras
    if document_revisions.may_see_drafts(actor):
        obsolete = [r for r in document_revisions.list_(session, actor, document.id)
                    if r.estado is EstadoRevision.obsoleto]
        disposals = document_revisions.dispositions_of(session, actor, (r.id for r in obsolete))
        extras["revisiones_obsoletas"] = [{
            "id": r.id, "numero": r.numero, "obsolete_from": r.obsolete_from,
            "conservacion_hasta": document_revisions.retention_end(session, r),
            "disposicion": None if r.id not in disposals else {
                "metodo": disposals[r.id].metodo.name, "fecha": disposals[r.id].fecha,
                "persona_id": disposals[r.id].persona_id, "nota": disposals[r.id].nota},
        } for r in obsolete]
    return extras


def _objective_extras(objective: Any) -> dict[str, Any]:
    """The objective's latest value, target met, trend and next measurement (QO2, QO3)."""
    session = object_session(objective)
    today = local_today()
    actions, late = quality_objectives.action_counts(session, objective, today=today)
    extras = quality_objectives.summary(
        objective, quality_objectives.measurements_of(session, objective.id), today=today) | {
        "acciones": actions, "acciones_vencidas": late}
    try:
        readable = can(current_actor(), Action.READ, Resource.RISKS_OPPORTUNITIES)
    except ToolError:  # serialised outside a tool call: the caller is not privileged
        readable = False
    if readable:
        extras |= {"riesgos": objective.riesgo_ids, "oportunidades": objective.oportunidad_ids}
    return extras


def _objective_action_extras(action: Any) -> dict[str, Any]:
    return {"vencida": quality_objectives.is_action_overdue(action, today=local_today())}


def _measurement_extras(measurement: Any) -> dict[str, Any]:
    return {"cumple": quality_objectives.measurement_meets(object_session(measurement),
                                                           measurement)}


def _review_extras(review: Any) -> dict[str, Any]:
    """The attendees and the inputs of 9.3.2: frozen once held, live in a draft (MR2)."""
    return {"asistente_ids": review.asistente_ids,
            "preview": management_reviews.preview_of(object_session(review), review,
                                                      today=local_today())}


def _review_action_extras(action: Any) -> dict[str, Any]:
    return {"vencida": management_reviews.is_overdue(action, today=local_today())}


def _risk_extras(risk: Any) -> dict[str, Any]:
    """The levels before and after the actions and whether the review is overdue."""
    return {"nivel": risk.nivel, "nivel_residual": risk.nivel_residual,
            "revision_vencida": risks.revision_vencida(risk, today=local_today())}


def _opportunity_extras(opportunity: Any) -> dict[str, Any]:
    return {"prioridad": opportunity.prioridad,
            "revision_vencida": risks.revision_vencida(opportunity, today=local_today())}


def _risk_action_extras(action: Any) -> dict[str, Any]:
    return {"vencida": risks.is_overdue(action, today=local_today())}


def _provider_extras(provider: Any) -> dict[str, Any]:
    """The linked processes, the average score, the latest result and whether it is due."""
    session = object_session(provider)
    latest = providers.latest_evaluation(session, provider.id)
    return {"procesos": provider.proceso_ids,
            "puntuacion_media": providers.average_score(session, provider.id),
            "ultimo_resultado": None if latest is None else providers.resultado(
                providers.puntuacion(latest)),
            "evaluacion_vencida": providers.evaluacion_vencida(provider, today=local_today()),
            "historial_estados": [{
                "fecha": line.fecha, "estado_anterior": line.estado_anterior,
                "estado_nuevo": line.estado_nuevo, "persona_id": line.persona_id,
                "autor": line.autor, "motivo": line.motivo,
            } for line in providers.status_history(session, provider.id)]}


def _verification_render(verification: Any) -> dict[str, Any]:
    """A verification's columns; the nonconformity link only for callers who may read them."""
    record = audit.snapshot(verification)
    record["id"] = verification.id
    try:
        readable = can(current_actor(), Action.READ, Resource.NONCONFORMITIES)
    except ToolError:  # serialised outside a tool call: the caller is not privileged
        readable = False
    if not readable:
        record.pop("no_conformidad_id", None)
    return record


def _evaluation_extras(evaluation: Any) -> dict[str, Any]:
    score = providers.puntuacion(evaluation)
    return {"puntuacion": score, "resultado": providers.resultado(score)}


def _issue_extras(issue: Any) -> dict[str, Any]:
    """Whether the review is overdue and the ids of the risks and opportunities citing it."""
    session = object_session(issue)
    return {"revision_vencida": context_issues.revision_vencida(issue, today=local_today()),
            **context_issues.linked_ids(session, issue.id),
            "historial_pertinencia": [
                {"fecha": entry.fecha.isoformat(), "persona_id": entry.persona_id,
                 "autor": entry.autor, "pertinente_anterior": entry.pertinente_anterior,
                 "pertinente_nueva": entry.pertinente_nueva,
                 "justificacion_anterior": entry.justificacion_anterior,
                 "justificacion_nueva": entry.justificacion_nueva}
                for entry in context_issues.history_of(session, issue.id)]}


def _scope_extras(scope: Any) -> dict[str, Any]:
    """Whether each requirement of the catalogue applies to the version, and why not."""
    return {"aplicabilidad": qms_scope.applicability_of(object_session(scope), scope.id),
            "procesos": scope.proceso_ids,
            "documentos": _readable_document_ids(object_session(scope), scope.documento_ids),
            **qms_scope.lines_of(object_session(scope), scope.id)}


def _change_extras(change: Any) -> dict[str, Any]:
    """The processes, documents and roles the change affects, the revision that implements it in
    each document, the history of its planned date and whether it is past its plan."""
    session = object_session(change)
    readable = _readable_document_ids(session, change.documento_ids)
    return {"procesos": change.proceso_ids, "documentos": readable,
            "roles": change.rol_ids,
            "documentos_revisiones": {str(document): revision for document, revision
                                      in qms_changes.revisions_of(session, change.id).items()
                                      if document in readable},
            "historial_fecha_prevista": [
                {"fecha": entry.fecha, "persona_id": entry.persona_id, "autor": entry.autor,
                 "fecha_anterior": entry.fecha_anterior, "fecha_nueva": entry.fecha_nueva,
                 "motivo": entry.motivo}
                for entry in qms_changes.date_history(session, change.id)],
            "fuera_de_plazo": qms_changes.fuera_de_plazo(change, today=local_today())}


def _nonconformity_extras(nc: Any) -> dict[str, Any]:
    """The ids of the risks, opportunities and similar nonconformities it cites (10.2)."""
    return {"riesgos": nc.riesgo_ids, "oportunidades": nc.oportunidad_ids,
            "similares": nc.similar_ids}


def _change_task_extras(task: Any) -> dict[str, Any]:
    change = object_session(task).get(CambioSGC, task.cambio_id)
    return {"vencida": qms_changes.is_overdue(task, change, today=local_today())}


def _audit_entry(entry: Any) -> dict[str, Any]:
    """An audit entry as the screen shows it: keys redacted again, never the raw snapshots."""
    moment = entry.occurred_at
    if moment.tzinfo is None:  # stored in UTC; some drivers return it naive
        moment = moment.replace(tzinfo=timezone.utc)
    return {
        "id": entry.id, "occurred_at": moment.isoformat(),
        "actor_user_id": entry.actor_user_id, "actor_label": entry.actor_label,
        "channel": entry.channel, "entity_type": entry.entity_type, "entity_id": entry.entity_id,
        "action": entry.action, "motivo": entry.motivo,
        "changes": [change._asdict() for change in audit_log.changes(entry)],
    }


class _ScopeVersions:
    """The QMS scope's versions as a register: create starts a draft, update edits it.

    Approving and deleting drafts are web-only (OC4).
    """

    def get(self, session: Any, actor: Any, record_id: int) -> Any:
        return qms_scope.get(session, actor, record_id)

    def list_page(self, session: Any, actor: Any, **kwargs: Any) -> tuple[list[Any], int]:
        return qms_scope.list_page(session, actor, **kwargs)

    def create(self, session: Any, actor: Any, data: Any) -> Any:
        return qms_scope.new_draft(session, actor, data)

    def update(self, session: Any, actor: Any, record_id: int, data: Any) -> Any:
        return qms_scope.update_draft(session, actor, record_id, data)


@dataclass(frozen=True)
class _DatedWrites:
    """A register whose writes take the adapter's date (``local_today``), used like a service."""

    register: Any

    @property
    def SPEC(self) -> Any:  # noqa: N802 - named like the services' constant
        return self.register.SPEC

    def get(self, session: Any, actor: Any, record_id: int) -> Any:
        return self.register.get(session, actor, record_id)

    def list_(self, session: Any, actor: Any, **filters: Any) -> list[Any]:
        return self.register.list_(session, actor, **filters)

    def list_page(self, session: Any, actor: Any, **kwargs: Any) -> tuple[list[Any], int]:
        return self.register.list_page(session, actor, **kwargs)

    def create(self, session: Any, actor: Any, data: Any) -> Any:
        return self.register.create(session, actor, data, today=local_today())

    def update(self, session: Any, actor: Any, record_id: int, data: Any) -> Any:
        return self.register.update(session, actor, record_id, data, today=local_today())


class _DatedRegister(_DatedWrites):
    """Also passes the adapter's date to the lists, whose ``vencida`` filter needs it."""

    def list_(self, session: Any, actor: Any, **filters: Any) -> list[Any]:
        return self.register.list_(session, actor, **filters, today=local_today())

    def list_page(self, session: Any, actor: Any, **kwargs: Any) -> tuple[list[Any], int]:
        return self.register.list_page(session, actor, **kwargs, today=local_today())


class _DatedLists(_DatedRegister):
    """Passes the adapter's date to the lists only; the writes take none."""

    def create(self, session: Any, actor: Any, data: Any) -> Any:
        return self.register.create(session, actor, data)

    def update(self, session: Any, actor: Any, record_id: int, data: Any) -> Any:
        return self.register.update(session, actor, record_id, data)


def _f(name: str, type: str = "string", required: bool = False, allowed=(), members=None,
       note: str = "") -> FieldDef:
    if members is not None:
        allowed = members.__members__
    return FieldDef(name, type, required, tuple(allowed), members, note)


def _legacy_name(name: str, link: str) -> FieldDef:
    """A legacy free-text name that the person cited by ``link`` can fill."""
    return _f(name, note=(
        f"Legacy free-text name, never matched to a person. Required on create unless "
        f"«{link}» cites a person (personas); left blank, it takes that person's name."
    ))


def _register_fields(estado: type, assessment: tuple[FieldDef, ...]) -> tuple[FieldDef, ...]:
    """Fields a risk and an opportunity share, around their assessment."""
    return (
        _f("titulo", required=True), _f("descripcion", required=True),
        _f("origen", "enum", True, members=OrigenRiesgo),
        _f("parte_interesada_id", "integer", note="Interested party (partes_interesadas)."),
        _f("proceso_id", "integer", note="Process (procesos) it belongs to."),
        _f("cuestion_id", "integer", note=(
            "Context issue (cuestiones_contexto) that gives rise to it; vigente when newly "
            "linked.")),
        _f("responsable_id", "integer", True, note=(
            "Person (personas) who owns it; records migrated from the old register may "
            "have none.")),
        *assessment,
        _f("estado", "enum", members=estado, note=f"Starts {next(iter(estado)).name}."),
        _f("fecha_identificacion", "date", note="Defaults to today; never in the future."),
        _f("fecha_revision", "date", note="Next review; not before fecha_identificacion."),
        _f("notas"),
    )


def _register_filters(band: FieldDef, estado: type) -> tuple[FieldDef, ...]:
    return (
        _f("estado", "enum", members=estado), band,
        _f("responsable_id", "integer"), _f("proceso_id", "integer"),
        _f("cuestion_id", "integer"), _f("origen", "enum", members=OrigenRiesgo),
        _f("sin_valorar", "boolean", note="Not assessed yet."),
        _f("revision_vencida", "boolean", note="Open, with fecha_revision before today."),
    )


def _scale(name: str, note: str = "") -> FieldDef:
    return _f(name, "integer", note=note or "1 to 5; give both values of the pair or neither.")


def _risk_modules() -> tuple[Module, ...]:
    """Risks, opportunities and their actions (6.1), sharing ``RISKS_OPPORTUNITIES`` (RO6).

    Enums show the Spanish label; the filters take the member name. Risk records add
    ``nivel`` and ``nivel_residual`` (bajo 1-4, medio 5-9, alto 10-16, critico 20-25 from
    the product of the pair), opportunity records ``prioridad`` (baja 1-6, media 8-12,
    alta 15-25); both add ``revision_vencida``, action records ``vencida``.
    """
    residual = "Residual value after the actions, 1 to 5; needs probabilidad and impacto."
    return (
        Module("riesgos", "Risks", Resource.RISKS_OPPORTUNITIES,
               _DatedRegister(risks.risks), (
            *_register_fields(EstadoRiesgo, (
                _scale("probabilidad"), _scale("impacto"),
                _f("tratamiento", "enum", members=TratamientoRiesgo),
                _scale("probabilidad_residual", residual), _scale("impacto_residual", residual),
            )),
        ), _register_filters(_f("nivel", "enum", members=NivelRiesgo), EstadoRiesgo),
            extras=_risk_extras),
        Module("oportunidades", "Opportunities", Resource.RISKS_OPPORTUNITIES,
               _DatedRegister(risks.opportunities), (
            *_register_fields(EstadoOportunidad, (
                _scale("beneficio"), _scale("viabilidad"),
                _f("decision", "enum", members=DecisionOportunidad),
            )),
        ), _register_filters(_f("prioridad", "enum", members=PrioridadOportunidad),
                             EstadoOportunidad),
            extras=_opportunity_extras),
        Module("acciones_riesgo", "Actions on risks and opportunities",
               Resource.RISKS_OPPORTUNITIES, _DatedRegister(risks.actions), (
            _f("riesgo_id", "integer", note=(
                "Risk (riesgos) the action addresses; give it or oportunidad_id, not both. "
                "It cannot change later, and a cerrado risk takes no new actions.")),
            _f("oportunidad_id", "integer", note=(
                "Opportunity (oportunidades); an aprovechada or descartada one takes no new "
                "actions.")),
            _f("descripcion", required=True),
            _f("responsable_id", "integer", True, note="Person (personas) who owns the action."),
            _f("fecha_limite", "date", True),
            _f("estado", "enum", members=EstadoAccionRiesgo, note="Starts pendiente."),
            _f("fecha_completada", "date", note=(
                "Given exactly when estado is completada; not in the future.")),
            _f("eficacia", "enum", members=EficaciaAccion, note=(
                "Effectiveness, with fecha_evaluacion, once completada.")),
            _f("fecha_evaluacion", "date", note=(
                "Not before fecha_completada nor in the future.")),
            _f("comentario_eficacia"),
        ), (_f("riesgo_id", "integer"), _f("oportunidad_id", "integer"),
            _f("estado", "enum", members=EstadoAccionRiesgo), _f("responsable_id", "integer"),
            _f("vencida", "boolean", note="Pendiente or en_curso past fecha_limite.")),
            extras=_risk_action_extras),
    )


def _provider_modules() -> tuple[Module, ...]:
    """External providers and their evaluations (8.4), sharing ``EXTERNAL_PROVIDERS`` (EP5).

    Enums show the Spanish label; the filters take the member name. Provider records show
    ``estado`` and its decision columns, which no tool writes: approving, conditioning
    and blocking are web-only, for administrators (EP2). They add ``procesos``,
    ``puntuacion_media`` (over every evaluation), ``ultimo_resultado`` (of the latest
    evaluation), ``evaluacion_vencida`` and ``historial_estados`` (each decision on the state,
    the newest first; providers decided before the history existed have none); evaluation records add ``puntuacion`` (the
    mean of the four scores, two decimals) and ``resultado`` (apto from 3.5,
    condicionado from 2.5, no_apto below).
    """
    return (
        Module("proveedores", "External providers", Resource.EXTERNAL_PROVIDERS,
               _DatedLists(providers.providers), (
            _f("nombre", required=True, note="Unique."),
            _f("nif", note=(
                "Tax id, unique when given; stored upper case without spaces or hyphens, "
                "8 to 10 letters or digits.")),
            _f("contacto", note="Contact person."), _f("email"), _f("telefono"),
            _f("tipo_suministro", "enum", True, members=TipoSuministro),
            _f("descripcion_suministro", note="What it supplies."),
            _f("criterios_seleccion", note="Selection criteria."),
            _f("fecha_proxima_evaluacion", "date", note=(
                "Next evaluation; the evaluations' fecha_proxima moves it (see "
                "evaluaciones_proveedor), and a date edited here stays until one does.")),
            _f("notas"),
            _f("procesos", "integer_list", note=(
                "Processes (procesos) it affects; replaces them.")),
        ), (_f("nombre"), _f("estado", "enum", members=EstadoProveedor),
            _f("tipo_suministro", "enum", members=TipoSuministro),
            _f("proceso_id", "integer"),
            _f("evaluacion_vencida", "boolean", note=(
                "Not bloqueado, with fecha_proxima_evaluacion before today.")),
            _f("ultimo_resultado", "enum", members=ResultadoEvaluacion, note=(
                "Result of the latest evaluation."))),
            extras=_provider_extras),
        Module("evaluaciones_proveedor", "External provider evaluations",
               Resource.EXTERNAL_PROVIDERS, _DatedWrites(providers.evaluations), (
            _f("proveedor_id", "integer", True, note=(
                "Provider (proveedores) evaluated; it cannot change later.")),
            _f("fecha", "date", True, note="Not in the future."),
            _f("evaluador_id", "integer", True, note="Person (personas) who evaluates."),
            *(_f(score, "integer", True, note="1 to 5.")
              for score in ("calidad", "plazo", "servicio", "documentacion")),
            _f("comentario"),
            _f("fecha_proxima", "date", note=(
                "Next evaluation, after fecha. Recording the provider's latest evaluation "
                "(by fecha, then id) with it sets the provider's fecha_proxima_evaluacion; "
                "an older one recorded later does not. Afterwards the provider follows the "
                "latest evaluation that has one: an update or delete that changes that date "
                "moves it there, and it keeps its own date when none remains; a write that "
                "leaves that date alone keeps a date edited on the provider.")),
        ), (_f("proveedor_id", "integer"), _f("evaluador_id", "integer")),
            extras=_evaluation_extras),
        Module("verificaciones_proveedor", "External provider verifications",
               Resource.EXTERNAL_PROVIDERS, _DatedWrites(providers.verifications), (
            _f("proveedor_id", "integer", True, note=(
                "Provider (proveedores) whose supply was verified; it cannot change later.")),
            _f("fecha", "date", True, note="Not in the future."),
            _f("descripcion", required=True, note="What was verified."),
            _f("metodo", "enum", True, members=MetodoVerificacionProveedor),
            _f("resultado", "enum", True, members=ResultadoVerificacionProveedor),
            _f("verificador_id", "integer", True, note=(
                "Person (personas) who verified it, active when newly chosen.")),
            _f("no_conformidad_id", "integer", note=(
                "Nonconformity (no_conformidades) the verification raised. Reading and "
                "writing it needs the read grant of nonconformities.")),
            _f("comentario"),
        ), (_f("proveedor_id", "integer"), _f("verificador_id", "integer"),
            _f("resultado", "enum", members=ResultadoVerificacionProveedor)),
            render=_verification_render),
    )


def _customer_modules() -> tuple[Module, ...]:
    """Customer master data (8.2) and complaints (9.1.2).

    Records show Spanish enum labels; filters take member names. Complaint
    lifecycle columns, including estado, are read-only: all transitions are web-only.
    """
    return (
        Module("clientes", "Customers", Resource.CUSTOMERS, clientes, (
            _f("nombre", required=True, note="Unique customer name."),
            _f("nif", note="Unique when given; 8–10 letters/digits, upper case, no spaces/hyphens."),
            _f("contacto"), _f("email"), _f("telefono"), _f("notas"),
        ), (_f("nombre"),)),
        Module("reclamaciones", "Complaints", Resource.COMPLAINTS, _DatedWrites(reclamaciones), (
            _f("cliente_id", "integer", True, note="Customer (clientes)."),
            _f("fecha_recepcion", "date", note="Defaults to today; never in the future."),
            _f("descripcion", required=True),
            _f("canal", "enum", members=CanalContacto),
            _f("no_conformidad_id", "integer", note="Optional linked non-conformity."),
        ), (_f("cliente_id", "integer"), _f("estado", "enum", members=EstadoReclamacion),
            _f("canal", "enum", members=CanalContacto))),
    )


def _context_modules() -> tuple[Module, ...]:
    """Context issues (4.1) and the QMS scope (4.3), sharing ``ORGANIZATION_CONTEXT`` (OC4).

    Enums show the Spanish label; the filters take the member name. Issue records add
    ``revision_vencida`` and ``riesgos`` and ``oportunidades``, the ids of the risks
    and opportunities that cite the issue (riesgos and oportunidades, cuestion_id).
    Scope records show ``version``, ``estado`` and the approval columns, which no tool
    writes, and add ``aplicabilidad``, by requirement of the 2026 numbering (6.1.1 to
    6.1.3, 10.1 «Mejora continua»); a version stored with 2015 codes (6.1, 10.3) returns
    the codes it stored, and only 2026 codes are written. Creating starts the next
    draft; approving it and deleting it are web-only, for administrators (OC3).
    """
    external, internal = (", ".join(member.name for member in CATEGORIAS_POR_TIPO[tipo])
                          for tipo in (TipoContexto.externa, TipoContexto.interna))
    codes = ", ".join(code for code, _ in qms_scope.CATALOGUE)
    return (
        Module("cuestiones_contexto", "Context issues", Resource.ORGANIZATION_CONTEXT,
               _DatedRegister(context_issues.issues), (
            _f("tipo", "enum", True, members=TipoContexto),
            _f("categoria", "enum", True, members=CategoriaCuestion, note=(
                f"Matches tipo: externa takes {external}; interna takes {internal}.")),
            _f("titulo", required=True), _f("descripcion", required=True),
            _f("efecto", "enum", True, members=EfectoCuestion),
            _f("pertinente", "boolean", True, note="Whether the issue is relevant to the QMS."),
            _f("justificacion_pertinencia", note="Why it is or is not relevant; required "
               "when pertinente is false."),
            _f("cambio_climatico", "boolean", note="Concerns climate change; false by default."),
            _f("responsable_id", "integer", note="Person (personas) who owns the issue."),
            _f("fecha_identificacion", "date", True, note="Never in the future."),
            _f("fecha_revision", "date", note="Next review; not before fecha_identificacion."),
            _f("estado", "enum", members=EstadoCuestion, note=(
                "Starts vigente; superada when it no longer applies.")),
            _f("notas"),
        ), (_f("tipo", "enum", members=TipoContexto),
            _f("categoria", "enum", members=CategoriaCuestion),
            _f("pertinente", "boolean"), _f("cambio_climatico", "boolean"),
            _f("estado", "enum", members=EstadoCuestion), _f("responsable_id", "integer"),
            _f("revision_vencida", "boolean", note="Vigente, with fecha_revision before today.")),
            extras=_issue_extras),
        Module("alcances_sgc", "QMS scope", Resource.ORGANIZATION_CONTEXT, _ScopeVersions(), (
            _f("declaracion", note=(
                "Scope statement. Required for the first version; a new draft starts as a "
                "copy of the current version, so only the changes are needed.")),
            _f("productos_servicios", note=(
                "Products and services covered, as free text (kept for old versions); prefer "
                "lineas_productos_servicios.")),
            _f("centros", note=(
                "Sites covered, as free text (kept for old versions); prefer lineas_centros.")),
            _f("notas"),
            _f("procesos", "integer_list", note=(
                "Processes (procesos) the version covers; replaces them. Drafts only: an approved "
                "version keeps them.")),
            _f("documentos", "integer_list", note=(
                "Documents (documentos) the version cites; replaces them. Drafts only.")),
            _f("lineas_productos_servicios", "object_list", note=(
                'Products and services as lines: [{"nombre": "Latas", "descripcion": "..."}]; '
                "the name is required, the description optional and a name appears once; "
                "replaces the lines. Drafts only; a new draft copies them from the current "
                "version.")),
            _f("lineas_centros", "object_list", note=(
                'Sites as lines, like lineas_productos_servicios: [{"nombre": "Planta de '
                'Burgos"}]. Drafts only.')),
            _f("aplicabilidad", "object", note=(
                'Changes to the applicability, by requirement: {"8.3": {"aplica": false, '
                '"justificacion": "..."}}; give only the requirements and keys that change. '
                "A requirement that does not apply needs a justification. Requirements: "
                f"{codes}. A version approved with the 2015 numbering is read with the "
                "codes it stored (6.1, 10.3); only the codes above are written.")),
        ), (_f("estado", "enum", members=EstadoAlcance, note=(
            "borrador: being prepared (at most one); vigente: in force (at most one); "
            "obsoleto: replaced.")),),
            extras=_scope_extras),
    )


def _change_modules() -> tuple[Module, ...]:
    """Changes to the QMS (6.3) and their tasks, sharing ``QMS_CHANGES`` (CP5).

    Enums show the Spanish label; the filters take the member name. Change records show
    ``estado`` and the columns of each stage, which no tool writes: approving, implementing,
    reviewing the effectiveness and cancelling are web-only (CP2), and so is deleting. They
    add ``procesos``, ``documentos`` and ``fuera_de_plazo``; task records add ``vencida``.
    """
    link = "{record}; only with origen {origin}.".format
    consideration = "{what} (6.3 {letter}); needed to approve the change.".format
    return (
        Module("cambios_sgc", "Changes to the QMS", Resource.QMS_CHANGES,
               _DatedRegister(qms_changes.changes), (
            _f("titulo", required=True, note=(
                "With descripcion, origen and its link, proposito, fecha_propuesta and the four "
                "considerations, fixed once the change is aprobado; nothing changes once it is "
                "implantado, eficacia_revisada or cancelado.")),
            _f("descripcion", required=True),
            _f("origen", "enum", True, members=OrigenCambio, note=(
                "What gives rise to the change; only the link of this origin may be given. "
                "Clear the link before changing the origin.")),
            _f("accion_revision_id", "integer", note=link(
                record="Management review action (acciones_revision) of tipo cambio_sgc",
                origin="revision_direccion")),
            _f("no_conformidad_id", "integer", note=link(
                record="Non-conformity (no_conformidades)", origin="no_conformidad")),
            _f("auditoria_id", "integer", note=link(record="Audit (auditorias)",
                                                    origin="auditoria")),
            _f("riesgo_id", "integer", note=link(record="Risk (riesgos)", origin="riesgo")),
            _f("oportunidad_id", "integer", note=link(record="Opportunity (oportunidades)",
                                                      origin="oportunidad")),
            _f("cuestion_id", "integer", note=link(
                record="Context issue (cuestiones_contexto), vigente when newly linked",
                origin="cuestion_contexto")),
            _f("proposito", required=True, note="Purpose of the change (6.3 a)."),
            _f("consecuencias", note=consideration(what="Its potential consequences",
                                                   letter="a")),
            _f("integridad", note=consideration(what="How the integrity of the QMS is kept",
                                                letter="b")),
            _f("recursos", note=consideration(what="Resources available", letter="c")),
            _f("responsabilidades", note=consideration(
                what="Responsibilities and authorities", letter="d")),
            _f("comunicacion", note="To whom and how the change is communicated."),
            _f("responsable_id", "integer", True, note=(
                "Person (personas) who owns the change; never its effectiveness reviewer.")),
            _f("fecha_propuesta", "date", True, note="Never in the future."),
            _f("fecha_prevista", "date", note=(
                "Planned implementation; not before fecha_propuesta. Needed to approve. Each "
                "change of it is kept in historial_fecha_prevista.")),
            _f("motivo_fecha_prevista", note=(
                "Why fecha_prevista changes; only together with a new fecha_prevista, and "
                "required once the change is aprobado. Not stored on the change itself.")),
            _f("procesos", "integer_list", note="Processes (procesos) it affects; replaces them."),
            _f("documentos", "integer_list", note=(
                "Documents (documentos) it affects, withdrawn ones too; replaces them.")),
            _f("roles", "integer_list", note=(
                "Roles (roles_responsabilidades) it affects; replaces them. Editable in the "
                "same states as procesos and documentos.")),
        ), (_f("estado", "enum", members=EstadoCambio, note=(
                "Starts propuesto. Approving (aprobado) and cancelling (cancelado) are done on "
                "the web by administrators; recording the implementation (implantado) and the "
                "effectiveness review (eficacia_revisada), on the web by administrators and "
                "auditors.")),
            _f("origen", "enum", members=OrigenCambio), _f("responsable_id", "integer"),
            _f("proceso_id", "integer"), _f("documento_id", "integer"),
            _f("fuera_de_plazo", "boolean", note="Aprobado, with fecha_prevista before today."),
            _f("texto", note="Text in titulo or descripcion, any case.")),
            extras=_change_extras),
        Module("tareas_cambio", "Tasks of changes to the QMS", Resource.QMS_CHANGES,
               _DatedRegister(qms_changes.tasks), (
            _f("cambio_id", "integer", True, note=(
                "Change (cambios_sgc) the task carries out; it cannot change later. Tasks are "
                "created, changed and deleted only while the change is propuesto or "
                "aprobado.")),
            _f("descripcion", required=True),
            _f("responsable_id", "integer", True, note="Person (personas) who owns the task."),
            _f("fecha_limite", "date", True),
            _f("estado", "enum", members=EstadoTareaCambio, note=(
                "Starts pendiente. Implementing the change needs every task completada or "
                "cancelada, one of them completada.")),
            _f("fecha_completada", "date", note=(
                "Given exactly when estado is completada; not in the future.")),
            _f("resultado"),
        ), (_f("cambio_id", "integer"), _f("estado", "enum", members=EstadoTareaCambio),
            _f("responsable_id", "integer"),
            _f("vencida", "boolean", note=(
                "Pendiente or en_curso past fecha_limite, in a propuesto or aprobado change."))),
            extras=_change_task_extras),
    )


# ``responsable_id``, ``auditor_id`` and ``persona_id`` are ids of ``personas``
# records (an existing person, active when newly chosen; ``null`` clears the
# link). The free-text ``responsable``, ``auditor`` and ``personal`` stay as
# legacy names and are never matched to a person. ``auditor`` and ``personal``
# are not flagged required: the services require them only when no person is
# cited (``people.fill_name``), and their note says so.
def _equipment_extras(item):
    session = object_session(item)
    check = equipment.latest(session, item.id)
    return {
        'estado': equipment.status_from_check(item, check, today=local_today()),
        'fecha_proxima': None if check is None or check.fecha_proxima is None
                          else check.fecha_proxima.isoformat(),
    }


def _communication_extras(item: Any) -> dict[str, Any]:
    """Expose audience sets and overdue state without recording an occurrence."""
    occurrence = communication_log.latest(object_session(item), item.id)
    return {'overdue': communication.is_overdue(item, today=local_today()),
            'latest_date': None if occurrence is None else occurrence.date,
            **communication.link_ids(item)}


def _knowledge_extras(item: Any) -> dict[str, Any]:
    """Expose the review state derived on the adapter's local day."""
    return {'overdue': knowledge.is_overdue(item, today=local_today()),
            **knowledge.link_ids(item)}


def _control_plan_extras(row: Any) -> dict[str, Any]:
    """Computed resolution, never a writable completion/approval flag."""
    return {'resolved': design_controls.is_resolved(object_session(row), row)}


_DESIGN_MODULES = (
    # Lifecycle columns are read-only. Planning, starting, cancelling and all
    # deletion stay on the web. Approval/completion never enter the MCP surface.
    Module('design_projects', 'Design projects (8.3)', Resource.DESIGN,
           design.projects, (
        _f('title', required=True), _f('description', required=True),
        _f('owner_id', 'integer', True, note='Person (personas), active when newly chosen.'),
        _f('customer_id', 'integer', note='Optional customer (clientes); null clears it.'),
        _f('process_ids', 'integer_list', note='Processes (procesos); replaces the set.'),
        _f('stakeholder_ids', 'integer_list', note=(
            'Interested parties (partes_interesadas) that take part in the project (8.3.2); '
            'optional, replaces the set, [] clears it. Editable while the project is open '
            '(borrador, planificado, en_curso); a completed or cancelled project keeps them.')),
        _f('stakeholder_participation', note=(
            'Optional text on how the cited parties take part; one text per project; '
            'null clears it.')),
        _f('planned_start', 'date'), _f('planned_end', 'date', note='Not before planned_start.'),
        _f('starter_stages', 'boolean', note='Create only: offer seven editable initial stages.'),
    ), (_f('state', 'enum', members=DesignState, note=(
            'Starts borrador. Transitions and independent approval/completion web-only.')),
        _f('owner_id', 'integer'), _f('customer_id', 'integer')),
        extras=lambda row: {'process_ids': row.process_ids,
                            'stakeholder_ids': row.stakeholder_ids}),
    Module('design_stages', 'Design project stages (8.3.2)', Resource.DESIGN,
           _DatedWrites(design.stages), (
        _f('project_id', 'integer', True, note='Design project; cannot change later.'),
        _f('name', required=True), _f('owner_id', 'integer', True),
        _f('planned_date', 'date'), _f('position', 'integer', note='1-based; defaults to append.'),
        _f('done', 'boolean'), _f('done_date', 'date', note=(
            'Required exactly when done, never future. Done stages are read-only. '
            'Cancelled and completed projects take no stage writes.')),
    ), (_f('project_id', 'integer'),)),
    *(Module(slug, label, Resource.DESIGN, register, (
        _f('project_id', 'integer', True, note=(
            'Design project; cannot change later. Cancelled/completed projects are read-only. '
            'Approved output versions are immutable; approval/versioning is web-only.')),
        _f('kind', 'enum', True, members=members),
        _f('text', required=True),
        *((_f('acceptance_criteria', required=True),) if output else ()),
        _f('revision_id', 'integer', note=(
            'Exact controlled-document revision, readable and aprobado/vigente when newly '
            'linked. Existing obsolete citations are retained; null clears it. '
            'Reads expose only this id, never revision metadata.')),
    ), (_f('project_id', 'integer'), _f('kind', 'enum', members=members)),
        extras=(lambda row: {
            'version': row.version, 'lineage_id': row.lineage_id,
            'approval_state': row.approval_state, 'approved_at': row.approved_at,
            'approved_by_id': row.approved_by_id}) if output else None)
      for slug, label, register, members, output in (
          ('design_inputs', 'Design inputs (8.3.3)', design_io.inputs, DesignInputType, False),
          ('design_outputs', 'Design outputs (8.3.5)', design_io.outputs, DesignOutputType, True),
      )),
)

_DESIGN_CONTROL_MODULES = (
    Module('design_changes', 'Proposed design changes (8.3.6)', Resource.DESIGN,
           design_changes.changes, (
        _f('project_id', 'integer', True, note='Immutable parent; completed/cancelled read-only.'),
        _f('reason', required=True), _f('impact', required=True),
        _f('actions', required=True),
        _f('review', note='May be pending on proposal; required before web authorization.'),
        _f('output_ids', 'integer_list', True, note=(
            'At least one approved current output version of the same project. '
            'Create/read only through MCP; no updates, authorize, reject, apply or delete.')),
    ), (_f('project_id', 'integer'), _f('state', 'enum', members=DesignChangeState)),
        extras=lambda row: {'output_ids': row.output_ids,
                            'applied': design_changes.is_applied(object_session(row), row.id)}),
    Module('design_planned_controls', 'Planned design controls (8.3.2/8.3.4)',
           Resource.DESIGN, design_controls.plans, (
        _f('project_id', 'integer', True, note='Design project; cannot change later.'),
        _f('kind', 'enum', True, members=DesignControlKind),
        _f('description', required=True, note='Purpose of the control.'),
        _f('responsible_id', 'integer', True, note='Person, active when newly selected.'),
        _f('stage_id', 'integer', note='Optional stage of the same project.'),
        _f('planned_date', 'date'),
        _f('withdrawn', 'boolean', note=(
            'Withdraw instead of deleting; requires nonblank withdrawal_reason. '
            'Resolved plans are read-only. Plans editable in borrador/planificado/en_curso.')),
        _f('withdrawal_reason', note='Justify an omitted control; only with withdrawn=true.'),
    ), (_f('project_id', 'integer'), _f('kind', 'enum', members=DesignControlKind)),
        extras=_control_plan_extras),
    Module('design_control_records', 'Immutable design control evidence (8.3.4)',
           Resource.DESIGN, _DatedWrites(design_controls.records), (
        _f('project_id', 'integer', True, note='Only planificado or en_curso projects.'),
        _f('kind', 'enum', True, members=DesignControlKind),
        _f('date', 'date', True, note='Never future; repeats and earlier dates allowed.'),
        _f('responsible_id', 'integer', True, note='Person, active when selected.'),
        _f('result', 'enum', True, members=DesignControlResult),
        _f('evidence', required=True, note=(
            'Text/reference, not an upload. Immutable: update and delete refused. '
            'Any linked conforming/conforming_with_observations record resolves its plan.')),
        _f('actions', note='Required unless result=conforming.'),
        _f('stage_id', 'integer', note='Optional stage of the same project.'),
        _f('planned_control_id', 'integer', note='Optional plan of the same project and kind.'),
    ), (_f('project_id', 'integer'), _f('kind', 'enum', members=DesignControlKind),
        _f('result', 'enum', members=DesignControlResult))),
)

_PRODUCTION_RECORD_MODULES = (
    *(Module(slug, label, Resource.PRODUCTION, _DatedWrites(register), (
        _f('order_id', 'integer', True, note=(
            'Immutable evidence; no update/delete. In-progress orders only; preservation '
            'also allows finished orders. Cancelled orders are read-only.')),
        _f(selector, 'enum', True, members=members),
        _f('date', 'date', True, note='Never future; backdates/repeats allowed.'),
        _f('responsible_id', 'integer', True, note='Active person when selected.'),
        _f('description', required=True),
        _f('result', 'enum', True, members=ProductionResult),
        _f('nonconformity_id', 'integer', note='Existing NC, never created implicitly.'),
        *((_f('evidence', required=True, note='Text/reference, not an upload.'),
           _f('equipment_id', 'integer', note='Suitable on record date; current retirement flag.'),
           _f('actions', note='Nonconforming requires NC or nonblank actions.')) if control else ()),
    ), (_f('order_id', 'integer'), _f(selector, 'enum', members=members),
        _f('result', 'enum', members=ProductionResult)))
      for slug, label, register, selector, members, control in (
        ('production_control_records', 'Execution/control evidence (8.5.1)',
         production_records.controls, 'kind', ProductionControlKind, True),
        ('production_preservation_records', 'Preservation evidence (8.5.4)',
         production_records.preservation, 'aspect', PreservationAspect, False))),
)

_PRODUCTION_CHANGE_MODULES = (
    Module('production_changes', 'Proposed production changes (8.5.6)', Resource.PRODUCTION,
        production_changes.changes, (
            _f('reason', required=True), _f('description', required=True),
            _f('actions', required=True), _f('review', note='Required before web authorization.'),
            _f('design_change_id', 'integer', note='Authorized design change; null clears.'),
            _f('qms_change_id', 'integer', note='QMS change in any state; null clears.'),
            _f('order_ids', 'integer_list', True, note=(
                'Nonempty replacement set, no cancelled orders; finished allowed. '
                'MCP reads every change, creates and updates proposals only, never decides or deletes. '
                'No order gating or release authority.')),
        ), (_f('state', 'enum', members=DesignChangeState), _f('order_id', 'integer')),
        extras=lambda row: {'order_ids': row.order_ids}),
)

_PRODUCTION_MODULES = (
    Module('production_orders', 'Production/service orders (8.5.1/8.5.2)', Resource.PRODUCTION,
           production.orders, (
        _f('code', required=True, note='Unique user-entered identifier, up to 50 characters.'),
        _f('kind', 'enum', True, members=ProductionKind), _f('title', required=True),
        _f('process_id', 'integer', True), _f('customer_id', 'integer'),
        _f('design_output_id', 'integer', note='Exact approved design output version, retained.'),
        _f('customer_order_id', 'integer', note='Optional accepted customer order; same customer if specified. Retained after status changes; null clears.'),
        _f('lot', note='Optional lot/reference, no serial number assumption.'),
        _f('owner_id', 'integer', note='Active person when newly selected; retained otherwise.'),
        _f('planned_start', 'date'), _f('planned_end', 'date', note='Not before planned_start.'),
        _f('revision_ids', 'integer_list', note='Replace exact readable approved/published revisions; retained links survive obsolescence. Reads expose ids only.'),
        _f('equipment_ids', 'integer_list', note='Replace equipment set; new links must be suitable (apto).'),
        _f('person_ids', 'integer_list', note='Replace assigned people; new links must be active.'),
    ), (_f('state', 'enum', members=ProductionState, note='Web-only transitions. Finished is work finished, NOT released. Terminal orders are read-only.'),
        _f('kind', 'enum', members=ProductionKind), _f('process_id', 'integer'),
        _f('customer_id', 'integer'), _f('lot')), extras=production.link_ids),
)

_CUSTOMER_ORDER_MODULES = (
    Module('customer_orders', 'Customer orders and contracts (8.2)', Resource.CUSTOMER_ORDER,
        _DatedWrites(customer_orders.orders), (
            _f('code', required=True, note='Unique, up to 50 characters.'),
            _f('customer_id', 'integer', True),
            _f('kind', 'enum', True, members=CustomerOrderKind),
            _f('customer_reference'), _f('received_date', 'date', True, note='Never future.'),
            *(_f(k, required=k == 'requirements', note='Latest unreviewed revision only.')
              for k in customer_orders.CONTENT),
            *(_f(k, 'integer_list', note='Replacement evidence set; editable unless cancelled. Complaints must belong to the same customer.')
              for k in customer_orders.LINKS),
        ), (_f('status', 'enum', members=CustomerOrderStatus),
            _f('kind', 'enum', members=CustomerOrderKind), _f('customer_id', 'integer')),
        extras=lambda row: {'status': row.status, **customer_orders.link_ids(row)}),
    Module('customer_order_revisions', 'Numbered customer requirements (8.2.4)', Resource.CUSTOMER_ORDER,
        customer_orders.revisions, (
            _f('order_id', 'integer', True, note='Immutable parent; previous revision must be reviewed. Never review/cancel/delete via MCP.'),
            *(_f(k, required=k == 'requirements', note='Reason and recipients required after revision 1. Only latest unreviewed editable; reads include immutable review checks, result, reviewer and date.')
              for k in customer_orders.CONTENT),
        ), (_f('order_id', 'integer'),)),
)

_MODULES = (
    Module('infraestructura', 'Infrastructure (7.1.3)', Resource.INFRASTRUCTURE,
           infrastructure.items, (
        _f('codigo', required=True), _f('nombre', required=True),
        _f('tipo', 'enum', True, members=TipoInfraestructura),
        _f('responsable_id', 'integer', note='Active person when newly selected; historical links retained.'),
        _f('ubicacion'), _f('frecuencia', required=True, note='Free text; no date calculation.'),
        _f('fecha_proxima', 'date', True), _f('retirado', 'boolean'),
        _f('procesos', 'integer_list', note='Supported processes; replaces the set, [] clears it.'),
    ), (_f('codigo'), _f('tipo', 'enum', members=TipoInfraestructura),
        _f('retirado', 'boolean'), _f('proceso_id', 'integer')),
        extras=lambda row: {'procesos': row.proceso_ids,
                            'vencido': infrastructure.is_overdue(row, today=local_today())}),
    Module('mantenimientos_infraestructura', 'Immutable maintenance history (7.1.3)',
           Resource.INFRASTRUCTURE, _DatedWrites(infrastructure.maintenance), (
        _f('elemento_id', 'integer', True, note='Unretired infrastructure element.'),
        _f('fecha', 'date', True, note='Never future or before the latest entry; same-day entries allowed.'),
        _f('tipo', 'enum', True, members=TipoMantenimiento),
        _f('resultado', 'enum', True, members=ResultadoMantenimiento),
        _f('realizado_por', required=True),
        _f('evidencia', required=True, note='Text/reference, not an upload. Immutable; updates refused.'),
        _f('acciones', note='Required for no_conforme, even when citing an NC.'),
        _f('no_conformidad_id', 'integer', note='Optional existing NC, chosen manually; nothing created automatically.'),
        _f('fecha_proxima', 'date', True, note='Explicit new date after fecha; atomically updates the element.'),
    ), (_f('elemento_id', 'integer'), _f('resultado', 'enum', members=ResultadoMantenimiento))),
    Module('equipos_medicion', 'Measuring equipment', Resource.MEASURING_EQUIPMENT,
           equipment.equipment, (
        _f('codigo', required=True), _f('nombre', required=True), _f('numero_serie'),
        _f('ubicacion'), _f('uso_previsto'),
        _f('identificacion_estado', note='How the calibration status is identified (label, where). Optional.'),
        _f('medidas_proteccion', note='Protection against adjustment, damage or deterioration (storage, handling, seals). Optional.'),
        _f('responsable_id', 'integer'),
        _f('retirado', 'boolean'),
    ), (_f('codigo'), _f('retirado', 'boolean')), extras=_equipment_extras),
    Module('comprobaciones_equipo', 'Calibrations and verifications', Resource.MEASURING_EQUIPMENT,
           _DatedWrites(equipment.checks), (
        _f('equipo_id', 'integer', True), _f('fecha', 'date', True, note='Not future; not before the latest check.'),
        _f('tipo', 'enum', True, members=TipoComprobacionEquipo),
        _f('resultado', 'enum', True, members=ResultadoComprobacionEquipo),
        _f('realizado_por', required=True),
        _f('referencia', required=True, note='Traceable standard/reference or documented basis.'),
        _f('patron_id', 'integer', note='Optional other equipment, not retired; latest check on or before fecha must be apto. Immutable citation; null or omitted means none.'),
        _f('certificado', note='Certificate reference, not a file upload. After no_apto, replaying any earlier identical apto check is refused; record new evidence with another reference or certificate.'),
        _f('fecha_proxima', 'date', note='Required after fecha for apto; must be null for no_apto.'),
        _f('evaluacion_impacto', note='Required for no_apto: validity of previous measurements.'),
        _f('acciones', note='Required for no_apto: actions on affected measurements/outputs. Immutable record; updates are refused.'),
        _f('etiqueta_actualizada', 'boolean', True, note='Whether the status label was updated. Required on create; older checks show null.'),
        _f('proteccion_intacta', 'boolean', True, note='Whether the protection was intact. Required on create; older checks show null.'),
        _f('observacion_proteccion', note='Required when either answer is false. Does not change the result, next date or citation.'),
    ), (_f('equipo_id', 'integer'), _f('patron_id', 'integer'),
        _f('resultado', 'enum', members=ResultadoComprobacionEquipo)),
        extras=lambda row: {'certificate': equipment_certificates.metadata(row)}),

    # ``estado`` is not writable: a record starts "abierta" and only the service's
    # explicit transitions move it (records show the Spanish label, filters take
    # the member name, as for ``origen`` and ``gravedad``). A closed or cancelled
    # record refuses updates; closing is web-only.
    Module("no_conformidades", "Non-conformities", Resource.NONCONFORMITIES, nonconformities, (
        _f("descripcion", required=True), _f("fecha_detectada", "date", True),
        _f("origen", "enum", members=OrigenNoConformidad),
        _f("gravedad", "enum", members=GravedadNoConformidad),
        _legacy_name("responsable", "responsable_id"), _f("responsable_id", "integer"),
        _f("contencion"), _f("causa_raiz"),
        # ``accion_correctiva`` (legacy free text) is returned in records but not writable.
        _f("producto_servicio", note="Product or service affected (8.7); up to 200 characters."),
        _f("lote", note="Lot or batch affected; up to 100 characters."),
        _f("cantidad", "number", note=(
            "Quantity affected, greater than zero, up to three decimals (e.g. \"12.5\").")),
        _f("proceso_id", "integer", note="Process (procesos) the nonconformity concerns"),
        _f("tratamiento", "enum", members=TratamientoSalidaNoConforme, note=(
            "concesion requires authority and date; other or null treatments forbid both.")),
        _f("concesion_autorizada_por_id", "integer", note=(
            "Person (personas) who authorizes the concession")),
        _f("fecha_concesion", "date"), _f("justificacion_concesion"),
        _f("proveedor_id", "integer", note=(
            "External provider (proveedores) that caused it; only with origen proveedor. "
            "Clear it before changing the origin.")),
        _f("riesgos", "integer_list", note=(
            "Risks (riesgos) updated because of it (10.2); optional, replaces the set, [] "
            "clears it. Like the other fields, refused once it is closed or cancelled.")),
        _f("oportunidades", "integer_list", note=(
            "Opportunities (oportunidades) updated because of it; optional, replaces the "
            "set, [] clears it.")),
        _f("similares", "integer_list", note=(
            "Other non-conformities (no_conformidades) similar to it; optional, replaces the "
            "set, [] clears it; never itself. A non-conformity cited as similar cannot be "
            "deleted.")),
    ), (_f("descripcion"), _f("estado", "enum", members=EstadoNoConformidad),
        _f("fecha_detectada", "date"), _f("origen", "enum", members=OrigenNoConformidad),
        _f("gravedad", "enum", members=GravedadNoConformidad),
        _f("proveedor_id", "integer"),
        _f("producto_lote", note="Text contained in the product or service, or in the lot.")),
        extras=_nonconformity_extras),
    # ``auditor_id`` is the lead auditor. No auditor (lead or team) may be the
    # audited-area owner, and the date must fall in the programme's year.
    Module("auditorias", "Audits", Resource.AUDITS, _DatedWrites(audits), (
        _f("area_auditada", required=True), _f("fecha", "date", True),
        _legacy_name("auditor", "auditor_id"), _f("auditor_id", "integer"),
        _f("resultado", required=True),  # the legacy ``accion_correctiva`` is not writable
        _f("estado", "enum", members=EstadoAuditoriaEnum),
        _f("programa_id", "integer", note=(
            "Audit programme (programas_auditoria); the audit date must fall in its year.")),
        _f("objetivos", note="What this audit is meant to establish (9.2.2)."),
        _f("alcance"), _f("criterios", note="E.g. «ISO 9001:2026, procedimientos internos»."),
        _f("responsable_area_id", "integer", note=(
            "Person (personas) who owns the audited area; never the lead auditor or a "
            "team member.")),
        _f("equipo_ids", "integer_list", note="People (personas) in the audit team; replaces it."),
        _f("proceso_ids", "integer_list", note=(
            "Processes (procesos) the audit covers; optional, replaces the set, [] clears it. "
            "A cited process cannot be deleted.")),
        _f("conclusion", "enum", members=ConclusionAuditoria, note=(
            "Conclusion of the report (9.2.2 e). With fecha_informe and informado_a_id it is "
            "required to set estado COMPLETADA; an audit completed before the report existed "
            "keeps saving without them.")),
        _f("fecha_informe", "date", note=(
            "Date of the report; never after today nor before the audit date.")),
        _f("informado_a_id", "integer", note=(
            "Person (personas) the results were reported to.")),
    ), (_f("area"), _f("auditor"), _f("estado", "enum", members=EstadoAuditoriaEnum),
        _f("fecha_inicio", "date"), _f("fecha_fin", "date"), _f("programa_id", "integer")),
        extras=_audit_extras),
    # Shares the ``AUDITS`` grant (AP7). Records show ``estado`` (Spanish label;
    # the filter takes the member name) and the approval columns, which no tool
    # writes: approving is web-only, for administrators. An approved programme's
    # year never changes.
    Module("programas_auditoria", "Audit programmes", Resource.AUDITS, audit_programmes, (
        _f("anio", "integer", True, note="Year of the programme (2000-2100), one per year."),
        _f("objetivos", required=True), _f("alcance", required=True),
        _f("lineas", "object", note=(
            "Processes the programme plans (9.2.2 a), by process id: "
            '{"3": {"frecuencia": "anual", "metodo": "mixta", "importancia": "..."}}. '
            "Replaces the set: a process left out is removed, one given is added or changed "
            "(a new one needs the three keys; a listed one may give only those that change). "
            "frecuencia: mensual, trimestral, semestral, anual or bienal; metodo: presencial, "
            "remota, documental or mixta; importancia: why it matters, up to 1000 characters. "
            "Also editable once approved; {} clears it.")),
    ), (_f("anio", "integer"), _f("estado", "enum", members=EstadoProgramaAuditoria)),
        extras=_programme_extras),
    # Shares the ``AUDITS`` grant (AP7). A non-conformity finding (``nc_mayor``,
    # ``nc_menor``) creates its non-conformity in the same write (AP5); records show
    # its id as ``no_conformidad_id``, which no tool writes. ``tipo`` shows the
    # Spanish label; the filter takes the member name.
    Module("hallazgos_auditoria", "Audit findings", Resource.AUDITS, audit_findings, (
        _f("auditoria_id", "integer", True, note=(
            "Audit (auditorias) the finding belongs to; it cannot change later and a "
            "cancelled audit takes no findings.")),
        _f("tipo", "enum", True, members=TipoHallazgo, note=(
            "nc_mayor and nc_menor create a non-conformity (no_conformidades) with that "
            "severity, returned as no_conformidad_id; changing the type never deletes it.")),
        _f("descripcion", required=True),
        _f("clausula", note="ISO 9001 clause: dotted numbers from 4 to 10, e.g. «8.5.1»."),
        _f("evidencia"),
    ), (_f("auditoria_id", "integer"), _f("tipo", "enum", members=TipoHallazgo))),
    # Read-only here (DC-1 of ``document-control``): every role reads the documents
    # it may see with their revision in force, and the policy refuses ``qms_create``
    # and ``qms_update`` on the mcp channel, so no field is writable. The filters
    # run in ``documents.list_page`` (DC-4).
    Module("documentos", "Documents", Resource.DOCUMENTS, documents, (), (
        _f("category", "enum", members=DocumentCategory),
        _f("owner_id", "integer", note="Person (personas) who owns the document."),
        _f("status", "enum", allowed=documents.STATUSES, note=(
            "vigente: in force; sin_publicar: in use with no revision in force; "
            "de_baja: withdrawn.")),
        _f("origen_externo", "boolean", note="true: documents of external origin; false: internal."),
    ), extras=_document_extras),
    # The audit log is read only through MCP: it lists and gets through the screen's
    # service, which owns the filters, the token-row rule and the display-time scrub.
    Module("registro_auditoria", "Audit log", Resource.AUDIT_LOG, audit_log, (), (
        _f("entity_type", note="Register (table name) the entry belongs to."),
        _f("entity_id", "integer"),
        _f("actor_user_id", "integer", note="User who made the change."),
        _f("action", "enum", allowed=("create", "update", "delete")),
        _f("date_from", "date", note="First day, inclusive (UTC)."),
        _f("date_to", "date", note="Last day, inclusive (UTC)."),
    ), read_only=True, render=_audit_entry),
    # ``evaluacion_final`` (legacy free text) is returned in records but not writable.
    Module("capacitaciones", "Training", Resource.TRAINING, _DatedWrites(training), (
        _f("tema", required=True), _f("fecha", "date", True),
        _legacy_name("personal", "persona_id"),
        _f("duracion_horas", "integer"), _f("persona_id", "integer"),
        _f("evaluacion_resultado", "enum", members=ResultadoEvaluacionCapacitacion,
           note="Final evaluation; pendiente unless given. Anything else needs a date and an "
                "evaluator."),
        _f("fecha_evaluacion", "date", note=(
            "Date of the final evaluation; never after today nor before the training.")),
        _f("evaluador_id", "integer", note="Person (personas) who evaluated; active when chosen."),
        _f("evaluacion_comentario"),
    ), (_f("tema"), _f("fecha", "date"), _f("personal"))),
    Module('metas_satisfaccion', 'Customer satisfaction targets', Resource.SATISFACTION_TARGETS,
           satisfaction_targets, (
        _f('periodo_desde', 'date', True),
        _f('periodo_hasta', 'date', True, note='Inclusive; not before periodo_desde.'),
        _f('indicador', 'enum', True, members=IndicadorSatisfaccion),
        _f('valor_objetivo', 'number', True, note=(
            'Survey mean: 1–10; complaint count: nonnegative integer; response days: nonnegative.')),
        _f('sentido', 'enum', True, members=SentidoMetaSatisfaccion,
           note='minimo: real >= target; maximo: real <= target; equality meets both.'),
        _f('responsable_id', 'integer', note='Optional person, active when newly chosen.'),
        _f('retirada', 'boolean', note='False by default; retire instead of deleting.'),
        _f('notas'),
    ), (_f('indicador', 'enum', members=IndicadorSatisfaccion),
        _f('retirada', 'boolean'), _f('responsable_id', 'integer'))),
    *_customer_modules(),
    *_CUSTOMER_ORDER_MODULES,
    Module("satisfaccion_clientes", "Customer satisfaction", Resource.CUSTOMER_SATISFACTION,
           satisfaction, (
        _f("cliente_id", "integer", True, note="Customer (clientes)."),
        _f("tipo_encuesta", "enum", True, members=TipoEncuesta),
        _f("canal", "enum", True, members=CanalContacto),
        _f("fecha_encuesta", "date", True),
        _f("puntuacion", "integer", True), _f("comentarios"),
    ), (_f("cliente_id", "integer"), _f("puntuacion_minima", "integer"),
        _f("tipo_encuesta", "enum", members=TipoEncuesta),
        _f("canal", "enum", members=CanalContacto))),
    # Their writes take the adapter's date: a new fecha_revision is never before it (OC2).
    Module("partes_interesadas", "Interested parties", Resource.INTERESTED_PARTIES,
           _DatedWrites(stakeholders), (
        _f("nombre", required=True), _f("necesidades_expectativas"),
        _f("requisitos_identificados"), _f("objetivo_estrategico"),
        _f("tipo", "enum", members=TipoContexto),
        _f("pertinente", "boolean", note="Whether it is relevant; null means not evaluated."),
        _f("responsable_id", "integer", note="Person (personas) who owns the party."),
        _f("fecha_revision", "date", note="Next review; a new date is not before today."),
        _f("requisitos_climaticos", "boolean", note=(
            "Has climate-related requirements; false by default.")),
    )),
    Module("stakeholder_requirements", "Interested party requirements (4.2 c)",
           Resource.INTERESTED_PARTIES, stakeholder_requirements.items, (
        _f("stakeholder_id", "integer", True, note="Interested party (partes_interesadas)."),
        _f("requirement", required=True, note="What the party requires."),
        _f("addressed", "boolean", True, note=(
            "Whether the QMS addresses it; true or false, never undecided.")),
        _f("how_addressed", required=True, note=(
            "How the QMS addresses it (a process or an objective) or why it does not.")),
    ), (_f("stakeholder_id", "integer"), _f("addressed", "boolean"))),
    Module("mejoras", "Improvements", Resource.IMPROVEMENTS, _DatedWrites(improvements), (
        _f("descripcion", required=True),
        _f("origen", "enum", members=OrigenMejora, note="Defaults to otro."),
        _f("responsable_id", "integer", note="Active person who owns the improvement."),
        _f("fecha_identificacion", "date", required=True, note="Not after today."),
        _f("beneficio"),
        *(_f(column, "integer", note=f"Optional origin link; requires origen={origin.name}.")
          for column, (origin, _) in improvements.MEJORA_LINKS.items()),
    ), filters=(
        _f("estado", "enum", members=EstadoMejora, note=(
            "Read-only lifecycle state; transitions are web-only.")),
        _f("origen", "enum", members=OrigenMejora),
        _f("responsable_id", "integer"),
    )),
    Module("roles_responsabilidades", "Roles and responsibilities",
           Resource.ROLES_RESPONSIBILITIES, roles_responsibilities, (
        _f("rol", required=True), _f("compromiso_calidad", "boolean"),
        _f("alta_direccion", "boolean", note="Top-management role; defaults to false."),
        _f("descripcion_politica_calidad"),
        # ``responsabilidades`` and ``autoridades`` (legacy free text) are returned in records
        # but not writable: use the item lists.
        _f("lista_responsabilidades", "string_list", note=(
            "Responsibilities as ordered items (each up to 500 characters); replaces them.")),
        _f("lista_autoridades", "string_list", note=(
            "Authorities as ordered items (each up to 500 characters); replaces them.")),
        _f("procesos", "integer_list", note=(
            "Processes (procesos) the role is responsible for; replaces them. A process a role "
            "cites cannot be deleted, nor a role that cites processes.")),
        _f("reporta_a_id", "integer", note=(
            "Role (roles_responsabilidades) it reports to; never itself nor a role that "
            "reports to it, directly or not. A role others report to cannot be deleted.")),
    ), extras=_role_extras),
    Module("recursos_capacitacion", "Training resources", Resource.TRAINING_RESOURCES,
           training_resources, (
        _f("recurso_necesario", required=True), _f("capacitacion_personal", "boolean"),
        _f("descripcion_documentacion"),
        _f("tipo", "enum", members=TipoRecursoCapacitacion, note="Kind of resource; optional."),
        _f("responsable_id", "integer", note="Person (personas) who owns it; active when chosen."),
        _f("estado", "enum", members=EstadoRecursoCapacitacion, note="activo unless given."),
    ), (_f("tipo", "enum", members=TipoRecursoCapacitacion),
        _f("estado", "enum", members=EstadoRecursoCapacitacion))),
    # ``control_proveedor`` is no longer written (D17): records show it derived, true when a
    # provider cites the process, with those providers' ids in ``proveedores``.
    # Records add ``relacionados``; ``tipo`` shows the Spanish label, the filter takes the
    # member name.
    Module("procesos", "Process operations", Resource.PROCESS_OPERATIONS,
           process_operations, (
        _f("proceso", required=True), _f("tipo", "enum", members=TipoProceso),
        _f("responsable_id", "integer", note="Person (personas) who owns the process."),
        _f("entradas"), _f("salidas"), _f("recursos"),
        _f("criterio_calidad", note="Operating criteria (8.1)."),
        _f("criterios_aceptacion", note="Acceptance criteria of its outputs."),
        _f("no_conformidad"),
        _f("relacionados", "integer_list", note=(
            "Processes (procesos) it interacts with; replaces them. The relation is mutual: "
            "each related process lists this one too.")),
        _f("anteriores", "integer_list", note=(
            "Processes (procesos) that deliver their outputs to this one; replaces them. "
            "Directed, unlike relacionados; never the process itself.")),
        _f("siguientes", "integer_list", note=(
            "Processes (procesos) this one delivers its outputs to; replaces them. Never the "
            "process itself.")),
        _f("documentos", "integer_list", note=(
            "Documents (documentos) the process cites as documented information; replaces "
            "them.")),
    ), (_f("tipo", "enum", members=TipoProceso), _f("responsable_id", "integer")),
        extras=_process_extras),
    Module('controles_operacionales', 'Operational control plans (8.1)',
           Resource.OPERATIONAL_CONTROLS, _DatedLists(operational_controls.items), (
        _f('proceso_id', 'integer', True, note='Exactly one existing process (procesos); its criteria remain read-only references.'),
        _f('descripcion', required=True, note='What is controlled.'),
        _f('criterio', required=True, note='Acceptance criterion of this control.'),
        _f('frecuencia', required=True, note='Free text; no date calculation.'),
        _f('responsable_id', 'integer', note='Active person when newly selected; historical links retained.'),
        _f('registro_esperado', required=True, note='Expected record, free text.'),
        _f('fecha_proxima', 'date', True), _f('retirado', 'boolean', note='Retire once history exists.'),
    ), (_f('proceso_id', 'integer'), _f('retirado', 'boolean'),
        _f('vencida', 'boolean', note='Unretired, next date strictly before today.')),
        extras=lambda row: {'vencida': operational_controls.is_overdue(row, today=local_today())}),
    Module('ejecuciones_control', 'Immutable operational control executions (8.1)',
           Resource.OPERATIONAL_CONTROLS, _DatedWrites(operational_controls.executions), (
        _f('control_id', 'integer', True, note='Unretired control (controles_operacionales).'),
        _f('fecha', 'date', True, note='Never future or before latest execution; same-day allowed.'),
        _f('resultado', 'enum', True, members=ResultadoMantenimiento),
        _f('realizado_por', required=True),
        _f('evidencia', required=True, note='Text/reference, not an upload. Immutable; no edit/delete.'),
        _f('acciones', note='Required for no_conforme.'),
        _f('no_conformidad_id', 'integer', note='Optional manually chosen existing NC; never auto-created.'),
        _f('fecha_proxima', 'date', True, note='Explicit date after fecha; atomically updates and audits control.'),
    ), (_f('control_id', 'integer'), _f('resultado', 'enum', members=ResultadoMantenimiento))),
    Module('condiciones_ambiente', 'Process environment conditions (7.1.4)',
           Resource.PROCESS_ENVIRONMENT, _DatedLists(process_environment.items), (
        _f('proceso_id', 'integer', True, note='Exactly one existing process (procesos).'),
        _f('factor', 'enum', True, members=FactorAmbiente),
        _f('descripcion', required=True), _f('criterio', required=True, note='Acceptance criterion.'),
        _f('frecuencia', required=True, note='Free text; no date calculation.'),
        _f('responsable_id', 'integer', note='Active person when newly selected; historical links retained.'),
        _f('fecha_proxima', 'date', True), _f('retirado', 'boolean', note='Retire once history exists.'),
    ), (_f('proceso_id', 'integer'), _f('factor', 'enum', members=FactorAmbiente),
        _f('retirado', 'boolean'), _f('vencida', 'boolean', note='Unretired, next date strictly before today.')),
        extras=lambda row: {'vencida': process_environment.is_overdue(row, today=local_today())}),
    Module('comprobaciones_ambiente', 'Immutable environment checks (7.1.4)',
           Resource.PROCESS_ENVIRONMENT, _DatedWrites(process_environment.checks), (
        _f('condicion_id', 'integer', True, note='Unretired condition (condiciones_ambiente).'),
        _f('fecha', 'date', True, note='Never future or before latest check; same-day allowed.'),
        _f('resultado', 'enum', True, members=ResultadoMantenimiento),
        _f('realizado_por', required=True),
        _f('evidencia', required=True, note='Text/reference, not an upload. Immutable; no edit/delete.'),
        _f('acciones', note='Required for no_conforme; no NC citation.'),
        _f('fecha_proxima', 'date', True, note='Explicit date after fecha; atomically updates and audits condition.'),
    ), (_f('condicion_id', 'integer'), _f('resultado', 'enum', members=ResultadoMantenimiento))),
    # Legacy free text kept as history (D19): readable, never written; new indicators are
    # quality objectives (``objetivos_calidad``) with their measurements.
    Module("indicadores_auditoria",
           "Audit indicators (legacy, read only: register new indicators as quality objectives, "
           "objetivos_calidad)", Resource.AUDIT_INDICATORS, audit_indicators, (),
           read_only=True,
           read_only_note="Los indicadores nuevos se registran como objetivos de calidad."),
    # ``rol_ids`` replaces the roles held; ``user_id`` links at most one user account.
    Module("personas", "People", Resource.PEOPLE, people, (
        _f("nombre", required=True), _f("email"), _f("user_id", "integer"),
        _f("activo", "boolean"), _f("notas"), _f("rol_ids", "integer_list"),
    ), (_f("nombre"), _f("rol_id", "integer"), _f("activo", "boolean")),
        extras=_person_extras),
    Module('communication', 'Communication plan', Resource.COMMUNICATION,
           _DatedLists(communication.items), (
        _f('title', required=True), _f('content', required=True),
        _f('scope', 'enum', True, members=CommunicationScope),
        _f('channel', 'enum', True, members=CommunicationChannel),
        _f('channel_detail'),
        _f('audience_text', note='At least one linked audience or nonblank description is required.'),
        _f('owner_id', 'integer', True, note='Person (personas), active when newly chosen.'),
        _f('frequency', required=True, note='Frequency or trigger, free text.'),
        _f('next_date', 'date', True, note='Valid through that day; never automatically recalculated.'),
        _f('retired', 'boolean', note='Retire unused plans; they remain readable.'),
        _f('contingency', 'boolean', note='Marks a contingency plan (8.2.1 e); false by default.'),
        _f('stakeholder_ids', 'integer_list', note='Interested parties (partes_interesadas); replaces the set.'),
        _f('customer_ids', 'integer_list', note='Customers (clientes); replaces the set.'),
        _f('provider_ids', 'integer_list', note='Providers (proveedores); replaces the set. New links cannot be blocked.'),
        _f('person_ids', 'integer_list', note='People (personas); replaces the set. New links require active people; existing inactive links remain.'),
    ), (_f('scope', 'enum', members=CommunicationScope),
        _f('channel', 'enum', members=CommunicationChannel),
        _f('overdue', 'boolean', note='Unretired with next_date strictly before today.'),
        _f('contingency', 'boolean', note='True lists contingency plans only; false lists the others.'),
        _f('retired', 'boolean', note='Defaults to false; true lists retired plans only.')),
        extras=_communication_extras),
    Module('communication_log', 'Immutable communication evidence', Resource.COMMUNICATION,
           _DatedWrites(communication_log.items), (
        _f('plan_id', 'integer', True, note='Communication plan (communication), not retired.'),
        _f('date', 'date', True, note='Not future or before the latest occurrence; same-day allowed.'),
        _f('communicator_id', 'integer', True, note='Actual communicator (personas), active when selected.'),
        _f('channel', 'enum', True, members=CommunicationChannel),
        _f('channel_detail'), _f('audience_text'), _f('summary'),
        _f('policy_revision_id', 'integer', note=(
            'Optional exact POLITICA_CALIDAD revision; effective_from <= date < obsolete_from '
            '(if obsolete). Pending revisions and unknown effective dates are refused. Creation only.')),
        _f('stakeholder_ids', 'integer_list', note=(
            'Actual interested party recipients (partes_interesadas), chosen at creation only; '
            'independent of planned recipients.')),
        _f('evidence', required=True, note='Minutes, email reference or attendance list; not a file upload.'),
        _f('next_date', 'date', True, note=(
            'New plan next date, strictly after date; updated and audited in the same transaction. '
            'Never calculated. Immutable evidence: updates and deletion are refused.')),
    ), (_f('plan_id', 'integer'), _f('communicator_id', 'integer'),
        _f('date_from', 'date'), _f('date_to', 'date')),
        extras=lambda row: {'stakeholder_ids': row.stakeholder_ids}),
    Module('knowledge', 'Organizational knowledge and lessons', Resource.KNOWLEDGE,
           _DatedLists(knowledge.items), (
        _f('kind', 'enum', True, members=KnowledgeType),
        _f('title', required=True), _f('summary', required=True),
        _f('source', note='Free-text origin or source.'),
        _f('owner_id', 'integer', True, note='Person (personas), active when newly chosen.'),
        _f('next_review_date', 'date'),
        _f('retired', 'boolean', note='Retire unused knowledge instead of deleting it.'),
        _f('process_ids', 'integer_list', note='Affected processes (procesos); replaces the set.'),
        _f('document_ids', 'integer_list', note=(
            'Controlled documents (documentos); replaces the set. New links require in-use '
            'documents; previously linked withdrawn documents are retained.')),
        _f('expert_ids', 'integer_list', note=(
            'Expert people (personas), in addition to the owner; replaces the set. Newly '
            'chosen people must be active; existing inactive experts are retained.')),
        _f('training_ids', 'integer_list', note='Training (capacitaciones); replaces the set.'),
        _f('requirement_ids', 'integer_list', note=(
            'Competence requirements (competencias_requeridas); replaces the set.')),
        *(_f(key, 'integer', note=(
            'Optional typed provenance: at most one of no_conformidad_id, hallazgo_id, '
            'mejora_id or accion_revision_id. Clear the old link with null to switch. '
            'Allowed for both kinds; manually chosen, never creates or changes a target.'))
          for key in knowledge.KNOWLEDGE_ORIGINS),
    ), (_f('kind', 'enum', members=KnowledgeType),
        _f('overdue', 'boolean', note='Unretired, with next_review_date strictly before today.'),
        _f('retired', 'boolean', note='Defaults to false; true lists retired items only.')),
        extras=_knowledge_extras),
    # Both competence registers share the ``COMPETENCE`` resource. ``rol_id`` names a
    # role, ``persona_id`` and ``evaluador_id`` people, ``requisito_id`` a required
    # competence and ``capacitacion_id`` a training. An evaluation other than
    # ``pendiente`` needs ``fecha_evaluacion`` and ``evaluador_id``.
    Module("competencias_requeridas", "Competence requirements", Resource.COMPETENCE,
           competence.requirements, (
        _f("rol_id", "integer", True), _f("tipo", "enum", True, members=CompetenceType),
        _f("descripcion", required=True), _f("criterio"),
    ), (_f("rol_id", "integer"), _f("tipo", "enum", members=CompetenceType))),
    Module("competencias_acreditadas", "Competence records", Resource.COMPETENCE,
           competence.records, (
        _f("persona_id", "integer", True), _f("requisito_id", "integer"),
        _f("evidencia", required=True), _f("capacitacion_id", "integer"),
        _f("fecha_obtencion", "date", True), _f("fecha_caducidad", "date"),
        _f("evaluacion_eficacia", "enum", members=CompetenceEvaluation),
        _f("fecha_evaluacion", "date"), _f("evaluador_id", "integer"),
    ), (_f("persona_id", "integer"), _f("requisito_id", "integer"),
        _f("evaluacion_eficacia", "enum", members=CompetenceEvaluation)),
        extras=_competence_record_extras),
    # Records add the derived ``estado`` (Spanish label; the filter takes the member
    # name) and show the verification columns, which no tool writes: verifying an
    # action's effectiveness is a separate service step (administrators and
    # auditors). Each write moves the nonconformity's state along (decision N5).
    Module("acciones_correctivas", "Corrective actions", Resource.CORRECTIVE_ACTIONS,
           corrective_actions, (
        _f("no_conformidad_id", "integer", True, note=(
            "Id of an open non-conformity (no_conformidades); it cannot change later.")),
        _f("descripcion", required=True),
        _f("responsable_id", "integer", True, note="Person (personas) who owns the action."),
        _f("fecha_prevista", "date", True),
        _f("fecha_realizada", "date", note=(
            "Set when the action is done; not before the non-conformity was detected. "
            "Verified actions are read-only.")),
    ), (_f("no_conformidad_id", "integer"), _f("responsable_id", "integer"),
        _f("estado", "enum", members=EstadoAccionCorrectiva)),
        extras=_action_extras),
    # Both share ``QUALITY_OBJECTIVES`` (QO4). Enums show the Spanish label (``sentido``
    # shows «≥» or «≤»); the filters take the member name. Numbers come back as decimal
    # text. Objective records add ``ultimo_valor``, ``ultima_fecha``, ``cumple``,
    # ``tendencia`` (sube, baja, estable), ``medicion_vencida`` and ``proxima_medicion``;
    # measurement records add ``cumple``.
    Module("objetivos_calidad", "Quality objectives", Resource.QUALITY_OBJECTIVES,
           quality_objectives.objectives, (
        _f("titulo", required=True), _f("descripcion"),
        _f("proceso_id", "integer", note="Process (procesos) the objective belongs to."),
        _f("indicador", required=True, note="What is measured, e.g. «% de pedidos a tiempo»."),
        _f("unidad", note="Unit of the indicator, e.g. «%»."),
        _f("meta", "number", True, note=(
            "Target value. With sentido, fixed once the objective has measurements.")),
        _f("sentido", "enum", True, members=SentidoObjetivo, note=(
            "mayor_igual: met when the value is at or above meta; menor_igual: at or below.")),
        _f("valor_inicial", "number", note="Baseline value."),
        _f("responsable_id", "integer", True, note="Person (personas) who owns the objective."),
        _f("anio", "integer", note="Year (2000-2100); defaults to the year of fecha_inicio."),
        _f("fecha_inicio", "date", True),
        _f("fecha_limite", "date", True, note="Deadline; not before fecha_inicio."),
        _f("frecuencia", "enum", True, members=FrecuenciaMedicion,
           note="How often it is measured; a measurement is overdue one period after the last."),
        _f("recursos", note="Resources needed."),
        _f("evaluacion", note="How the results are evaluated."),
        _f("estado", "enum", members=EstadoObjetivo,
           note="Starts activo; measurements are recorded only while activo."),
        _f("politica_revision_id", "integer", note=(
            "Revision (a published, vigente or obsolete, one of a document of category "
            "POLITICA_CALIDAD) of the quality policy the objective supports.")),
        _f("riesgos", "integer_list", note=(
            "Risks (riesgos) it addresses; replaces them. A risk an objective cites cannot be "
            "deleted.")),
        _f("oportunidades", "integer_list", note=(
            "Opportunities (oportunidades) it addresses; replaces them.")),
    ), (_f("anio", "integer"), _f("estado", "enum", members=EstadoObjetivo),
        _f("responsable_id", "integer"), _f("proceso_id", "integer")),
        extras=_objective_extras),
    Module("acciones_objetivo", "Quality objective actions", Resource.QUALITY_OBJECTIVES,
           _DatedRegister(quality_objectives.actions), (
        _f("objetivo_id", "integer", True, note=(
            "Objective (objetivos_calidad) the action belongs to; it must be activo to add "
            "actions and the action cannot move later. An objective with actions cannot be "
            "deleted.")),
        _f("descripcion", required=True, note="What will be done (6.2.2 a)."),
        _f("responsable_id", "integer", True, note="Person (personas) who owns the action."),
        _f("fecha_limite", "date", True),
        _f("estado", "enum", members=EstadoAccionObjetivo, note="Starts pendiente."),
        _f("fecha_completada", "date", note=(
            "Given exactly when estado is completada; not in the future.")),
        _f("resultado", note="Required when estado is completada."),
    ), (_f("objetivo_id", "integer"), _f("estado", "enum", members=EstadoAccionObjetivo),
        _f("responsable_id", "integer"),
        _f("vencida", "boolean", note="Pendiente or en_curso past fecha_limite.")),
        extras=_objective_action_extras),
    Module("mediciones_objetivo", "Quality objective measurements",
           Resource.QUALITY_OBJECTIVES, _DatedWrites(quality_objectives.measurements), (
        _f("objetivo_id", "integer", True, note=(
            "Objective (objetivos_calidad); it must be activo and cannot change later.")),
        _f("fecha", "date", True, note=(
            "Inside the objective's period and not in the future; one per objective and date.")),
        _f("valor", "number", True), _f("comentario"),
        _f("registrado_por_id", "integer", note="Person (personas) who recorded it."),
    ), (_f("objetivo_id", "integer"),), extras=_measurement_extras),
    # Both share ``MANAGEMENT_REVIEW`` (MR5): administrators and auditors only. ``estado``
    # shows the Spanish label and no tool writes it: holding, which freezes the inputs
    # into ``datos_entrada`` and records ``celebrada_por_id``, and closing, which records
    # ``fecha_cierre``, are web-only, for administrators (MR4). A held review takes only
    # comments and conclusions, a closed one nothing. Review records add ``asistente_ids``
    # and ``preview`` (the 9.3.2 inputs of the period: frozen once held, live in a draft);
    # action records add ``vencida``.
    Module("revisiones_direccion", "Management reviews", Resource.MANAGEMENT_REVIEW,
           management_reviews.reviews, (
        _f("fecha", "date", True, note="Meeting date."),
        _f("periodo_desde", "date", True, note="First day of the period reviewed."),
        _f("periodo_hasta", "date", True, note=(
            "Last day of the period reviewed; not before periodo_desde nor after fecha.")),
        _f("asistente_ids", "integer_list", note=(
            "People (personas) attending; replaces them. Holding needs at least one.")),
        _f("comentario_acciones_previas", note="Status of actions from previous reviews."),
        _f("comentario_contexto", note=(
            "Changes in external and internal issues, interested parties, risks and "
            "opportunities.")),
        _f("comentario_desempeno", note=(
            "Performance and effectiveness of the QMS, including external providers.")),
        _f("comentario_recursos", note="Adequacy of resources."),
        _f("comentario_riesgos", note=(
            "Effectiveness of the actions taken on risks and opportunities.")),
        _f("comentario_mejora", note="Opportunities for improvement."),
        _f("conclusiones", note=(
            "Suitability, adequacy and effectiveness of the QMS; needed to close.")),
    ), (_f("estado", "enum", members=EstadoRevisionDireccion),
        _f("anio", "integer", note="Year of the meeting date.")),
        extras=_review_extras),
    Module("acciones_revision", "Management review actions", Resource.MANAGEMENT_REVIEW,
           _DatedRegister(management_reviews.actions), (
        _f("revision_id", "integer", True, note=(
            "Review (revisiones_direccion), not closed; it cannot change later. Once the "
            "review is closed only estado, fecha_completada and resultado change.")),
        _f("tipo", "enum", True, members=TipoAccionRevision),
        _f("descripcion", required=True),
        _f("responsable_id", "integer", True, note="Person (personas) who owns the action."),
        _f("fecha_limite", "date", True),
        _f("estado", "enum", members=EstadoAccionRevision, note="Starts pendiente."),
        _f("fecha_completada", "date", note=(
            "Given exactly when estado is completada; not in the future nor before the "
            "review's date.")),
        _f("resultado"),
    ), (_f("revision_id", "integer"), _f("estado", "enum", members=EstadoAccionRevision),
        _f("responsable_id", "integer"), _f("tipo", "enum", members=TipoAccionRevision),
        _f("vencida", "boolean", note="Pendiente or en_curso past fecha_limite.")),
        extras=_review_action_extras),
    *_risk_modules(),
    *_provider_modules(),
    *_context_modules(),
    *_change_modules(),
    *_DESIGN_MODULES,
    *_DESIGN_CONTROL_MODULES,
    *_PRODUCTION_MODULES,
    *_PRODUCTION_RECORD_MODULES,
    *_PRODUCTION_CHANGE_MODULES,
    Module('product_releases', 'Product/service releases and decisions (8.6)', Resource.RELEASE,
        product_release.releases, (
            _f('order_id', 'integer', True, note='Finished order; immutable citation. At most one non-rejected release per order. Draft writes only; reads include immutable decisions and concessions. No decision or deletion through MCP.'),
            _f('notes'),
        ), (_f('status', 'enum', members=ReleaseStatus), _f('order_id', 'integer'),
            _f('customer_id', 'integer', note='Customer inherited from the order.'))),
    Module('release_verifications', 'Release verification evidence (8.6)', Resource.RELEASE,
        _DatedWrites(product_release.verifications), (
            _f('release_id', 'integer', True, note='Draft release. MCP create/read/list only; web-only edit/delete while draft.'),
            _f('person_id', 'integer', True, note='Person active when newly selected.'),
            _f('criterion', required=True), _f('evidence', required=True, note='Text/reference, not a file.'),
            _f('result', 'enum', True, members=ProductionResult),
            _f('date', 'date', True, note='Never future; no lower bound.'),
        ), (_f('release_id', 'integer'),)),
    Module('post_delivery_activities', 'Post-delivery activities (8.5.5)', Resource.PRODUCTION,
        _DatedRegister(production_post_delivery.activities), (
            _f('description', required=True, note='Obligation; pending activities only for writes. Terminal history remains readable.'),
            _f('kind', 'enum', True, members=PostDeliveryKind), _f('source'),
            _f('responsible_id', 'integer', True, note='Person, active when newly selected.'),
            _f('due_date', 'date', True), _f('customer_id', 'integer'),
            _f('complaint_id', 'integer'), _f('nonconformity_id', 'integer'),
            _f('order_ids', 'integer_list', note=(
                'Replacement set; new links non-cancelled, existing retained. '
                'No completion, cancellation or deletion through MCP. Never releases product.')),
        ), (_f('status', 'enum', members=PostDeliveryStatus),
            _f('kind', 'enum', members=PostDeliveryKind), _f('customer_id', 'integer'),
            _f('responsible_id', 'integer'), _f('overdue', 'boolean', note='Pending and due strictly before today.')),
        extras=lambda row: {'order_ids': row.order_ids,
            'overdue': production_post_delivery.is_overdue(row, today=local_today())}),
    Module('customer_property', 'Customer/provider property (8.5.3)', Resource.PRODUCTION,
        _DatedWrites(production_property.items), (
            *(_f(k, required=True) for k in ('identification', 'description', 'location', 'condition')),
            _f('reference'), _f('received_date', 'date', True, note='Never future.'),
            _f('responsible_id', 'integer', True, note='Active when newly selected.'),
            _f('customer_id', 'integer', note='Exactly one owner: customer_id or provider_id.'),
            _f('provider_id', 'integer'), _f('order_ids', 'integer_list', note=(
                'Replacement set; new links non-cancelled, existing retained. '
                'Return/disposal and deletion web-only. Terminal items read-only, incidents still allowed.')),
        ), (_f('status', 'enum', members=PropertyStatus),
            _f('owner_type', 'enum', allowed=('customer', 'provider')),
            _f('customer_id', 'integer'), _f('provider_id', 'integer')),
        extras=lambda row: {'order_ids': row.order_ids}),
    Module('property_incidents', 'Immutable notified property incidents', Resource.PRODUCTION,
        _DatedWrites(production_property.incidents), (
            _f('item_id', 'integer', True, note='Property, including terminal items. Create/read/list only.'),
            _f('date', 'date', True, note='Never future.'),
            _f('notification_date', 'date', True, note='At least date, never future.'),
            _f('kind', 'enum', True, members=PropertyIncidentKind),
            _f('description', required=True), _f('notification_means', required=True),
            _f('owner_notified', 'boolean', True, note='Must be true; notification is mandatory.'),
            _f('complaint_id', 'integer'), _f('nonconformity_id', 'integer'),
        ), (_f('item_id', 'integer'),)),
    Module('leadership_evidence', 'Immutable leadership evidence (5.1)', Resource.LEADERSHIP,
           _DatedWrites(leadership), (
        _f('date', 'date', True, note='Never future; backdates and repeats allowed.'),
        _f('person_id', 'integer', True, note='Active person holding a top-management role at recording.'),
        _f('subclause', 'enum', True, allowed=leadership.LEADERSHIP_SUBCLAUSES),
        _f('description', required=True),
        _f('reference', note='Optional document/attachment reference, not a file upload.'),
        *(_f(key, 'integer_list', note='Optional existing citation ids; create only, normalized set.')
          for key in leadership.LINKS),
    ), (_f('subclause', note='5.1.1 a–j, 5.1.1 cultura / 5.1.2 a–c; unknown values ignored.'),
        _f('person_id', 'integer', note='Unknown ids ignored.')),
        extras=leadership.details),
    Module('sensibilizacion', 'Awareness sessions (7.3)', Resource.AWARENESS, awareness, (
        _f('fecha', 'date', True),
        _f('presenter_id', 'integer', True, note='Active person when newly selected.'),
        *(_f(key, 'boolean', note=label) for key, label in awareness.TOPICS.items()),
        _f('attendee_ids', 'integer_list', True, note='Nonempty replacement set of active people; retained inactive citations allowed.'),
        _f('revision_ids', 'integer_list', note='Exact existing document revisions; replaces the set. Reads expose ids only.'),
        _f('role_ids', 'integer_list', note='Roles (roles_responsabilidades) whose responsibilities and authorities were communicated; optional, replaces the set, [] clears it. Drafts only: a closed session keeps its roles.'),
        _f('evidence', note='Text/reference, required to close on the web. No closing or deletion through MCP. Closed sessions are immutable.'),
        _f('results', 'object', note='Partial map by attendee id: {"1": {"result": "comprende", "method": "pregunta", "reinforcement_action": null}}. Result: comprende/requiere_refuerzo; method: pregunta/cuestionario/observacion. Reinforcement text required for requiere_refuerzo. Each supplied result replaces its three fields; null result/method clears it in drafts.'),
    ), (_f('state', note='borrador/cerrada; unknown values ignored.'),
        _f('presenter_id', 'integer')), extras=awareness.details),
    Module("confirmaciones_lectura", "Read confirmations", Resource.READ_CONFIRMATIONS,
           _DatedWrites(read_confirmations), (
        _f("persona_id", "integer", True, note="Existing person (personas), active when newly chosen."),
        _f("tipo", "enum", True, members=TipoConfirmacion, note=(
            "documento: insertion only, including legacy rows; no update/delete. "
            "objetivos: existing edit behavior unchanged. Annulment is administrator web-only.")),
        _f("fecha_confirmacion", "date", True, note="Not in the future."),
        _f("document_revision_id", "integer", note=(
            "Current in-force revision of an active document; required with documento, "
            "forbidden with objetivos. Non-annulled duplicates per person/revision refused.")),
        _f("notas"),
    ), (_f("persona_id", "integer"), _f("tipo", "enum", members=TipoConfirmacion),
        _f("document_revision_id", "integer")), extras=read_confirmations.details),
)

MODULES: dict[str, Module] = {module.slug: module for module in _MODULES}
