"""Load the fictional company «Talleres Ejemplo, S.L.» into an empty database.

The whole dataset, its audit log included, is fictional: it exists to show the
application in use and to take the README screenshots. Records are written
through the service layer as one of the three demo users on the ``web``
channel, so the audit log reads like a system in use. Services only flush; this
module commits once at the end, so a failure saves nothing.

Direct model writes (everything else goes through ``app/services``):

- the first administrator's ``User`` row, created the way ``flask create-admin``
  does (no service creates an account without an acting one).

No mail is sent, no Celery task is enqueued and the outgoing mail server is
left unconfigured. Past dates are passed to the services that take them; the
audit log and creation timestamps are those of the run.
"""

from __future__ import annotations

import io
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from flask import current_app
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from ..audit_notifications import local_today
from ..models import RoleEnum, User
from ..services import (
    audit_programmes,
    audits,
    awareness,
    clientes,
    communication,
    competence,
    context_issues,
    corrective_actions,
    customer_orders,
    design,
    document_files,
    document_revisions,
    documents,
    equipment,
    improvements,
    infrastructure,
    knowledge,
    leadership,
    management_reviews,
    nonconformities,
    operational_controls,
    organization_settings,
    people,
    process_environment,
    process_operations,
    product_release,
    production,
    providers,
    qms_changes,
    qms_scope,
    quality_objectives,
    read_confirmations,
    reclamaciones,
    risks,
    roles_responsibilities,
    satisfaction,
    satisfaction_targets,
    stakeholders,
    training,
    training_resources,
    users,
)
from ..services.actor import Actor
from . import dataset as data


def load(session: Session, password: str) -> None:
    """Fill an empty database with the demo data and commit it.

    The caller must have checked that no account exists and that ``password``
    is acceptable. On any failure the transaction is rolled back and the stored
    logo is removed before the error is raised again.

    Args:
        session: A session with no pending changes.
        password: The password of the three demo accounts.
    """
    storage = current_app.config["DOCUMENT_STORAGE_DIR"]
    logo = organization_settings.store_logo(
        storage, _logo(), "logo.png",
        max_bytes=current_app.config["DOCUMENT_MAX_BYTES"])
    try:
        _Seeder(session, password, local_today()).run(logo)
        session.commit()
    except BaseException:
        session.rollback()
        document_files.remove(
            organization_settings.logo_storage(storage), logo.stored_name)
        raise


