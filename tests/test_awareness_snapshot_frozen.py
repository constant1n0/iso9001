"""S4: snapshot is selected at closing, not creation or session date."""
from copy import deepcopy
from datetime import date
from mcp_support import McpDbCase, mcp_actor
from app.extensions import db
from app.services import awareness, quality_objectives
from app.services.actor import Actor
from app.models import EstadoObjetivo, RoleEnum

WEB = Actor(None, 'independent', RoleEnum.ADMINISTRADOR, 'web', reason="Motivo de prueba")


class FrozenSnapshotIndependent(McpDbCase):
    async def test_snapshot_uses_close_time_state_and_survives_source_deletion(self):
        self.seed('personas')
        base = dict(titulo='Original', indicador='Rate', unidad='%', meta='12.5000',
                    sentido='menor_igual', responsable_id=1,
                    fecha_inicio=date(2030, 1, 1), fecha_limite=date(2030, 12, 31),
                    frecuencia='anual')
        source = quality_objectives.objectives.create(db.session, WEB, base)
        for state in EstadoObjetivo:
            if state is not EstadoObjetivo.activo:
                quality_objectives.objectives.create(
                    db.session, WEB, base | {'estado': state.name})
        db.session.commit()
        created = await self.call(mcp_actor(), 'qms_create', {
            'module': 'sensibilizacion', 'data': {
                'fecha': '2020-01-01', 'presenter_id': 1, 'topic_b': True,
                'attendee_ids': [1], 'evidence': 'Minutes', 'results': {
                    '1': {'result': 'comprende', 'method': 'cuestionario'}}}})
        self.assertFalse(created.is_error, created.content)
        sid = created.structured_content['id']
        self.assertIsNone(created.structured_content['objectives_snapshot'])
        quality_objectives.objectives.update(
            db.session, WEB, source.id, {'titulo': 'At close', 'meta': '14.2500'})
        db.session.commit()
        awareness.close(db.session, WEB, sid)
        db.session.commit()
        frozen = deepcopy(awareness.get(db.session, WEB, sid).objectives_snapshot)
        self.assertEqual([dict(id=source.id, titulo='At close', meta='14.2500',
                               unidad='%', sentido='menor_igual')], frozen)
        quality_objectives.objectives.update(db.session, WEB, source.id,
            {'titulo': 'Retired', 'meta': '0', 'estado': 'cancelado'})
        db.session.commit()
        db.session.expire_all()
        self.assertEqual(frozen, awareness.get(db.session, WEB, sid).objectives_snapshot)
        quality_objectives.objectives.delete(db.session, WEB, source.id)
        db.session.commit()
        db.session.expire_all()
        got = await self.call(mcp_actor(), 'qms_get',
                              {'module': 'sensibilizacion', 'id': sid})
        self.assertFalse(got.is_error, got.content)
        self.assertEqual(frozen, got.structured_content['objectives_snapshot'])
        other = awareness.create(db.session, WEB, {
            'fecha': date(2020, 1, 1), 'presenter_id': 1, 'topic_d': True,
            'attendee_ids': [1], 'evidence': 'Minutes',
            'results': {'1': {'result': 'requiere_refuerzo', 'method': 'observacion',
                              'reinforcement_action': 'Repetir el ejercicio'}}})
        awareness.close(db.session, WEB, other.id)
        db.session.commit()
        self.assertEqual([], other.objectives_snapshot)
