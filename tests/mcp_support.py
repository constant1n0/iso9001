"""Shared fixtures for the MCP adapter tests: an in-memory app and an in-memory SDK client."""

from __future__ import annotations

import unittest
from datetime import date

import test_auth_bootstrap as bootstrap
from mcp import Client
from sqlalchemy import inspect as sa_inspect

from app.extensions import db
from app.mcp_server import context
from app.mcp_server.server import build_server
from app.mcp_server.registry import MODULES
from app.models import (
    CambioSGC, CanalContacto, Cliente, EstadoNoConformidad, NoConformidad, ObjetivoCalidad, Person, Proveedor,
    TipoEncuesta,
    RevisionDireccion, Riesgo, RoleEnum, User,
)
from app.services import api_tokens
from app.services.actor import Actor

ADMIN, AUDITOR, OPERATIVO = RoleEnum.ADMINISTRADOR, RoleEnum.AUDITOR, RoleEnum.OPERATIVO


def mcp_actor(role=ADMIN, scopes=("read", "write"), user_id=7) -> Actor:
    return Actor(user_id=user_id, label=f"user{user_id}", role=role, channel="mcp",
                 scopes=None if scopes is None else frozenset(scopes))


# Minimal valid payload per module, as an agent would send it (dates as ISO text).
SEEDS = {
    'infraestructura': {'codigo': 'INF-1', 'nombre': 'Prensa', 'tipo': 'equipo_proceso',
                        'frecuencia': 'Cada mes', 'fecha_proxima': '2020-01-01'},
    'mantenimientos_infraestructura': {'elemento_id': 1, 'fecha': '2020-01-01',
        'tipo': 'preventivo', 'resultado': 'conforme', 'realizado_por': 'Ana',
        'evidencia': 'Parte M-1', 'fecha_proxima': '2099-01-01'},
    "equipos_medicion": {"codigo": "EQ-1", "nombre": "Balanza"},
    "comprobaciones_equipo": {"equipo_id": 1, "fecha": "2020-01-01",
        "tipo": "calibracion", "resultado": "apto", "realizado_por": "Lab",
        "referencia": "Patrón C-1", "fecha_proxima": "2099-01-01",
        "etiqueta_actualizada": True, "proteccion_intacta": True},
    "no_conformidades": {"descripcion": "Pieza fuera de tolerancia", "fecha_detectada": "2026-10-01"},
    "auditorias": {"area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana", "resultado": "Sin hallazgos"},
    "capacitaciones": {"tema": "Seguridad", "fecha": "2026-10-01", "personal": "Ana"},
    "clientes": {"nombre": "ACME"},
    'customer_orders': {'code': 'C-1', 'customer_id': 1, 'kind': 'order',
        'received_date': '2020-01-01', 'requirements': 'Containers'},
    'customer_order_revisions': {'order_id': 1, 'requirements': 'Changed',
        'change_reason': 'New needs', 'communicated_to': 'Customer'},
    "metas_satisfaccion": {"periodo_desde": "2026-01-01", "periodo_hasta": "2026-12-31",
                            "indicador": "media_encuestas", "valor_objetivo": 8, "sentido": "minimo"},
    "reclamaciones": {"cliente_id": 1, "descripcion": "Entrega retrasada"},
    "satisfaccion_clientes": {"cliente_id": 1, "tipo_encuesta": "otra", "canal": "otro",
                              "fecha_encuesta": "2026-10-01", "puntuacion": 8},
    "partes_interesadas": {"nombre": "Clientes"},
    "stakeholder_requirements": {"stakeholder_id": 1, "requirement": "Entregas en plazo",
                                 "addressed": True, "how_addressed": "Objetivo de entregas"},
    "mejoras": {"descripcion": "NC-1", "fecha_identificacion": "2026-10-01"},
    "roles_responsabilidades": {"rol": "Director"},
    "recursos_capacitacion": {"recurso_necesario": "Formacion"},
    "procesos": {"proceso": "Compras"},
    'controles_operacionales': {'proceso_id': 1, 'descripcion': 'Inspection', 'criterio': '1 mm',
        'frecuencia': 'Every batch', 'registro_esperado': 'Report', 'fecha_proxima': '2020-01-01'},
    'ejecuciones_control': {'control_id': 1, 'fecha': '2020-01-01', 'resultado': 'conforme',
        'realizado_por': 'Ana', 'evidencia': 'Report R-1', 'fecha_proxima': '2099-01-01'},
    'condiciones_ambiente': {'proceso_id': 1, 'factor': 'fisico', 'descripcion': 'Temperature',
        'criterio': '18–25 °C', 'frecuencia': 'Monthly', 'fecha_proxima': '2020-01-01'},
    'comprobaciones_ambiente': {'condicion_id': 1, 'fecha': '2020-01-01', 'resultado': 'conforme',
        'realizado_por': 'Ana', 'evidencia': '21 °C', 'fecha_proxima': '2099-01-01'},
    "indicadores_auditoria": {"area_auditoria": "Calidad"},
    "personas": {"nombre": "Ana Pérez"},
    "communication": {"title": "Quality results", "content": "Explain performance",
                      "scope": "ambas", "channel": "web", "owner_id": 1,
                      "frequency": "Every month", "next_date": "2026-12-01",
                      "audience_text": "All staff"},
    "communication_log": {"plan_id": 1, "date": "2020-01-02", "communicator_id": 1,
                          "channel": "reunion", "evidence": "Minutes M-1",
                          "next_date": "2020-07-19"},
    "knowledge": {"kind": "conocimiento", "title": "Tool set-up",
                  "summary": "Keep the reference sample.", "source": "Workshop", "owner_id": 1},
    # Documents are not written through MCP; ``seed`` creates them through the service,
    # citing the person above (or creating it first when seeded alone).
    "documentos": {"title": "Manual", "code": "MC-1", "category": "MANUAL_CALIDAD",
                   "owner_id": 1, "author_id": 1, "content": "Texto"},
    # Competence cites the role and the person created above: modules are seeded in
    # this order on an empty database, so both have id 1.
    "competencias_requeridas": {"rol_id": 1, "tipo": "formacion", "descripcion": "Curso de seguridad"},
    "competencias_acreditadas": {"persona_id": 1, "evidencia": "Certificado 123",
                                 "fecha_obtencion": "2026-10-01"},
    # Cites the nonconformity and the person seeded above (both id 1).
    "acciones_correctivas": {"no_conformidad_id": 1, "descripcion": "Reajustar el molde",
                             "responsable_id": 1, "fecha_prevista": "2026-10-15"},
    "programas_auditoria": {"anio": 2026, "objetivos": "Auditar todos los procesos",
                            "alcance": "Todo el SGC"},
    # Cites the audit seeded above (id 1); an observation creates no non-conformity.
    "hallazgos_auditoria": {"auditoria_id": 1, "tipo": "observacion",
                            "descripcion": "Registro de compras sin firmar"},
    # Cites the person seeded above (id 1).
    "objetivos_calidad": {"titulo": "Entregas a tiempo", "indicador": "% de pedidos a tiempo",
                          "meta": 95, "sentido": "mayor_igual", "responsable_id": 1,
                          "fecha_inicio": "2026-01-01", "fecha_limite": "2026-12-31",
                          "frecuencia": "mensual"},
    # Cites the objective above (id 1), on a past date inside its period.
    "mediciones_objetivo": {"objetivo_id": 1, "fecha": "2026-01-31", "valor": 92.5},
    # Cites the objective and the person seeded above (both id 1).
    "acciones_objetivo": {"objetivo_id": 1, "descripcion": "Contratar un repartidor",
                          "responsable_id": 1, "fecha_limite": "2026-12-31"},
    "revisiones_direccion": {"fecha": "2026-10-01", "periodo_desde": "2026-01-01",
                             "periodo_hasta": "2026-09-30"},
    # Cites the review and the person seeded above (both id 1).
    "acciones_revision": {"revision_id": 1, "tipo": "mejora",
                          "descripcion": "Automatizar el seguimiento", "responsable_id": 1,
                          "fecha_limite": "2026-12-31"},
    # Owned by the person seeded above (id 1); identified today by default.
    "riesgos": {"titulo": "Fallo de proveedor", "descripcion": "Proveedor único de acero",
                "origen": "externo", "responsable_id": 1},
    "oportunidades": {"titulo": "Nuevo mercado", "descripcion": "Sector naval",
                      "origen": "externo", "responsable_id": 1},
    # Cites the risk and the person seeded above (both id 1).
    "acciones_riesgo": {"riesgo_id": 1, "descripcion": "Homologar un segundo proveedor",
                        "responsable_id": 1, "fecha_limite": "2026-12-31"},
    "proveedores": {"nombre": "Aceros del Norte", "tipo_suministro": "producto"},
    # Identified on a past date.
    "cuestiones_contexto": {"tipo": "externa", "categoria": "legal",
                            "titulo": "Nueva normativa de envases",
                            "descripcion": "Obliga a rediseñar el embalaje",
                            "efecto": "negativo", "pertinente": True,
                            "fecha_identificacion": "2026-10-01"},
    # The first version of the scope needs its statement; later ones copy the current one.
    "alcances_sgc": {"declaracion": "Fabricación de envases metálicos"},
    # Cites the provider and the person seeded above (both id 1), on a past date.
    "verificaciones_proveedor": {"proveedor_id": 1, "fecha": "2026-10-01", "descripcion": "Lote 1",
                                 "metodo": "inspeccion", "resultado": "conforme",
                                 "verificador_id": 1},
    "evaluaciones_proveedor": {"proveedor_id": 1, "fecha": "2026-10-01", "evaluador_id": 1,
                               "calidad": 4, "plazo": 4, "servicio": 3, "documentacion": 5},
    # Owned by the person seeded above (id 1), proposed on a past date.
    "cambios_sgc": {"titulo": "Nuevo ERP", "descripcion": "Sustituir la hoja de pedidos",
                    "origen": "otro", "proposito": "Trazabilidad de los pedidos",
                    "responsable_id": 1, "fecha_propuesta": "2026-10-01"},
    # Cites the change and the person seeded above (both id 1).
    "tareas_cambio": {"cambio_id": 1, "descripcion": "Migrar los pedidos abiertos",
                      "responsable_id": 1, "fecha_limite": "2026-12-31"},
    'sensibilizacion': {'fecha': '2020-01-01', 'presenter_id': 1,
                        'topic_a': True, 'attendee_ids': [1]},
    "confirmaciones_lectura": {"persona_id": 1, "tipo": "objetivos",
                               "fecha_confirmacion": "2020-01-01"},
    # Keep citation dependencies ahead of their children in every-module loops.
    'design_projects': {'title': 'Design', 'description': 'Product', 'owner_id': 1},
    'design_stages': {'project_id': 1, 'name': 'Prototype', 'owner_id': 1},
    'design_inputs': {'project_id': 1, 'kind': 'functional_performance', 'text': 'Needs'},
    'design_outputs': {'project_id': 1, 'kind': 'specification', 'text': 'Specification',
                       'acceptance_criteria': 'Tolerance 1 mm'},
    'design_planned_controls': {'project_id': 1, 'kind': 'review',
                                'description': 'Review prototype', 'responsible_id': 1},
    'design_control_records': {'project_id': 1, 'kind': 'review', 'date': '2020-01-01',
                               'responsible_id': 1, 'result': 'conforming',
                               'evidence': 'Minutes M-1'},
    'production_orders': {'code': 'O-1', 'kind': 'production', 'title': 'Container', 'process_id': 1},
    'production_control_records': {'order_id': 1, 'kind': 'inspection', 'date': '2020-01-01',
        'responsible_id': 1, 'description': 'Check dimensions', 'result': 'conforming', 'evidence': 'R-1'},
    'production_preservation_records': {'order_id': 1, 'aspect': 'storage', 'date': '2020-01-01',
        'responsible_id': 1, 'description': 'Dry storage', 'result': 'conforming'},
    'production_changes': {'reason': 'New tolerance', 'description': 'Adjust tooling',
                           'actions': 'Recheck', 'order_ids': [1]},
    'post_delivery_activities': {'description': 'Warranty visit', 'kind': 'warranty',
        'responsible_id': 1, 'due_date': '2020-01-01'},
    'customer_property': {'customer_id': 1, 'identification': 'Gauge', 'description': 'Gauge',
        'received_date': '2020-01-01', 'responsible_id': 1, 'location': 'Store', 'condition': 'Intact'},
    'property_incidents': {'item_id': 1, 'date': '2020-01-02', 'kind': 'damage',
        'description': 'Scratch', 'owner_notified': True, 'notification_date': '2020-01-02',
        'notification_means': 'Email'},
    'product_releases': {'order_id': 1, 'notes': 'Draft'},
    'release_verifications': {'release_id': 1, 'criterion': 'Fits drawing',
        'result': 'conforming', 'evidence': 'Report R-1', 'person_id': 1, 'date': '2020-01-01'},
    'leadership_evidence': {'date': '2020-01-01', 'person_id': 1,
        'subclause': '5.1.1 a', 'description': 'Leadership minutes'},
    'design_changes': {'project_id': 1, 'reason': 'Requirement changed',
                       'impact': 'Drawing changes', 'review': 'Safety checked',
                       'actions': 'Revise drawing', 'output_ids': [1]},
}