def _logo() -> io.BytesIO:
    """Draw the company logo: a gear and the trade name."""
    navy, grey = (22, 64, 140, 255), (110, 122, 142, 255)
    image = Image.new("RGBA", (420, 120), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.regular_polygon((60, 60, 52), 8, fill=navy)
    draw.ellipse((38, 38, 82, 82), fill=(255, 255, 255, 255))
    draw.ellipse((50, 50, 70, 70), fill=navy)
    draw.text((132, 24), "TALLERES", fill=navy, font=ImageFont.load_default(size=40))
    draw.text((132, 70), "EJEMPLO", fill=grey, font=ImageFont.load_default(size=34))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    return buffer


class _Seeder:
    """The setup of the company, in the order a person would follow it."""

    def __init__(self, session: Session, password: str, today: date) -> None:
        self.session = session
        self.password = password
        self.today = today
        self.people: dict[str, int] = {}
        self.roles: dict[str, int] = {}
        self.processes: dict[str, int] = {}
        self.documents: dict[str, int] = {}
        self.revisions: dict[str, int] = {}
        self.customers: dict[str, int] = {}
        self.providers: dict[str, int] = {}
        self.issues: dict[str, int] = {}
        self.accounts: dict[str, User] = {}

    def run(self, logo: document_files.StoredFile) -> None:
        self._users()
        organization_settings.update_company(
            self.session, self.admin, data.COMPANY, logo=logo)
        self._people_and_processes()
        self._documents()
        self._context()
        self._resources()
        self._customers_and_providers()
        self._operation()
        self._nonconformities()
        self._planning()
        self._evaluation()
        self._management_review()

    def ago(self, days: int) -> date:
        """The date ``days`` before today (after it when negative)."""
        return self.today - timedelta(days=days)

    def new(self, service: Any, actor: Actor, values: Mapping[str, Any],
            **extra: Any) -> Any:
        """``service.create`` with the acting user."""
        return service.create(self.session, actor, values, **extra)

    # -- accounts and organization ---------------------------------------------------

    def _users(self) -> None:
        (username, role, _), *others = data.ACCOUNTS
        first = User(
            username=username,
            email=f"{username}@example.com",
            password=generate_password_hash(self.password, method=users.HASH_METHOD),
            role=RoleEnum[role],
        )
        self.session.add(first)
        self.session.flush()
        self.admin = Actor.from_user(first, "web")
        self.accounts[username] = first
        for username, role, _ in others:
            self.accounts[username] = self.new(users, self.admin, {
                "username": username, "email": f"{username}@example.com",
                "role": role, "password": self.password})
        self.auditor = Actor.from_user(self.accounts["auditor.demo"], "web")
        self.operative = Actor.from_user(self.accounts["operativo.demo"], "web")

    def _people_and_processes(self) -> None:
        for key, name, top, boss in data.ROLES:
            duties, authorities = data.ROLE_DUTIES[key]
            self.roles[key] = self.new(roles_responsibilities, self.admin, {
                "rol": name, "alta_direccion": top, "compromiso_calidad": True,
                "reporta_a_id": self.roles.get(boss),
                "lista_responsabilidades": duties,
                "lista_autoridades": authorities}).id_rol
        linked = {person: self.accounts[name].id for name, _, person in data.ACCOUNTS}
        for key, name, role_keys in data.PEOPLE:
            self.people[key] = self.new(people, self.admin, {
                "nombre": name, "email": f"{key}@example.com",
                "user_id": linked.get(key),
                "rol_ids": [self.roles[role] for role in role_keys]}).id
        involved: dict[str, list[int]] = {}
        for key, name, kind, owner, inputs, outputs, criterion, role_keys in (
                data.PROCESSES):
            self.processes[key] = self.new(process_operations, self.admin, {
                "proceso": name, "tipo": kind, "responsable_id": self.people[owner],
                "entradas": inputs, "salidas": outputs,
                "criterios_aceptacion": criterion}).id_proceso
            for role in role_keys:
                involved.setdefault(role, []).append(self.processes[key])
        for role, process_ids in involved.items():
            roles_responsibilities.update(
                self.session, self.admin, self.roles[role], {"procesos": process_ids})

    # -- documents -------------------------------------------------------------------

    def _documents(self) -> None:
        for code, title, category, review, revisions, content in data.DOCUMENTS:
            values = {
                "code": code, "title": title, "category": category,
                "owner_id": self.people["elena"], "author_id": self.people["elena"],
                "content": content, "change_summary": revisions[0][1]}
            if review is not None:
                values["next_review_date"] = self.ago(review)
            document = self.new(documents, self.auditor, values)
            self.documents[code] = document.id
            for number, (published, summary) in enumerate(revisions, start=1):
                if number > 1:
                    document_revisions.start_draft(
                        self.session, self.auditor, document.id, {
                            "author_id": self.people["elena"],
                            "change_summary": summary})
                revision = document_revisions.list_(
                    self.session, self.auditor, document.id)
                draft = max(revision, key=lambda row: row.numero)
                self._release_revision(draft.id, published)
                self.revisions[code] = draft.id

    def _release_revision(self, revision_id: int, published: int | None) -> None:
        """Submit a draft and, unless it stays in review, approve and publish it."""
        document_revisions.submit(self.session, self.auditor, revision_id)
        if published is None:
            return
        document_revisions.approve(
            self.session, self.admin, revision_id,
            approver_id=self.people["lucia"], today=self.ago(published + 2))
        document_revisions.publish(
            self.session, self.admin, revision_id, today=self.ago(published))

    # -- context, scope and leadership ------------------------------------------------

    def _context(self) -> None:
        for key, title, text, kind, category, effect in data.CONTEXT_ISSUES:
            self.issues[key] = context_issues.issues.create(
                self.session, self.admin, {
                    "tipo": kind, "categoria": category, "titulo": title,
                    "descripcion": text, "efecto": effect, "pertinente": True,
                    "responsable_id": self.people["lucia"],
                    "fecha_identificacion": self.ago(210),
                    "fecha_revision": self.ago(-150)}, today=self.today).id
        for name, needs, kind in data.STAKEHOLDERS:
            self.new(stakeholders, self.admin, {
                "nombre": name, "necesidades_expectativas": needs, "tipo": kind,
                "pertinente": True, "responsable_id": self.people["elena"],
                "fecha_revision": self.ago(-120)}, today=self.today)
        scope = qms_scope.new_draft(self.session, self.admin, {
            "declaracion": "Diseño de utillajes, mecanizado y montaje de piezas y "
                           "conjuntos metálicos.",
            "productos_servicios": "Piezas mecanizadas y conjuntos montados según "
                                   "plano del cliente.",
            "centros": "Taller de Villaejemplo.",
            "procesos": list(self.processes.values())})
        qms_scope.approve(self.session, self.admin, scope.id, today=self.ago(195))
        leadership.create(self.session, self.admin, {
            "date": self.ago(185), "person_id": self.people["lucia"],
            "subclause": "5.1.1 a",
            "description": "La gerencia presentó la política y los objetivos a toda "
                           "la plantilla y asumió los resultados del sistema.",
            "reference": "Acta de la reunión general"}, today=self.today)

    # -- support ---------------------------------------------------------------------

    def _resources(self) -> None:
        requirement_ids = []
        for role, kind, description, criterion in data.REQUIREMENTS:
            requirement_ids.append(competence.requirements.create(
                self.session, self.admin, {
                    "rol_id": self.roles[role], "tipo": kind,
                    "descripcion": description, "criterio": criterion}).id)
        for person, index, evidence, obtained, expires, result in (
                data.COMPETENCE_RECORDS):
            values = {
                "persona_id": self.people[person],
                "requisito_id": requirement_ids[index], "evidencia": evidence,
                "fecha_obtencion": self.ago(obtained),
                "fecha_caducidad": None if expires is None else self.ago(expires),
                "evaluacion_eficacia": result}
            if result != "pendiente":
                values["fecha_evaluacion"] = self.ago(max(obtained - 30, 1))
                values["evaluador_id"] = self.people["elena"]
            competence.records.create(self.session, self.admin, values)
        training.create(self.session, self.operative, {
            "tema": "Control visual y desbarbado de piezas", "fecha": self.ago(22),
            "personal": "Turnos de mecanizado", "duracion_horas": 3,
            "persona_id": self.people["marta"], "evaluacion_resultado": "eficaz",
            "fecha_evaluacion": self.ago(8), "evaluador_id": self.people["elena"]},
            today=self.today)
        self.new(training, self.operative, {
            "tema": "Uso seguro del puente grúa", "fecha": self.ago(-12),
            "personal": "Andrés Soler Pastor", "duracion_horas": 8,
            "persona_id": self.people["andres"]})
        self.new(training_resources, self.admin, {
            "recurso_necesario": "Aula de formación con banco de metrología",
            "tipo": "instalacion", "responsable_id": self.people["elena"],
            "estado": "activo"})
        self._equipment()
        awareness_row = awareness.create(self.session, self.admin, {
            "fecha": self.ago(35), "presenter_id": self.people["elena"],
            "topic_a": True, "topic_b": True, "topic_d": True,
            "evidence": "Hoja de firmas y preguntas al final de la sesión.",
            "attendee_ids": [self.people["marta"], self.people["carlos"]],
            "revision_ids": [self.revisions["POL-01"]],
            "results": {str(self.people[key]): {
                "result": "comprende", "method": "pregunta"}
                for key in ("marta", "carlos")}})
        awareness.close(self.session, self.admin, awareness_row.id)
        for person, days in (("marta", 30), ("carlos", 28)):
            read_confirmations.create(self.session, self.operative, {
                "persona_id": self.people[person], "tipo": "documento",
                "document_revision_id": self.revisions["PR-04"],
                "fecha_confirmacion": self.ago(days)}, today=self.today)
        knowledge.items.create(self.session, self.admin, {
            "kind": "leccion", "title": "El desbarbado es una operación, no un hábito",
            "summary": "Lo que no figura en la hoja de ruta acaba sin hacerse.",
            "source": "Reclamación por rebabas en bridas",
            "owner_id": self.people["diego"], "next_review_date": self.ago(-180)})
        communication.items.create(self.session, self.admin, {
            "title": "Indicadores mensuales del taller",
            "content": "Entregas a tiempo, rechazo interno y reclamaciones.",
            "scope": "interna", "channel": "tablon_intranet",
            "audience_text": "Toda la plantilla", "owner_id": self.people["elena"],
            "frequency": "Mensual", "next_date": self.ago(-10)})

    def _equipment(self) -> None:
        machine = infrastructure.items.create(self.session, self.admin, {
            "codigo": "INF-01", "nombre": "Centro de mecanizado vertical",
            "tipo": "equipo_proceso", "responsable_id": self.people["diego"],
            "ubicacion": "Nave de mecanizado", "frecuencia": "Semestral",
            "fecha_proxima": self.ago(120)})
        infrastructure.maintenance.create(self.session, self.admin, {
            "elemento_id": machine.id, "fecha": self.ago(90), "tipo": "preventivo",
            "resultado": "conforme", "realizado_por": "Servicio técnico externo",
            "evidencia": "Parte de mantenimiento firmado.",
            "fecha_proxima": self.ago(-90)}, today=self.today)
        condition = process_environment.items.create(self.session, self.admin, {
            "proceso_id": self.processes["mecanizado"], "factor": "fisico",
            "descripcion": "Temperatura de la zona de medición",
            "criterio": "Entre 18 y 24 grados", "frecuencia": "Mensual",
            "responsable_id": self.people["diego"], "fecha_proxima": self.ago(20)})
        process_environment.checks.create(self.session, self.admin, {
            "condicion_id": condition.id, "fecha": self.ago(15),
            "resultado": "conforme", "realizado_por": "Jefe de producción",
            "evidencia": "Lectura del termómetro registrada: 21 grados.",
            "fecha_proxima": self.ago(-15)}, today=self.today)
        for code, name, checked, following in (
                ("EQ-01", "Calibre digital 0-150 mm", 100, -265),
                ("EQ-02", "Micrómetro de exteriores 0-25 mm", 60, -305)):
            item = equipment.equipment.create(self.session, self.admin, {
                "codigo": code, "nombre": name, "ubicacion": "Banco de metrología",
                "responsable_id": self.people["diego"]})
            equipment.checks.create(self.session, self.admin, {
                "equipo_id": item.id, "fecha": self.ago(checked),
                "tipo": "calibracion", "resultado": "apto",
                "realizado_por": "Laboratorio externo de ejemplo",
                "referencia": "Certificado de calibración archivado",
                "fecha_proxima": self.ago(following),
                "etiqueta_actualizada": True, "proteccion_intacta": True},
                today=self.today)

    # -- customers, providers and operation -------------------------------------------

    def _customers_and_providers(self) -> None:
        for key, name in data.CUSTOMERS:
            self.customers[key] = self.new(clientes, self.admin, {
                "nombre": name, "email": f"compras.{key}@example.com"}).id
        for key, name, kind, description, scores in data.PROVIDERS:
            provider = providers.providers.create(self.session, self.admin, {
                "nombre": name, "tipo_suministro": kind,
                "descripcion_suministro": description,
                "fecha_proxima_evaluacion": self.ago(-200),
                "procesos": [self.processes["compras"]]})
            self.providers[key] = provider.id
            providers.evaluations.create(self.session, self.auditor, {
                "proveedor_id": provider.id, "fecha": self.ago(165),
                "evaluador_id": self.people["nuria"],
                **dict(zip(("calidad", "plazo", "servicio", "documentacion"), scores)),
                "fecha_proxima": self.ago(-200)}, today=self.today)
            providers.approve(
                self.session, self.admin, provider.id, today=self.ago(160))

    def _operation(self) -> None:
        control = operational_controls.items.create(self.session, self.admin, {
            "proceso_id": self.processes["mecanizado"],
            "descripcion": "Inspección de la primera pieza de cada serie",
            "criterio": "Todas las cotas del plano dentro de tolerancia",
            "frecuencia": "Cada serie", "responsable_id": self.people["diego"],
            "registro_esperado": "Hoja de autocontrol",
            "fecha_proxima": self.ago(-7)})
        operational_controls.executions.create(self.session, self.admin, {
            "control_id": control.id, "fecha": self.ago(6), "resultado": "conforme",
            "realizado_por": "Operaria de mecanizado",
            "evidencia": "Hoja de autocontrol firmada.",
            "fecha_proxima": self.ago(-7)}, today=self.today)
        order = customer_orders.orders.create(self.session, self.admin, {
            "code": "PED-001", "customer_id": self.customers["bombas"],
            "kind": "order", "customer_reference": "Pedido del cliente 118",
            "received_date": self.ago(55),
            "requirements": "200 bridas según plano, desbarbadas y con certificado "
                            "de material.",
            "delivery_requirements": "Entrega en cajas con separadores."},
            today=self.today)
        revision = customer_orders.latest(self.session, order.id)
        customer_orders.review(self.session, self.admin, revision.id, {
            **{f"check_{letter}": "conforming" for letter in "abcde"},
            "differences_resolved": True, "undocumented": False,
            "result": "accepted"}, today=self.ago(52))
        design.projects.create(self.session, self.admin, {
            "title": "Utillaje de amarre para bridas",
            "description": "Sujeción de cuatro bridas por ciclo en el centro de "
                           "mecanizado.",
            "owner_id": self.people["laura"],
            "customer_id": self.customers["bombas"],
            "planned_start": self.ago(50), "planned_end": self.ago(-20),
            "process_ids": [self.processes["tecnica"]]})
        self._production(order.id)

    def _production(self, order_id: int) -> None:
        work = production.orders.create(self.session, self.admin, {
            "code": "OF-001", "kind": "production",
            "title": "Serie de 200 bridas",
            "process_id": self.processes["mecanizado"],
            "customer_id": self.customers["bombas"],
            "customer_order_id": order_id, "owner_id": self.people["diego"],
            "lot": "L-001", "planned_start": self.ago(45),
            "planned_end": self.ago(20)})
        for state in ("in_progress", "finished"):
            production.transition(self.session, self.admin, work.id, state)
        release = product_release.releases.create(
            self.session, self.admin, {"order_id": work.id})
        product_release.verifications.create(self.session, self.admin, {
            "release_id": release.id, "person_id": self.people["elena"],
            "criterion": "Cotas y acabado según plano",
            "evidence": "Informe dimensional por muestreo, sin desviaciones.",
            "result": "conforming", "date": self.ago(20)}, today=self.today)
        product_release.authorize(
            self.session, self.admin, release.id, today=self.ago(19))

    # -- improvement -----------------------------------------------------------------

    def _nonconformities(self) -> None:
        for (key, detected, origin, severity, process, text, containment, cause,
             outcome, ended, actions) in data.NONCONFORMITIES:
            values = {
                "descripcion": text, "fecha_detectada": self.ago(detected),
                "origen": origin, "gravedad": severity,
                "proceso_id": self.processes[process],
                "responsable_id": self.people["elena"],
                "contencion": containment or "", "causa_raiz": cause or ""}
            if origin == "proveedor":
                values["proveedor_id"] = self.providers["aceros"]
            if key == data.COMPLETE_NONCONFORMITY:
                values |= {"producto_servicio": "Brida taladrada", "lote": "L-001",
                           "cantidad": 40, "tratamiento": "reproceso"}
            found = self.new(nonconformities, self.operative, values)
            for action in actions:
                self._corrective_action(found.id, *action)
            if outcome == "close":
                nonconformities.close(
                    self.session, self.auditor, found.id, today=self.ago(ended))
            elif outcome == "cancel":
                nonconformities.cancel(
                    self.session, self.auditor, found.id,
                    "Las muestras no eran de nuestra fabricación.",
                    today=self.ago(ended))

    def _corrective_action(self, nc_id: int, text: str, owner: str, planned: int,
                           done: int | None, verified: int | None) -> None:
        action = self.new(corrective_actions, self.operative, {
            "no_conformidad_id": nc_id, "descripcion": text,
            "responsable_id": self.people[owner], "fecha_prevista": self.ago(planned),
            "fecha_realizada": None if done is None else self.ago(done)})
        if verified is not None:
            corrective_actions.verify(
                self.session, self.auditor, action.id, resultado="eficaz",
                fecha=self.ago(verified), verificador_id=self.people["javier"],
                evidencia="Muestreo posterior sin repetición del defecto.")

    # -- planning --------------------------------------------------------------------

    def _planning(self) -> None:
        parents: dict[str, list[int]] = {"riesgo": [], "oportunidad": []}
        for (title, probability, impact, status, treatment, owner, process,
             issue) in data.RISKS:
            parents["riesgo"].append(risks.risks.create(
                self.session, self.auditor, {
                    "titulo": title, "descripcion": f"{title}.",
                    "origen": "externo" if issue == "plazos" else "interno",
                    "proceso_id": self.processes[process],
                    "cuestion_id": self.issues.get(issue),
                    "responsable_id": self.people[owner],
                    "probabilidad": probability, "impacto": impact,
                    "estado": status, "tratamiento": treatment,
                    "fecha_identificacion": self.ago(180),
                    "fecha_revision": self.ago(-90)}, today=self.today).id)
        for title, benefit, feasibility, status, decision, owner, process in (
                data.OPPORTUNITIES):
            parents["oportunidad"].append(risks.opportunities.create(
                self.session, self.auditor, {
                    "titulo": title, "descripcion": f"{title}.", "origen": "interno",
                    "proceso_id": self.processes[process],
                    "responsable_id": self.people[owner], "beneficio": benefit,
                    "viabilidad": feasibility, "estado": status,
                    "decision": decision, "fecha_identificacion": self.ago(170),
                    "fecha_revision": self.ago(-90)}, today=self.today).id)
        for kind, index, text, owner, deadline, status, done in data.RISK_ACTIONS:
            risks.actions.create(self.session, self.auditor, {
                f"{kind}_id": parents[kind][index], "descripcion": text,
                "responsable_id": self.people[owner],
                "fecha_limite": self.ago(deadline), "estado": status,
                "fecha_completada": None if done is None else self.ago(done)},
                today=self.today)
        self._objectives()
        self._change()

    def _objectives(self) -> None:
        for (title, indicator, unit, target, direction, owner, process,
             values) in data.OBJECTIVES:
            objective = quality_objectives.objectives.create(
                self.session, self.admin, {
                    "titulo": title, "indicador": indicator, "unidad": unit,
                    "meta": target, "sentido": direction,
                    "responsable_id": self.people[owner],
                    "proceso_id": self.processes[process],
                    "fecha_inicio": self.ago(180), "fecha_limite": self.ago(-185),
                    "frecuencia": "mensual",
                    "politica_revision_id": self.revisions["POL-01"]})
            for days, value in zip(data.MEASUREMENT_DAYS, values, strict=True):
                quality_objectives.measurements.create(
                    self.session, self.auditor, {
                        "objetivo_id": objective.id, "fecha": self.ago(days),
                        "valor": str(value),
                        "registrado_por_id": self.people["elena"]},
                    today=self.today)
            if title == "Entregar a tiempo":
                quality_objectives.actions.create(self.session, self.admin, {
                    "objetivo_id": objective.id,
                    "descripcion": "Planificar la carga de máquina cada lunes",
                    "responsable_id": self.people["diego"],
                    "fecha_limite": self.ago(-30), "estado": "en_curso"},
                    today=self.today)

    def _change(self) -> None:
        change = qms_changes.changes.create(self.session, self.admin, {
            "titulo": "Registro digital del autocontrol", "origen": "otro",
            "descripcion": "Sustituir las hojas en papel por un registro en tableta.",
            "proposito": "Disponer de los datos el mismo día.",
            "consecuencias": "Doble registro durante las primeras semanas.",
            "integridad": "El procedimiento de control se actualiza antes del cambio.",
            "recursos": "Dos tabletas y cuatro horas de formación.",
            "responsabilidades": "La responsable de calidad dirige el cambio.",
            "responsable_id": self.people["elena"],
            "fecha_propuesta": self.ago(28), "fecha_prevista": self.ago(-60),
            "procesos": [self.processes["mecanizado"]]}, today=self.today)
        qms_changes.tasks.create(self.session, self.admin, {
            "cambio_id": change.id, "descripcion": "Probar el registro en un turno",
            "responsable_id": self.people["marta"], "fecha_limite": self.ago(-25)},
            today=self.today)
        qms_changes.approve(self.session, self.admin, change.id, today=self.ago(21))

    # -- performance evaluation ------------------------------------------------------

    def _evaluation(self) -> None:
        for days, customer, score, comment in data.SURVEYS:
            self.new(satisfaction, self.operative, {
                "cliente_id": self.customers[customer], "tipo_encuesta": "periodica",
                "canal": "email", "fecha_encuesta": self.ago(days),
                "puntuacion": score, "comentarios": comment})
        self.new(satisfaction_targets, self.admin, {
            "periodo_desde": self.ago(180), "periodo_hasta": self.today,
            "indicador": "media_encuestas", "valor_objetivo": "8",
            "sentido": "minimo", "responsable_id": self.people["elena"]})
        complaint = reclamaciones.create(self.session, self.operative, {
            "cliente_id": self.customers["bombas"],
            "descripcion": "Bridas recibidas con rebabas en los taladros.",
            "canal": "email", "fecha_recepcion": self.ago(63)}, today=self.today)
        reclamaciones.respond(
            self.session, self.admin, complaint.id,
            "Reponemos la entrega en 48 horas y enviamos el análisis de causa.",
            today=self.ago(62))
        reclamaciones.close(
            self.session, self.admin, complaint.id, today=self.ago(40))
        reclamaciones.create(self.session, self.operative, {
            "cliente_id": self.customers["automatismos"],
            "descripcion": "Albarán sin el número de pedido del cliente.",
            "canal": "telefono", "fecha_recepcion": self.ago(4)}, today=self.today)
        self._audits()
        improvements.create(self.session, self.operative, {
            "descripcion": "Carro de utillajes junto a cada máquina para reducir "
                           "el tiempo de preparación.",
            "origen": "otro", "responsable_id": self.people["diego"],
            "fecha_identificacion": self.ago(18),
            "beneficio": "Preparaciones más cortas."}, today=self.today)

    def _audits(self) -> None:
        held = self.ago(75)
        programme = self.new(audit_programmes, self.auditor, {
            "anio": held.year,
            "objetivos": "Comprobar la eficacia de los procesos del SGC.",
            "alcance": "Todos los procesos incluidos en el alcance.",
            "lineas": {
                str(self.processes[key]): {
                    "frecuencia": "anual", "metodo": "presencial",
                    "importancia": importance}
                for key, importance in (("mecanizado", "Alta"), ("montaje", "Alta"),
                                        ("compras", "Media"))}})
        audit_programmes.approve(
            self.session, self.admin, programme.id,
            aprobado_por_id=self.people["lucia"], today=self.ago(100))
        audits.create(self.session, self.auditor, {
            "area_auditada": "Montaje y expedición", "fecha": held,
            "auditor_id": self.people["javier"], "programa_id": programme.id,
            "proceso_ids": [self.processes["montaje"]], "estado": "COMPLETADA",
            "criterios": "ISO 9001 y procedimientos internos.",
            "resultado": "Proceso conforme con una observación en los registros de "
                         "apriete.",
            "conclusion": "con_observaciones", "fecha_informe": self.ago(72),
            "informado_a_id": self.people["diego"]}, today=self.today)
        audits.create(self.session, self.auditor, {
            "area_auditada": "Compras y proveedores", "fecha": self.ago(-5),
            "auditor_id": self.people["javier"],
            "proceso_ids": [self.processes["compras"]],
            "resultado": "Pendiente de realizar."}, today=self.today)

    def _management_review(self) -> None:
        review = management_reviews.reviews.create(self.session, self.admin, {
            "fecha": self.ago(10), "periodo_desde": self.ago(200),
            "periodo_hasta": self.ago(10),
            "asistente_ids": [self.people[key]
                              for key in ("lucia", "elena", "diego", "javier")],
            **data.REVIEW_COMMENTS, "conclusiones": data.REVIEW_CONCLUSIONS})
        for kind, text, owner, deadline, status, done, result in data.REVIEW_ACTIONS:
            management_reviews.actions.create(self.session, self.admin, {
                "revision_id": review.id, "tipo": kind, "descripcion": text,
                "responsable_id": self.people[owner],
                "fecha_limite": self.ago(deadline), "estado": status,
                "fecha_completada": None if done is None else self.ago(done),
                "resultado": result or ""}, today=self.today)
        management_reviews.hold(
            self.session, self.admin, review.id, today=self.today)
