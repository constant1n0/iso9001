"""Public MCP roundtrip, exact refusals, attribution and flushed failure atomicity."""
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch

from app.extensions import db
from app.models import AuditLog
from app.services import audit
from mcp_support import McpDbCase, mcp_actor, OPERATIVO

MASTER = dict(proceso_id=1, descripcion='Inspection', criterio='1 mm', frecuencia='Each batch',
              registro_esperado='Report', fecha_proxima='2020-01-01')
ENTRY = dict(control_id=1, fecha='2020-01-02', resultado='conforme', realizado_por='Ana',
             evidencia='Report R-1', fecha_proxima='2099-01-01')


class OperationalControlMcpTestCase(McpDbCase):
    async def create(self, slug, data, who=None):
        return await self.call(who or mcp_actor(), 'qms_create', {'module': slug, 'data': data})

    async def state(self):
        result = []
        for slug in ('controles_operacionales', 'ejecuciones_control', 'no_conformidades'):
            response = await self.call(mcp_actor(), 'qms_list', {'module': slug})
            self.assertFalse(response.is_error, response.content)
            result.append(response.structured_content)
        result.append([audit.snapshot(row) for row in AuditLog.query.order_by(AuditLog.id)])
        return result

    async def prepare(self):
        self.assertFalse((await self.create('procesos', {'proceso': 'Workshop'})).is_error)
        result = await self.create('controles_operacionales', MASTER)
        self.assertFalse(result.is_error, result.content)
        return result

    async def test_roundtrip_existing_nc_immutable_history_and_previous_registry(self):
        result = await self.prepare()
        self.assertTrue(result.structured_content['vencida'])
        nc = await self.create('no_conformidades', {'descripcion': 'Existing NC', 'fecha_detectada': '2020-01-01'})
        self.assertFalse(nc.is_error)
        result = await self.create('ejecuciones_control', ENTRY | {'no_conformidad_id': nc.structured_content['id']})
        self.assertFalse(result.is_error, result.content)
        self.assertEqual(('Conforme', 1), (result.structured_content['resultado'], result.structured_content['no_conformidad_id']))
        before = await self.state()
        self.assertEqual('2099-01-01', before[0]['items'][0]['fecha_proxima'])
        self.assertEqual(['create', 'create', 'create', 'update', 'create'], [r['action'] for r in before[3]])
        self.assertEqual({7}, {r['actor_user_id'] for r in before[3]})
        self.assertEqual({'mcp'}, {r['channel'] for r in before[3]})
        refused = await self.call(mcp_actor(), 'qms_update', {'module': 'ejecuciones_control', 'id': 1, 'data': {}})
        self.assertTrue(refused.is_error)
        self.assertEqual('Error executing tool qms_update: Las ejecuciones no se modifican ni se eliminan; registra una nueva.', refused.content[0].text)
        self.assertEqual(before, await self.state())
        self.assertNotIn('qms_delete', [t.name for t in await self.list_tools()])
        previous = await self.create('condiciones_ambiente', dict(proceso_id=1, factor='fisico',
            descripcion='Temperature', criterio='18–25 °C', frecuencia='Monthly', fecha_proxima='2020-01-01'))
        self.assertFalse(previous.is_error, previous.content)
        self.assertEqual('Físico', previous.structured_content['factor'])
        listed = await self.call(mcp_actor(), 'qms_list', {'module': 'procesos'})
        self.assertEqual('Workshop', listed.structured_content['items'][0]['proceso'])

    async def test_validation_permissions_retirement_and_no_automatic_nc(self):
        await self.prepare()
        for changes, message in (({'resultado': 'no_conforme'}, 'Un resultado no conforme requiere indicar las acciones realizadas.'),
                                 ({'fecha': '2999-01-01'}, 'La fecha de ejecución no puede ser futura.'),
                                 ({'fecha_proxima': '2020-01-02'}, 'Indica una nueva próxima fecha posterior a la ejecución.'),
                                 ({'no_conformidad_id': 999}, 'El campo «no_conformidad_id» no corresponde a ninguna no conformidad.')):
            before = await self.state()
            result = await self.create('ejecuciones_control', ENTRY | changes)
            self.assertTrue(result.is_error)
            self.assertEqual('Error executing tool qms_create: ' + message, result.content[0].text)
            self.assertEqual(before, await self.state())
        before = await self.state()
        for who in (mcp_actor(OPERATIVO), mcp_actor(scopes=('read',))):
            refused = await self.create('ejecuciones_control', ENTRY, who)
            self.assertTrue(refused.is_error)
            self.assertIn('No tienes permiso', refused.content[0].text)
            self.assertEqual(before, await self.state())
        result = await self.create('ejecuciones_control', ENTRY | {'resultado': 'no_conforme', 'acciones': 'Adjust tooling'})
        self.assertFalse(result.is_error, result.content)
        self.assertEqual([], (await self.state())[2]['items'])
        result = await self.call(mcp_actor(), 'qms_update', {'module': 'controles_operacionales', 'id': 1, 'data': {'retirado': True}})
        self.assertFalse(result.is_error, result.content)
        before = await self.state()
        refused = await self.create('ejecuciones_control', ENTRY)
        self.assertTrue(refused.is_error)
        self.assertEqual('Error executing tool qms_create: No se pueden registrar ejecuciones de un control retirado.', refused.content[0].text)
        self.assertEqual(before, await self.state())


class OperationalControlAtomicFlushTestCase(McpDbCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / 'evidence.sqlite'
        self.app_config = {'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(self.database)}
        super().setUp()

    def fingerprint(self):
        count = AuditLog.query.count()
        db.session.remove()
        return hashlib.sha256(self.database.read_bytes()).hexdigest(), count

    async def test_failure_after_history_flush_preserves_database_bytes(self):
        from app.models import EjecucionControl
        self.seed('controles_operacionales')
        before = self.fingerprint()
        original = audit.record

        def fail_after_flush(session, actor, action, instance, **kwargs):
            row = original(session, actor, action, instance, **kwargs)
            if isinstance(instance, EjecucionControl):
                session.flush()
                raise RuntimeError('failure after history flush')
            return row

        with patch.object(audit, 'record', side_effect=fail_after_flush):
            with self.assertLogs('mcp.server.mcpserver.server', level='ERROR'):
                result = await self.call(mcp_actor(), 'qms_create', {'module': 'ejecuciones_control', 'data': ENTRY})
        self.assertTrue(result.is_error)
        self.assertNotIn('failure after history flush', result.content[0].text)
        self.assertEqual(before, self.fingerprint())
        self.assertEqual(0, EjecucionControl.query.count())
