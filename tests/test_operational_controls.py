"""Operational control plans and immutable, audited executions (S2–S4)."""
from datetime import date, timedelta
from importlib import import_module

from app.extensions import db
from app.models import RoleEnum
from app.services import nonconformities, people, process_operations, policy
from app.services.actor import Actor
from app.services.audit import snapshot
from app.services.errors import Conflict, PermissionDenied, ValidationError
from test_nonconformity_service import ServiceBase

DAY = date(2020, 1, 2)
NEXT = DAY + timedelta(days=30)
ADMIN = Actor(7, 'maintainer', RoleEnum.ADMINISTRADOR, 'cli', reason="Motivo de prueba")
MASTER = dict(proceso_id=1, descripcion='Dimensional inspection', criterio='Tolerance 1 mm',
              frecuencia='Every batch', registro_esperado='Inspection report', fecha_proxima=DAY)
ENTRY = dict(control_id=1, fecha=DAY, resultado='conforme', realizado_por='Ana',
             evidencia='Report R-1', fecha_proxima=NEXT)


class OperationalControlsTestCase(ServiceBase):
    def setUp(self):
        super().setUp()
        self.service = import_module('app.services.operational_controls')
        process_operations.create(db.session, ADMIN, {'proceso': 'Manufacturing',
            'recursos': 'Original', 'criterio_calidad': 'Operating reference',
            'criterios_aceptacion': 'Acceptance reference'})
        self.item = self.service.items.create(db.session, ADMIN, MASTER)
        db.session.commit()

    def state(self):
        return ([snapshot(r) for r in self.service.items.list_(db.session, ADMIN)],
                [snapshot(r) for r in self.service.executions.list_(db.session, ADMIN)],
                [snapshot(r) for r in self.audit_rows()],
                [snapshot(r) for r in nonconformities.list_(db.session, ADMIN)])

    def record(self, **changes):
        row = self.service.executions.create(db.session, ADMIN, ENTRY | changes, today=DAY)
        db.session.commit()
        return row

    def test_plan_attribution_noop_and_process_criteria_preserved(self):
        self.assertEqual((1, 'Dimensional inspection', 'Tolerance 1 mm', 'Every batch',
                          'Inspection report', DAY, False, 7, 7),
            (self.item.proceso_id, self.item.descripcion, self.item.criterio, self.item.frecuencia,
             self.item.registro_esperado, self.item.fecha_proxima, self.item.retirado,
             self.item.created_by_id, self.item.updated_by_id))
        before = self.state()
        self.service.items.update(db.session, ADMIN, 1, MASTER)
        db.session.commit()
        self.assertEqual(before, self.state())
        process = process_operations.get(db.session, ADMIN, 1)
        self.assertEqual(('Original', 'Operating reference', 'Acceptance reference'),
                         (process.recursos, process.criterio_calidad, process.criterios_aceptacion))

    def test_invalid_plans_preserve_rows_and_audit(self):
        for changes, message in (
            ({'proceso_id': None}, 'El campo «proceso_id» debe ser un número entero.'),
            ({'proceso_id': 999}, 'El campo «proceso_id» no corresponde a ningún proceso.'),
            ({'descripcion': ' '}, 'El campo «descripcion» es obligatorio.'),
            ({'criterio': ' '}, 'El campo «criterio» es obligatorio.'),
            ({'frecuencia': ' '}, 'El campo «frecuencia» es obligatorio.'),
            ({'registro_esperado': ' '}, 'El campo «registro_esperado» es obligatorio.'),
            ({'fecha_proxima': None}, 'El campo «fecha_proxima» es obligatorio y debe ser una fecha.'),
            ({'responsable_id': 999}, 'El campo «responsable_id» no corresponde a ninguna persona.'),
            ({'retirado': None}, 'El campo «retirado» debe ser verdadero o falso.'),
            ({'criterio_calidad': 'Changed'}, 'Campos no permitidos: criterio_calidad.'),
        ):
            with self.subTest(changes=changes):
                before = self.state()
                with self.assertRaises(ValidationError) as caught:
                    self.service.items.update(db.session, ADMIN, 1, changes)
                self.assertEqual(message, caught.exception.message)
                self.assertEqual(before, self.state())
                db.session.rollback()

    def test_active_owner_and_person_process_deletion_guards_preserve_uncited_deletion(self):
        person = people.create(db.session, ADMIN, {'nombre': 'Ana'})
        self.service.items.update(db.session, ADMIN, 1, {'responsable_id': person.id})
        people.update(db.session, ADMIN, person.id, {'activo': False})
        db.session.commit()
        self.service.items.update(db.session, ADMIN, 1, {'responsable_id': person.id, 'criterio': 'Updated'})
        db.session.commit()
        for operation, message in (
            (lambda: people.delete(db.session, ADMIN, person.id), people.STILL_REFERENCED),
            (lambda: process_operations.delete(db.session, ADMIN, 1),
             'No se puede eliminar un proceso con controles operacionales.'),
        ):
            before = self.state()
            with self.assertRaises(Conflict) as caught:
                operation()
            self.assertEqual(message, caught.exception.message)
            self.assertEqual(before, self.state())
        before = self.state()
        with self.assertRaises(ValidationError) as caught:
            self.service.items.create(db.session, ADMIN, MASTER | {'responsable_id': person.id})
        self.assertEqual('La persona del campo «responsable_id» está desactivada; elige una persona activa.', caught.exception.message)
        self.assertEqual(before, self.state())
        unused = people.create(db.session, ADMIN, {'nombre': 'Unused'})
        process = process_operations.create(db.session, ADMIN, {'proceso': 'Unused'})
        db.session.commit()
        people.delete(db.session, ADMIN, unused.id)
        process_operations.delete(db.session, ADMIN, process.id_proceso)
        db.session.commit()
        self.assertEqual([person.id], [p.id for p in people.list_(db.session, ADMIN)])
        self.assertEqual([1], [p.id_proceso for p in process_operations.list_(db.session, ADMIN)])

    def test_execution_audits_master_history_and_rolls_back_together(self):
        before = self.state()
        self.service.executions.create(db.session, ADMIN, ENTRY, today=DAY)
        self.assertEqual(NEXT, self.item.fecha_proxima)
        db.session.rollback()
        self.assertEqual(before, self.state())
        row = self.record()
        self.assertEqual((DAY, NEXT, 'conforme', 'Report R-1', 7, 7),
                         (row.fecha, row.fecha_proxima, row.resultado.name, row.evidencia,
                          row.created_by_id, row.updated_by_id))
        self.assertEqual(NEXT, self.service.items.get(db.session, ADMIN, 1).fecha_proxima)
        rows = self.audit_rows()
        self.assertEqual(['create', 'create', 'update', 'create'], [r.action for r in rows])
        self.assertEqual({'fecha_proxima', 'updated_at'}, set(rows[-2].after))
        self.assertEqual(NEXT.isoformat(), rows[-2].after['fecha_proxima'])
        self.assertEqual([], nonconformities.list_(db.session, ADMIN))

    def test_rejected_executions_preserve_every_row_and_audit(self):
        self.record()
        for changes, message in (
            ({'fecha': DAY + timedelta(days=1)}, 'La fecha de ejecución no puede ser futura.'),
            ({'fecha': DAY - timedelta(days=1)}, 'La ejecución no puede ser anterior a la última registrada.'),
            ({'fecha_proxima': DAY}, 'Indica una nueva próxima fecha posterior a la ejecución.'),
            ({'fecha_proxima': DAY - timedelta(days=1)}, 'Indica una nueva próxima fecha posterior a la ejecución.'),
            ({'fecha_proxima': None}, 'El campo «fecha_proxima» es obligatorio y debe ser una fecha.'),
            ({'evidencia': ' '}, 'El campo «evidencia» es obligatorio.'),
            ({'realizado_por': ' '}, 'El campo «realizado_por» es obligatorio.'),
            ({'resultado': 'other'}, 'El valor del campo «resultado» no es válido.'),
            ({'resultado': 'no_conforme', 'acciones': ' '}, 'Un resultado no conforme requiere indicar las acciones realizadas.'),
            ({'control_id': 999}, 'Control operacional no encontrado.'),
            ({'no_conformidad_id': 999}, 'El campo «no_conformidad_id» no corresponde a ninguna no conformidad.'),
        ):
            with self.subTest(changes=changes):
                before = self.state()
                with self.assertRaises(ValidationError) as caught:
                    self.record(**changes)
                self.assertEqual(message, caught.exception.message)
                self.assertEqual(before, self.state())
                db.session.rollback()
        before = self.state()
        with self.assertRaises(ValidationError) as caught:
            self.service.executions.create(db.session, ADMIN,
                {k: v for k, v in ENTRY.items() if k != 'fecha_proxima'}, today=DAY)
        self.assertEqual('Faltan campos obligatorios: fecha_proxima.', caught.exception.message)
        self.assertEqual(before, self.state())

    def test_manual_existing_nc_citation_protects_it_and_uncited_nc_still_deletes(self):
        nc = nonconformities.create(db.session, ADMIN, {'descripcion': 'Existing', 'fecha_detectada': DAY})
        unused = nonconformities.create(db.session, ADMIN, {'descripcion': 'Unused', 'fecha_detectada': DAY})
        db.session.commit()
        row = self.record(resultado='no_conforme', acciones='Adjust tooling', no_conformidad_id=nc.id)
        self.assertEqual(nc.id, row.no_conformidad_id)
        before = self.state()
        with self.assertRaises(Conflict) as caught:
            nonconformities.delete(db.session, ADMIN, nc.id)
        self.assertEqual(Conflict().message, caught.exception.message)
        self.assertEqual(before, self.state())
        nonconformities.delete(db.session, ADMIN, unused.id)
        db.session.commit()
        self.assertEqual([nc.id], [r.id for r in nonconformities.list_(db.session, ADMIN)])

    def test_same_day_history_immutable_retirement_and_empty_deletion(self):
        first = self.record()
        second = self.record(resultado='no_conforme', acciones='Adjust tooling')
        self.assertEqual(second, self.service.latest(db.session, 1))
        before = self.state()
        for operation in (lambda: self.service.executions.update(db.session, ADMIN, first.id, {}, today=DAY),
                          lambda: self.service.executions.delete(db.session, ADMIN, first.id)):
            with self.assertRaises(ValidationError) as caught:
                operation()
            self.assertEqual('Las ejecuciones no se modifican ni se eliminan; registra una nueva.', caught.exception.message)
            self.assertEqual(before, self.state())
        with self.assertRaises(Conflict) as caught:
            self.service.items.delete(db.session, ADMIN, 1)
        self.assertEqual('No se puede eliminar un control con ejecuciones; retíralo en su lugar.', caught.exception.message)
        self.assertEqual(before, self.state())
        self.service.items.update(db.session, ADMIN, 1, {'retirado': True})
        db.session.commit()
        before = self.state()
        with self.assertRaises(ValidationError) as caught:
            self.record()
        self.assertEqual('No se pueden registrar ejecuciones de un control retirado.', caught.exception.message)
        self.assertEqual(before, self.state())
        empty = self.service.items.create(db.session, ADMIN, MASTER)
        db.session.commit()
        self.service.items.delete(db.session, ADMIN, empty.id)
        db.session.commit()
        self.assertEqual(1, self.service.items.list_page(db.session, ADMIN)[1])

    def test_filters_paging_overdue_and_existing_policy_preserved(self):
        self.assertFalse(self.service.is_overdue(self.item, today=DAY))
        self.assertTrue(self.service.is_overdue(self.item, today=NEXT))
        for filters, count in (({'proceso_id': 1}, 1), ({'proceso_id': 999}, 0),
                               ({'retirado': 'unknown', 'vencida': 'unknown'}, 1),
                               ({'retirado': True}, 0), ({'vencida': True, 'today': DAY}, 0),
                               ({'vencida': True, 'today': NEXT}, 1)):
            self.assertEqual(count, self.service.items.list_page(db.session, ADMIN, **filters)[1])
        self.record()
        for result, count in (('conforme', 1), ('no_conforme', 0), ('unknown', 1)):
            self.assertEqual(count, self.service.executions.list_page(db.session, ADMIN, resultado=result)[1])
        self.assertEqual(([], 1), self.service.items.list_page(db.session, ADMIN, page=2, per_page=1))
        for role in RoleEnum:
            who = Actor(None, 'role', role, 'cli')
            self.assertEqual(1, self.service.items.list_page(db.session, who)[1])
            for action in policy.Action:
                self.assertEqual(policy.can(who, action, policy.Resource.PROCESS_ENVIRONMENT),
                                 policy.can(who, action, policy.Resource.OPERATIONAL_CONTROLS))
            if role is RoleEnum.OPERATIVO:
                before = self.state()
                for operation in (lambda: self.service.items.create(db.session, who, MASTER),
                                  lambda: self.service.items.update(db.session, who, 1, {}),
                                  lambda: self.service.executions.create(db.session, who, {}, today=DAY)):
                    with self.assertRaises(PermissionDenied):
                        operation()
                self.assertEqual(before, self.state())
        self.service.items.update(db.session, ADMIN, 1, {'retirado': True})
        db.session.commit()
        self.assertFalse(self.service.is_overdue(self.item, today=NEXT))