def survey_values(name="C") -> dict:
    """Existing or core-inserted customer plus required survey classification.

    Core statements keep read/report fixtures independent of service writes and
    the audit guard. Do not autoflush unrelated pending fixture rows.
    """
    with db.session.no_autoflush:
        customer_id = db.session.scalar(db.select(Cliente.id).where(Cliente.nombre == name))
        if customer_id is None:
            customer_id = db.session.execute(Cliente.__table__.insert().values(
                nombre=name)).inserted_primary_key[0]
    return {"cliente_id": customer_id, "tipo_encuesta": TipoEncuesta.otra,
            "canal": CanalContacto.otro}


class McpDbCase(unittest.IsolatedAsyncioTestCase):
    """In-memory app plus ``call``, which talks to a fresh in-memory MCP server."""

    #: Extra ``build_app`` configuration, e.g. a file database for concurrency tests.
    app_config: dict = {}

    def setUp(self) -> None:
        self.app = bootstrap.build_app(**self.app_config)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    async def call(self, actor: Actor | None, name: str, arguments: dict | None = None):
        # The actor is set before the client starts so the server tasks inherit it.
        token = context.set_actor(actor) if actor is not None else None
        try:
            async with Client(build_server(self.app)) as client:
                return await client.call_tool(name, arguments or {})
        finally:
            if token is not None:
                context.reset_actor(token)

    async def list_tools(self):
        async with Client(build_server(self.app)) as client:
            return (await client.list_tools()).tools

    def seed(self, slug: str, **overrides) -> int:
        """Create a record through its service (as an administrator) and return its id."""
        module = MODULES[slug]
        if slug == 'leadership_evidence':
            self.prepare_leadership()
        if slug in ('condiciones_ambiente', 'controles_operacionales'):
            from app.models import ProcesoOperacion
            if db.session.get(ProcesoOperacion, 1) is None:
                self.seed('procesos')
        if slug == 'stakeholder_requirements':
            from app.models import ParteInteresada
            if db.session.get(ParteInteresada, 1) is None:
                self.seed('partes_interesadas')
        if slug == 'ejecuciones_control':
            from app.models import ControlOperacional
            if db.session.get(ControlOperacional, 1) is None:
                self.seed('controles_operacionales')
        if slug == 'comprobaciones_ambiente':
            from app.models import CondicionAmbiente
            if db.session.get(CondicionAmbiente, 1) is None:
                self.seed('condiciones_ambiente')
        if slug == 'mantenimientos_infraestructura':
            from app.models import ElementoInfraestructura
            if db.session.get(ElementoInfraestructura, 1) is None:
                self.seed('infraestructura')
        if slug == 'customer_orders' and db.session.get(Cliente, 1) is None:
            self.seed('clientes')
        if slug == 'customer_order_revisions':
            from app.models import CustomerOrder
            from app.services import customer_orders
            if db.session.get(CustomerOrder, 1) is None:
                self.seed('customer_orders')
            row = customer_orders.latest(db.session, 1)  # parent creation already seeds revision 1
            if overrides:
                customer_orders.revisions.update(db.session, self.cli(), row.id, overrides)
                db.session.commit()
            return row.id
        if slug == 'product_releases':
            self.finish_release_order()
        if slug == 'release_verifications':
            from app.models import ProductRelease
            if db.session.get(ProductRelease, 1) is None:
                self.seed('product_releases')
            if db.session.get(Person, 1) is None:
                self.seed('personas')
        if slug == 'post_delivery_activities' and db.session.get(Person, 1) is None:
            self.seed('personas')
        if slug == 'customer_property':
            if db.session.get(Cliente, 1) is None:
                self.seed('clientes')
            if db.session.get(Person, 1) is None:
                self.seed('personas')
        if slug == 'property_incidents':
            from app.models import CustomerProperty
            if db.session.get(CustomerProperty, 1) is None:
                self.seed('customer_property')
        if slug in ('production_control_records', 'production_preservation_records'):
            from app.models import ProductionOrder, ProductionState
            if db.session.get(Person, 1) is None:
                self.seed('personas')
            if db.session.get(ProductionOrder, 1) is None:
                self.seed('production_orders')
            db.session.execute(ProductionOrder.__table__.update().where(
                ProductionOrder.id == 1).values(state=ProductionState.in_progress))
            db.session.commit()
        if slug == 'production_changes':
            from app.models import ProductionOrder
            if db.session.get(ProductionOrder, 1) is None:
                self.seed('production_orders')
        if slug == 'production_orders':
            from app.models import ProcesoOperacion
            if db.session.get(ProcesoOperacion, 1) is None:
                self.seed('procesos')
        if slug == 'design_projects' and db.session.get(Person, 1) is None:
            self.seed('personas')
        if slug in ('design_stages', 'design_inputs', 'design_outputs',
                    'design_planned_controls', 'design_control_records'):
            from app.models import DesignProject
            if db.session.get(DesignProject, 1) is None:
                self.seed('design_projects')
        if slug == 'design_changes':
            from app.models import DesignOutput
            if db.session.get(DesignOutput, 1) is None:
                self.seed('design_outputs')
            self.approve_design_output(1)
        if slug == 'design_control_records':
            from app.models import DesignProject, DesignState
            # Fixture-only state injection; lifecycle transitions are web-only.
            db.session.execute(DesignProject.__table__.update().where(
                DesignProject.id == 1).values(state=DesignState.planificado))
            db.session.commit()
        if (slug in ("documentos", "objetivos_calidad", "acciones_revision", "riesgos",
                     "oportunidades", "cambios_sgc", "sensibilizacion", "confirmaciones_lectura", "knowledge", "communication") and db.session.get(Person, 1) is None):
            self.seed("personas")
        if slug == 'communication_log':
            from app.models import CommunicationPlan
            if db.session.get(CommunicationPlan, 1) is None:
                self.seed('communication')
        if slug == "tareas_cambio" and db.session.get(CambioSGC, 1) is None:
            self.seed("cambios_sgc")
        if slug == "acciones_riesgo" and db.session.get(Riesgo, 1) is None:
            self.seed("riesgos")
        if slug in ("mediciones_objetivo", "acciones_objetivo") and db.session.get(
                ObjetivoCalidad, 1) is None:
            self.seed("objetivos_calidad")
        if slug == "acciones_revision" and db.session.get(RevisionDireccion, 1) is None:
            self.seed("revisiones_direccion")
        if slug in ("evaluaciones_proveedor", "verificaciones_proveedor"):
            if db.session.get(Person, 1) is None:
                self.seed("personas")
            if db.session.get(Proveedor, 1) is None:
                self.seed("proveedores")
        if slug in ("satisfaccion_clientes", "reclamaciones") and db.session.get(Cliente, 1) is None:
            self.seed("clientes")
        if slug == "comprobaciones_equipo":
            from app.models import EquipoMedicion
            if db.session.get(EquipoMedicion, 1) is None:
                self.seed("equipos_medicion")
        data = SEEDS[slug] | overrides
        for field in module.fields:
            if field.type == "date" and field.name in data:
                data[field.name] = date.fromisoformat(data[field.name])
        admin = Actor(user_id=None, label="seed", role=ADMIN, channel="cli", reason="Motivo de prueba")
        row = module.service.create(db.session, admin, data)
        db.session.commit()
        return sa_inspect(row).mapper.primary_key_from_instance(row)[0]

    def prepare_leadership(self) -> None:
        """Prepare current top management through the existing role/person services."""
        from app.models import RolResponsabilidad
        from app.services import people, roles_responsibilities
        role = db.session.get(RolResponsabilidad, 1)
        if role is None:
            self.seed('roles_responsabilidades')
        roles_responsibilities.update(db.session, self.cli(), 1, {'alta_direccion': True})
        if db.session.get(Person, 1) is None:
            self.seed('personas')
        person = db.session.get(Person, 1)
        people.update(db.session, self.cli(), 1, {'rol_ids': sorted({*person.rol_ids, 1})})
        db.session.commit()

    def prepare_customer_revision(self) -> None:
        """Fixture-only accepted review so generic loops may append revision two."""
        from app.models import CustomerOrder, CustomerOrderRevision
        if db.session.get(CustomerOrder, 1) is None:
            self.seed('customer_orders')
        if db.session.get(Person, 1) is None:
            self.seed('personas')
        row = db.session.scalar(db.select(CustomerOrderRevision).where(
            CustomerOrderRevision.order_id == 1).order_by(CustomerOrderRevision.number.desc()).limit(1))
        if row.result is None:
            db.session.execute(CustomerOrderRevision.__table__.update().where(CustomerOrderRevision.id == row.id).values(
                result='accepted', reviewer_id=1, review_date=date(2020, 1, 1),
                differences_resolved=True, undocumented=False, **{f'check_{c}': 'conforming' for c in 'abcde'}))
            db.session.commit()

    def finish_release_order(self) -> None:
        """Prepare a finished order through its existing lifecycle service."""
        from app.models import ProductionOrder, ProductionState
        from app.services import production
        if db.session.get(ProductionOrder, 1) is None:
            self.seed('production_orders')
        who = Actor(None, 'fixture', ADMIN, 'web', reason="Motivo de prueba")
        row = db.session.get(ProductionOrder, 1)
        if row.state is ProductionState.planned:
            production.transition(db.session, who, row.id, 'in_progress')
        if row.state is ProductionState.in_progress:
            production.transition(db.session, who, row.id, 'finished')
        db.session.commit()

    def approve_design_output(self, output_id: int) -> None:
        """Seed approval through the web service with a real independent linked user."""
        from app.models import DesignOutput
        from app.services import design_changes, people
        output = db.session.get(DesignOutput, output_id)
        if output.approval_state.name == 'approved':
            return
        user = User(username=f'design-approver-{User.query.count() + 1}',
                    password='unused', role=ADMIN)
        db.session.add(user)
        db.session.commit()
        people.create(db.session, self.cli(), {'nombre': user.username, 'user_id': user.id})
        who = Actor(user.id, user.username, ADMIN, 'web', reason="Motivo de prueba")
        design_changes.approve_output(db.session, who, output_id, today=date(2020, 1, 1))
        db.session.commit()

    @staticmethod
    def force_nc_state(record_id: int, estado: EstadoNoConformidad) -> None:
        """Put a nonconformity in a state no write tool sets (core update, no audit)."""
        db.session.execute(NoConformidad.__table__.update()
                           .where(NoConformidad.id == record_id).values(estado=estado))
        db.session.commit()

    @staticmethod
    def cli() -> Actor:
        return Actor(user_id=None, label="cli", role=ADMIN, channel="cli", reason="Motivo de prueba")

    def issue_token(self, role=ADMIN, scopes=("read", "write"), days=90):
        """Issue an API token for a new user; returns ``(plaintext, row, user)``."""
        user = User(username=f"user{User.query.count() + 1}", password="x", role=role)
        db.session.add(user)
        db.session.commit()
        plaintext, row = api_tokens.issue(
            db.session, self.cli(), secret_key=self.app.config["SECRET_KEY"], user_id=user.id,
            name="test", scopes=scopes, days=days)
        db.session.commit()
        return plaintext, row, user
