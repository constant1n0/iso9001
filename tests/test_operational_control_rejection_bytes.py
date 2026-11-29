"""S3/S4: rejected executions preserve database bytes and audit rows."""
import hashlib
import tempfile
from pathlib import Path
from app.extensions import db
from app.models import AuditLog
from mcp_support import McpDbCase, mcp_actor


class ControlRejectionBytes(McpDbCase):
    def setUp(self):
        handle = tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False)
        handle.close()
        self.database = Path(handle.name)
        self.addCleanup(self.database.unlink)
        self.app_config = {'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(self.database)}
        super().setUp()
        self.seed('controles_operacionales')

    def fingerprint(self):
        count = AuditLog.query.count()
        db.session.remove()
        return hashlib.sha256(self.database.read_bytes()).hexdigest(), count

    async def test_refusals_leave_no_persistent_trace(self):
        entry = dict(control_id=1, fecha='2020-01-02', resultado='conforme',
                     realizado_por='Ana', evidencia='R-1', fecha_proxima='2020-02-01')
        for changes, message in (
            ({'evidencia': ' '}, 'El campo «evidencia» es obligatorio.'),
            ({'no_conformidad_id': 0},
             'El campo «no_conformidad_id» no corresponde a ninguna no conformidad.'),
            ({'fecha': '2999-01-01'}, 'La fecha de ejecución no puede ser futura.'),
        ):
            with self.subTest(changes=changes):
                before = self.fingerprint()
                result = await self.call(mcp_actor(), 'qms_create', {
                    'module': 'ejecuciones_control', 'data': entry | changes})
                self.assertTrue(result.is_error, result.content)
                self.assertEqual('Error executing tool qms_create: ' + message,
                                 result.content[0].text)
                self.assertEqual(before, self.fingerprint())
