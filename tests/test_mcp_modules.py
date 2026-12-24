"""MCP server skeleton: layout, module registry and the ``qms_modules`` tool."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

from mcp_support import ADMIN, AUDITOR, OPERATIVO, McpDbCase, mcp_actor

ROOT = Path(__file__).resolve().parents[1]
SLUGS = {
    'leadership_evidence',
    'sensibilizacion', 'infraestructura', 'mantenimientos_infraestructura',
    'condiciones_ambiente', 'comprobaciones_ambiente',
    'controles_operacionales', 'ejecuciones_control',
    'customer_orders', 'customer_order_revisions', 'product_releases', 'release_verifications',
    'post_delivery_activities', 'customer_property', 'property_incidents',
    'production_orders', 'production_control_records', 'production_preservation_records', 'production_changes',
    'design_projects', 'design_stages', 'design_inputs', 'design_outputs',
    'design_planned_controls', 'design_control_records', 'design_changes',
    "communication", "communication_log", "knowledge",
    "equipos_medicion", "comprobaciones_equipo",
    "no_conformidades", "auditorias", "documentos", "capacitaciones",
    "satisfaccion_clientes", "metas_satisfaccion", "partes_interesadas", "mejoras",
    "roles_responsabilidades", "recursos_capacitacion",
    "procesos", "indicadores_auditoria", "personas",
    "competencias_requeridas", "competencias_acreditadas", "acciones_correctivas",
    "programas_auditoria", "hallazgos_auditoria", "objetivos_calidad", "mediciones_objetivo",
    "acciones_objetivo",
    "revisiones_direccion", "acciones_revision", "riesgos", "oportunidades", "acciones_riesgo",
    "proveedores", "evaluaciones_proveedor", "verificaciones_proveedor", "cuestiones_contexto",
    "alcances_sgc",
    "cambios_sgc", "tareas_cambio", "clientes", "reclamaciones", "confirmaciones_lectura",
    "stakeholder_requirements", "registro_auditoria",
}
# The two competence registers share one policy resource (decision Q1 of qms-people),
# and so do audits, their programmes and their findings (decision AP7 of audit-programme).
SHARED_CUSTOMER_ORDERS = ('customer_orders', 'customer_order_revisions')
SHARED_RELEASE = ('product_releases', 'release_verifications')
SHARED_RESOURCE = ("competencias_requeridas", "competencias_acreditadas")
SHARED_AUDITS = ("auditorias", "programas_auditoria", "hallazgos_auditoria")
# Quality objectives and their measurements (decision QO4 of quality-objectives).
SHARED_OBJECTIVES = ("objetivos_calidad", "mediciones_objetivo", "acciones_objetivo")
# Management reviews and their actions (decision MR5 of management-review).
SHARED_REVIEWS = ("revisiones_direccion", "acciones_revision")
# Risks, opportunities and their actions (decision RO6 of risks-opportunities).
SHARED_RISKS = ("riesgos", "oportunidades", "acciones_riesgo")
# External providers and their evaluations (decision EP5 of external-providers).
SHARED_PROVIDERS = ("proveedores", "evaluaciones_proveedor", "verificaciones_proveedor")
# Context issues and the QMS scope (decision OC4 of organization-context).
SHARED_CONTEXT = ("cuestiones_contexto", "alcances_sgc")
# Changes to the QMS and their tasks (decision CP5 of change-planning).
SHARED_CHANGES = ("cambios_sgc", "tareas_cambio")
SHARED_EQUIPMENT = ("equipos_medicion", "comprobaciones_equipo")
SHARED_INFRASTRUCTURE = ('infraestructura', 'mantenimientos_infraestructura')
SHARED_ENVIRONMENT = ('condiciones_ambiente', 'comprobaciones_ambiente')
SHARED_CONTROLS = ('controles_operacionales', 'ejecuciones_control')
# Interested parties and their requirements (4.2 c) share the parties' resource.
SHARED_PARTIES = ('partes_interesadas', 'stakeholder_requirements')
SHARED_COMMUNICATION = ('communication', 'communication_log')
SHARED_PRODUCTION = ('post_delivery_activities', 'customer_property', 'property_incidents', 'production_orders', 'production_control_records', 'production_preservation_records', 'production_changes')
SHARED_DESIGN = ('design_projects', 'design_stages', 'design_inputs', 'design_outputs',
                 'design_planned_controls', 'design_control_records', 'design_changes')
# (module, legacy free-text name, person link that can fill it)
LEGACY_NAMES = (("capacitaciones", "personal", "persona_id"),
                ("auditorias", "auditor", "auditor_id"),
                ("no_conformidades", "responsable", "responsable_id"))


def registry():
    from app.mcp_server import registry as module

    return module


class LayoutTestCase(unittest.TestCase):
    def test_server_package_does_not_shadow_the_sdk(self) -> None:
        self.assertFalse((ROOT / "app" / "mcp").exists())
        self.assertTrue((ROOT / "app" / "mcp_server" / "__init__.py").is_file())
        import mcp

        self.assertNotIn(str(ROOT / "app"), str(Path(mcp.__file__)))
        self.assertIn("mcp", sys.modules)


class RegistryTestCase(unittest.TestCase):
    def test_registry_holds_the_forty_modules(self) -> None:
        self.assertEqual(SLUGS, set(registry().MODULES))

    def test_each_module_maps_to_its_own_policy_resource(self) -> None:
        from app.services.policy import Resource

        modules = registry().MODULES
        shared = (SHARED_PARTIES + SHARED_RESOURCE + SHARED_AUDITS + SHARED_OBJECTIVES + SHARED_REVIEWS
                  + SHARED_RISKS + SHARED_PROVIDERS + SHARED_CONTEXT + SHARED_CHANGES
                  + SHARED_CONTROLS + SHARED_ENVIRONMENT + SHARED_INFRASTRUCTURE + SHARED_EQUIPMENT + SHARED_COMMUNICATION + SHARED_DESIGN + SHARED_PRODUCTION + SHARED_RELEASE + SHARED_CUSTOMER_ORDERS)
        resources = [m.resource for slug, m in modules.items() if slug not in shared]
        self.assertEqual(len(resources), len(set(resources)))
        self.assertEqual({Resource.CUSTOMER_ORDER}, {modules[s].resource for s in SHARED_CUSTOMER_ORDERS})
        self.assertEqual({Resource.RELEASE}, {modules[s].resource for s in SHARED_RELEASE})
        self.assertEqual({Resource.COMPETENCE}, {modules[s].resource for s in SHARED_RESOURCE})
        self.assertEqual({Resource.AUDITS}, {modules[s].resource for s in SHARED_AUDITS})
        self.assertEqual({Resource.QUALITY_OBJECTIVES},
                         {modules[s].resource for s in SHARED_OBJECTIVES})
        self.assertEqual({Resource.MANAGEMENT_REVIEW},
                         {modules[s].resource for s in SHARED_REVIEWS})
        self.assertEqual({Resource.RISKS_OPPORTUNITIES},
                         {modules[s].resource for s in SHARED_RISKS})
        self.assertEqual({Resource.EXTERNAL_PROVIDERS},
                         {modules[s].resource for s in SHARED_PROVIDERS})
        self.assertEqual({Resource.ORGANIZATION_CONTEXT},
                         {modules[s].resource for s in SHARED_CONTEXT})
        self.assertEqual({Resource.QMS_CHANGES}, {modules[s].resource for s in SHARED_CHANGES})
        self.assertEqual({Resource.MEASURING_EQUIPMENT}, {modules[s].resource for s in SHARED_EQUIPMENT})
        self.assertEqual({Resource.OPERATIONAL_CONTROLS},
                         {modules[s].resource for s in SHARED_CONTROLS})
        self.assertEqual({Resource.PROCESS_ENVIRONMENT},
                         {modules[s].resource for s in SHARED_ENVIRONMENT})
        self.assertEqual({Resource.INFRASTRUCTURE},
                         {modules[s].resource for s in SHARED_INFRASTRUCTURE})
        self.assertEqual({Resource.COMMUNICATION},
                         {modules[s].resource for s in SHARED_COMMUNICATION})
        self.assertEqual({Resource.INTERESTED_PARTIES},
                         {modules[s].resource for s in SHARED_PARTIES})
        self.assertEqual({Resource.DESIGN}, {modules[s].resource for s in SHARED_DESIGN})
        self.assertEqual({Resource.PRODUCTION}, {modules[s].resource for s in SHARED_PRODUCTION})
        self.assertFalse({Resource.DESIGN, Resource.COMMUNICATION, Resource.COMPETENCE, Resource.AUDITS, Resource.QUALITY_OBJECTIVES,
                          Resource.MANAGEMENT_REVIEW, Resource.RISKS_OPPORTUNITIES,
                          Resource.EXTERNAL_PROVIDERS, Resource.ORGANIZATION_CONTEXT,
                          Resource.QMS_CHANGES, Resource.MEASURING_EQUIPMENT}
                         & set(resources))

    def test_declared_fields_match_what_each_service_requires(self) -> None:
        from app.services import (
            audit_findings, audit_programmes, audits, management_reviews, nonconformities,
            communication, communication_log, customer_orders, design, knowledge, people, process_operations, production, providers, qms_changes, qms_scope,
            quality_objectives, roles_responsibilities, training,
        )

        bespoke = {
            'leadership_evidence': (registry().leadership.WRITABLE, registry().leadership.REQUIRED),
            'sensibilizacion': (registry().awareness.WRITABLE, registry().awareness.REQUIRED),
            'infraestructura': (registry().infrastructure.WRITABLE,
                frozenset(f.name for f in registry().infrastructure.SPEC.fields if f.required)),
            'customer_orders': (customer_orders.SPEC.writable | customer_orders.LINKS.keys(),
                frozenset(f.name for f in customer_orders.SPEC.fields if f.required)),
            'production_orders': (production.WRITABLE,
                                  frozenset({'code', 'kind', 'title', 'process_id'})),
            'design_projects': (design.PROJECT_WRITABLE | {'starter_stages'},
                                frozenset({'title', 'description', 'owner_id'})),
            'communication_log': (communication_log.WRITABLE,
                                  frozenset(f.name for f in communication_log.SPEC.fields if f.required)),
            'communication': (communication.WRITABLE,
                              frozenset(f.name for f in communication.SPEC.fields if f.required)),
            'knowledge': (knowledge.WRITABLE,
                          frozenset(f.name for f in knowledge.SPEC.fields if f.required)),
            "personas": (people.WRITABLE_FIELDS, people.REQUIRED_ON_CREATE),
            "no_conformidades": (nonconformities.WRITABLE_FIELDS,
                                 frozenset({"descripcion", "fecha_detectada"})),
            "auditorias": (audits.WRITABLE_FIELDS, audits.REQUIRED_ON_CREATE),
            "programas_auditoria": (audit_programmes.WRITABLE_FIELDS,
                                    audit_programmes.REQUIRED_ON_CREATE),
            "hallazgos_auditoria": (audit_findings.WRITABLE_FIELDS,
                                    audit_findings.REQUIRED_ON_CREATE),
            # The legacy ``evaluacion_final`` text is returned but never written (D16).
            "capacitaciones": (training.WRITABLE_FIELDS,
                               frozenset(f.name for f in training.SPEC.fields if f.required)),
            "documentos": (frozenset(), frozenset()),  # read-only through MCP (DC-1)
            "registro_auditoria": (frozenset(), frozenset()),  # read-only module
            "indicadores_auditoria": (frozenset(), frozenset()),  # legacy, read-only (D19)
            "revisiones_direccion": (management_reviews.REVIEW_WRITABLE,
                                     management_reviews.REVIEW_REQUIRED),
            # Columns plus ``relacionados``, written to ``proceso_relaciones`` (RG-1).
            "procesos": (process_operations.WRITABLE_FIELDS,
                         process_operations.REQUIRED_ON_CREATE),
            # Columns plus ``procesos``, written to ``proveedor_procesos`` (EP-1).
            "proveedores": (providers.PROVIDER_WRITABLE, providers.PROVIDER_REQUIRED),
            # Texts plus ``aplicabilidad``, written to ``aplicabilidad_alcance`` (OC-2);
            # only the first version needs its statement, so nothing is always required.
            "alcances_sgc": (qms_scope.DRAFT_WRITABLE, frozenset()),
            # Columns plus ``procesos`` and ``documentos``, written to ``cambio_procesos``
            # and ``cambio_documentos`` (CP-2).
            "cambios_sgc": (qms_changes.CHANGE_WRITABLE, qms_changes.CHANGE_REQUIRED),
            # Columns plus ``procesos`` and the two item lists (D12).
            "roles_responsabilidades": (roles_responsibilities.WRITABLE_FIELDS,
                                        roles_responsibilities.REQUIRED_ON_CREATE),
            # Columns plus ``riesgos`` and ``oportunidades`` (D13).
            "objetivos_calidad": (quality_objectives.OBJECTIVE_WRITABLE, frozenset(
                f.name for f in quality_objectives.OBJECTIVE_SPEC.fields if f.required)),
        }
        for slug, module in registry().MODULES.items():
            with self.subTest(module=slug):
                if slug in bespoke:
                    writable, required = bespoke[slug]
                else:
                    spec = module.service.SPEC
                    writable = spec.writable
                    required = frozenset(f.name for f in spec.fields if f.required)
                self.assertEqual(writable, {f.name for f in module.fields})
                self.assertEqual(required, {f.name for f in module.fields if f.required})

    def test_legacy_names_are_optional_and_say_which_person_fills_them(self) -> None:
        # The services require the name only when no person is given (QP-4), so
        # qms_modules must not list it as always required.
        modules = registry().MODULES
        for slug, legacy, link in LEGACY_NAMES:
            with self.subTest(module=slug):
                described = {f.name: f for f in modules[slug].fields}
                self.assertFalse(described[legacy].required)
                self.assertIn(f"«{link}»", described[legacy].note)
                self.assertIn("personas", described[legacy].note)
                self.assertEqual("", described[link].note)

    def test_every_module_pages_in_the_database(self) -> None:
        unpaged = [slug for slug, module in registry().MODULES.items()
                   if not callable(getattr(module.service, "list_page", None))]
        self.assertEqual([], unpaged)

    def test_nonconformity_state_filter_offers_the_enum_names(self) -> None:
        from app.models import EstadoNoConformidad

        field = {f.name: f for f in registry().MODULES["no_conformidades"].filters}["estado"]
        self.assertEqual(
            ("enum", ("abierta", "accion_planificada", "en_verificacion", "cerrada",
                      "cancelada"), EstadoNoConformidad),
            (field.type, field.allowed, field.members),
        )

    def test_nonconformity_origin_and_severity_filters_offer_the_enum_names(self) -> None:
        from app.models import GravedadNoConformidad, OrigenNoConformidad

        filters = {f.name: f for f in registry().MODULES["no_conformidades"].filters}
        for name, members in (("origen", OrigenNoConformidad),
                              ("gravedad", GravedadNoConformidad)):
            with self.subTest(filter=name):
                field = filters[name]
                self.assertEqual(("enum", tuple(members.__members__), members),
                                 (field.type, field.allowed, field.members))

    def test_improvement_shape_and_state_is_a_readonly_filter(self):
        from app.models import EstadoMejora, OrigenMejora, MEJORA_LINKS
        from app.services import improvements

        module = registry().MODULES['mejoras']
        fields = {f.name: f for f in module.fields}
        filters = {f.name: f for f in module.filters}
        self.assertEqual(improvements.SPEC.writable, fields.keys())
        self.assertEqual({'descripcion', 'fecha_identificacion'},
                         {f.name for f in module.fields if f.required})
        self.assertEqual(tuple(OrigenMejora.__members__), fields['origen'].allowed)
        self.assertEqual(tuple(EstadoMejora.__members__), filters['estado'].allowed)
        self.assertNotIn('estado', fields)
        self.assertLessEqual(set(MEJORA_LINKS), fields.keys())
        self.assertEqual({'estado', 'origen', 'responsable_id'}, filters.keys())

    def test_nonconformity_fields_add_origin_severity_and_never_the_state(self) -> None:
        fields = {f.name: f for f in registry().MODULES["no_conformidades"].fields}
        self.assertNotIn("estado", fields)
        self.assertEqual(("enum", ("auditoria", "cliente", "proceso", "proveedor", "otro")),
                         (fields["origen"].type, fields["origen"].allowed))
        self.assertEqual(("enum", ("mayor", "menor", "observacion")),
                         (fields["gravedad"].type, fields["gravedad"].allowed))
        self.assertLessEqual({"contencion", "causa_raiz", "producto_servicio", "lote",
                              "cantidad"}, set(fields))
        self.assertNotIn("accion_correctiva", fields)  # the legacy text is read-only (D3)
        self.assertNotIn("motivo_cancelacion", fields)

    def test_enum_fields_list_the_values_the_services_accept(self) -> None:
        from app.models import (
            CompetenceEvaluation, CompetenceType, EficaciaAccion, EstadoAuditoriaEnum,
            OrigenRiesgo,
        )

        modules = registry().MODULES
        expected = {
            ("auditorias", "estado"): EstadoAuditoriaEnum,
            ("riesgos", "origen"): OrigenRiesgo,
            ("acciones_riesgo", "eficacia"): EficaciaAccion,
            ("competencias_requeridas", "tipo"): CompetenceType,
            ("competencias_acreditadas", "evaluacion_eficacia"): CompetenceEvaluation,
        }
        for (slug, name), enum_cls in expected.items():
            field = {f.name: f for f in modules[slug].fields}[name]
            self.assertEqual(tuple(enum_cls.__members__), field.allowed, (slug, name))

    def test_people_describe_roles_as_a_list_and_the_user_link_as_an_id(self) -> None:
        module = registry().MODULES["personas"]
        types = {f.name: f.type for f in module.fields}
        self.assertEqual(
            {"nombre": "string", "email": "string", "user_id": "integer",
             "activo": "boolean", "notas": "string", "rol_ids": "integer_list"},
            types,
        )
        self.assertEqual({"nombre": "string", "rol_id": "integer", "activo": "boolean"},
                         {f.name: f.type for f in module.filters})

    def test_competence_modules_describe_their_links_dates_and_filters(self) -> None:
        modules = registry().MODULES
        requirements, records = (modules[slug] for slug in SHARED_RESOURCE)
        self.assertEqual(
            {"rol_id": ("integer", True), "tipo": ("enum", True),
             "descripcion": ("string", True), "criterio": ("string", False)},
            {f.name: (f.type, f.required) for f in requirements.fields})
        self.assertEqual({"rol_id": "integer", "tipo": "enum"},
                         {f.name: f.type for f in requirements.filters})
        self.assertEqual(
            {"persona_id": ("integer", True), "requisito_id": ("integer", False),
             "evidencia": ("string", True), "capacitacion_id": ("integer", False),
             "fecha_obtencion": ("date", True), "fecha_caducidad": ("date", False),
             "evaluacion_eficacia": ("enum", False), "fecha_evaluacion": ("date", False),
             "evaluador_id": ("integer", False)},
            {f.name: (f.type, f.required) for f in records.fields})
        self.assertEqual(
            {"persona_id": "integer", "requisito_id": "integer", "evaluacion_eficacia": "enum"},
            {f.name: f.type for f in records.filters})


class ModulesToolTestCase(McpDbCase):
    async def test_review_preview_exposes_conformity_live_and_frozen(self) -> None:
        from datetime import date
        from app.extensions import db
        from app.services import management_reviews as mr
        from app.services.actor import Actor
        from test_conformity_analysis import ConformityFixtures

        fixtures = ConformityFixtures()
        person = self.seed('personas')
        review = self.seed('revisiones_direccion', asistente_ids=[person])
        args = {'module': 'revisiones_direccion', 'id': review}
        result = await self.call(mcp_actor(AUDITOR), 'qms_get', args)
        self.assertFalse(result.is_error)
        record = result.structured_content
        self.assertIn('conformidad', record['preview'])
        with self.app.app_context():
            mr.hold(db.session, Actor(None, 'admin', ADMIN, 'web', reason="Motivo de prueba"), review,
                    today=date(2026, 10, 12))
            db.session.commit()
            fixtures.decision(date(2026, 6, 1))
        frozen = await self.call(mcp_actor(ADMIN), 'qms_get', args)
        self.assertEqual(record['preview'], frozen.structured_content['preview'])
        denied = await self.call(mcp_actor(OPERATIVO), 'qms_get', args)
        self.assertTrue(denied.is_error)

    async def test_review_preview_exposes_risk_effectiveness_live_and_frozen(self) -> None:
        from app.extensions import db
        from app.services import management_reviews as mr
        from test_risk_effectiveness import RiskEffectivenessFixtures, ADMIN, TODAY
        from test_communication_independent import hashes

        fixtures = RiskEffectivenessFixtures()
        person = self.seed("personas")
        review = self.seed("revisiones_direccion", asistente_ids=[person])
        fixtures.risk_action(result="no_eficaz", kind="oportunidad")
        args = {"module": "revisiones_direccion", "id": review}
        before = hashes()
        live = await self.call(mcp_actor(AUDITOR, scopes=("read",)), "qms_get", args)
        self.assertFalse(live.is_error)
        preview = live.structured_content["preview"]
        self.assertEqual(1, preview.get("eficacia_riesgos", {}).get(
            "totales", {}).get("no_eficaz"))
        self.assertIn("conformidad", preview)
        self.assertEqual(before, hashes())
        mr.hold(db.session, ADMIN, review, today=TODAY)
        db.session.commit()
        fixtures.risk_action(result="eficaz")
        frozen = await self.call(mcp_actor(ADMIN.role), "qms_get", args)
        self.assertEqual(preview, frozen.structured_content["preview"])
        for who in (mcp_actor(OPERATIVO), mcp_actor(ADMIN.role, scopes=("write",))):
            before = hashes()
            denied = await self.call(who, "qms_get", args)
            self.assertTrue(denied.is_error)
            self.assertEqual(before, hashes())

    async def test_legacy_review_preview_is_byte_identical_without_effectiveness(self) -> None:
        from app.extensions import db
        from app.models import RevisionDireccion
        from test_management_review_screens import OLD_FROZEN
        from test_communication_independent import hashes

        review = self.seed("revisiones_direccion")
        db.session.execute(RevisionDireccion.__table__.update().where(
            RevisionDireccion.id == review).values(
                estado="celebrada", datos_entrada=OLD_FROZEN))
        db.session.commit()
        before = hashes()
        for role in (ADMIN, AUDITOR):
            result = await self.call(mcp_actor(role), "qms_get", {
                "module": "revisiones_direccion", "id": review})
            self.assertFalse(result.is_error)
            expected = json.dumps(OLD_FROZEN, ensure_ascii=False, sort_keys=True)
            actual = json.dumps(result.structured_content["preview"],
                                ensure_ascii=False, sort_keys=True)
            self.assertEqual(expected.encode(), actual.encode())
        self.assertEqual(before, hashes())

    async def test_the_tool_is_registered_read_only(self) -> None:
        tools = {t.name: t for t in await self.list_tools()}
        annotations = tools["qms_modules"].annotations
        self.assertTrue(annotations.read_only_hint)
        self.assertFalse(annotations.open_world_hint)

    async def test_lists_every_module_with_fields_and_filters(self) -> None:
        result = await self.call(mcp_actor(ADMIN), "qms_modules")
        self.assertFalse(result.is_error)
        modules = {m["slug"]: m for m in result.structured_content["modules"]}
        self.assertEqual(SLUGS, set(modules))
        nc = modules["no_conformidades"]
        fields = {f["name"]: f for f in nc["fields"]}
        self.assertTrue(fields["descripcion"]["required"])
        self.assertEqual("date", fields["fecha_detectada"]["type"])
        self.assertEqual(["mayor", "menor", "observacion"], fields["gravedad"]["allowed"])
        self.assertNotIn("estado", fields)
        self.assertEqual({"descripcion", "estado", "fecha_detectada", "origen", "gravedad",
                          "proveedor_id", "producto_lote"},
                         {f["name"] for f in nc["filters"]})
        filters = {f["name"]: f for f in nc["filters"]}
        self.assertEqual(["auditoria", "cliente", "proceso", "proveedor", "otro"],
                         filters["origen"]["allowed"])
        training = {f["name"]: f for f in modules["capacitaciones"]["fields"]}
        self.assertEqual({"name", "type", "required", "note"}, set(training["personal"]))
        self.assertFalse(training["personal"]["required"])
        self.assertNotIn("note", training["tema"])

    async def test_reports_what_the_caller_may_do(self) -> None:
        cases = [
            (mcp_actor(ADMIN), "documentos", dict(read=True, create=False, update=False)),
            (mcp_actor(OPERATIVO), "documentos", dict(read=True, create=False, update=False)),
            (mcp_actor(OPERATIVO), "no_conformidades", dict(read=True, create=True, update=True)),
            (mcp_actor(OPERATIVO), "procesos", dict(read=True, create=False, update=False)),
            (mcp_actor(OPERATIVO), "personas", dict(read=True, create=False, update=False)),
            (mcp_actor(AUDITOR), "personas", dict(read=True, create=True, update=True)),
            (mcp_actor(OPERATIVO), "competencias_acreditadas",
             dict(read=True, create=False, update=False)),
            (mcp_actor(AUDITOR), "competencias_requeridas",
             dict(read=True, create=True, update=True)),
            (mcp_actor(AUDITOR, scopes=("read",)), "auditorias",
             dict(read=True, create=False, update=False)),
        ]
        for actor, slug, expected in cases:
            with self.subTest(role=actor.role.name, scopes=actor.scopes, module=slug):
                result = await self.call(actor, "qms_modules")
                modules = {m["slug"]: m for m in result.structured_content["modules"]}
                self.assertEqual(expected, modules[slug]["permissions"])

    async def test_never_exposes_credentials(self) -> None:
        result = await self.call(mcp_actor(ADMIN), "qms_modules")
        text = json.dumps(result.structured_content).lower()
        for word in ("password", "token", "secret", "hash"):
            self.assertNotIn(word, text)

    async def test_without_an_actor_the_tool_fails_cleanly(self) -> None:
        result = await self.call(None, "qms_modules")
        self.assertTrue(result.is_error)
        self.assertNotIn("Traceback", result.content[0].text)


if __name__ == "__main__":
    unittest.main()
