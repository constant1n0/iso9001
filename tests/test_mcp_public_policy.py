"""MCP cannot opt documents in to anonymous publication."""
from mcp_support import ADMIN, McpDbCase, mcp_actor

from app.extensions import db
from app.models import AuditLog, Document
from app.services import audit


class PublicPolicyMcpTestCase(McpDbCase):
    async def test_publication_flag_is_not_writable_even_for_an_administrator(self):
        doc_id = self.seed('documentos', category='POLITICA_CALIDAD')
        before = audit.snapshot(db.session.get(Document, doc_id))
        rows = [audit.snapshot(row) for row in AuditLog.query.order_by(AuditLog.id)]
        result = await self.call(mcp_actor(ADMIN), 'qms_update', {
            'module': 'documentos', 'id': doc_id, 'data': {'public_policy': True}})
        self.assertTrue(result.is_error)
        self.assertIn('No tienes permiso', result.content[0].text)
        self.assertEqual(before, audit.snapshot(db.session.get(Document, doc_id)))
        self.assertEqual(rows, [audit.snapshot(row) for row in AuditLog.query.order_by(AuditLog.id)])
