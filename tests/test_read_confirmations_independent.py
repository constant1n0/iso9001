"""Independent leadership T2 behavior probes (S4, S6, S7, S8)."""
from datetime import date
from itertools import product
from unittest.mock import patch

from sqlalchemy import event

from app.extensions import db
from app.models import (
    ConfirmacionLectura, Document, DocumentRevision, EstadoRevision, RoleEnum,
)
from app.services import (
    document_revisions, documents, read_confirmations as rc,
)
from app.services.actor import Actor
from app.services.errors import PermissionDenied, ValidationError
from mcp_support import McpDbCase, mcp_actor
from test_communication_independent import hashes

DAY = date(2020, 1, 2)
WEB = Actor(None, "independent", RoleEnum.ADMINISTRADOR, "web", reason="Motivo de prueba")
DATA = dict(
    persona_id=1, tipo="documento",
    document_revision_id=1, fecha_confirmacion=DAY,
)
KEYS = {
    "id", "persona_id", "tipo", "document_revision_id",
    "fecha_confirmacion", "notas", "created_at", "updated_at",
    "created_by_id", "updated_by_id",
}


class IndependentReading(McpDbCase):
    def prepare(self):
        self.seed("documentos")
        db.session.execute(
            DocumentRevision.__table__.update()
            .values(estado=EstadoRevision.vigente)
        )
        db.session.commit()

    def reject(self, error, message, fn):
        before = hashes()
        with self.assertRaises(error) as caught:
            fn()
        self.assertEqual(message, caught.exception.message)
        db.session.rollback()
        self.assertEqual(before, hashes())

    async def test_s6_objectives_mcp_response_contract(self):
        self.seed("personas")
        for scopes in (("read", "write"), ("write",)):
            actor = mcp_actor(RoleEnum.OPERATIVO, scopes=scopes)
            result = await self.call(actor, "qms_create", {
                "module": "confirmaciones_lectura",
                "data": dict(
                    persona_id=1, tipo="objetivos",
                    fecha_confirmacion="2020-01-02",
                ),
            })
            self.assertFalse(result.is_error)
            updated = await self.call(actor, "qms_update", {
                "module": "confirmaciones_lectura",
                "id": result.structured_content["id"],
                "data": {"notas": "Updated"},
            })
            self.assertFalse(updated.is_error)
            self.assertEqual(KEYS, set(result.structured_content))
            self.assertEqual(KEYS, set(updated.structured_content))

    async def test_s6_objectives_error_contract(self):
        self.seed("personas")
        before = hashes()
        result = await self.call(mcp_actor(), "qms_create", {
            "module": "confirmaciones_lectura",
            "data": {"persona_id": None, "tipo": "objetivos"},
        })
        self.assertTrue(result.is_error)
        self.assertEqual(before, hashes())
        self.assertEqual(
            "Error executing tool qms_create: "
            "El campo «persona_id» debe ser un número entero.",
            result.content[0].text,
        )

    async def test_s7_role_channel_reason_and_immutability(self):
        self.prepare()
        rc.create(db.session, WEB, DATA, today=DAY)
        db.session.commit()
        for role, channel in product(
            RoleEnum, ("web", "mcp", "cli", "system")
        ):
            if (role, channel) == (RoleEnum.ADMINISTRADOR, "web"):
                continue
            actor = Actor(None, "probe", role, channel)
            self.reject(
                PermissionDenied,
                "No tienes permiso para realizar esta acción.",
                lambda: rc.annul(db.session, actor, 1, "Wrong person"),
            )
        for reason, message in (
            ("", "El campo «reason» es obligatorio."),
            (" \t\n", "El campo «reason» es obligatorio."),
            (None, "El campo «reason» debe ser texto."),
            (False, "El campo «reason» debe ser texto."),
        ):
            self.reject(
                ValidationError, message,
                lambda: rc.annul(db.session, WEB, 1, reason),
            )
        rc.annul(db.session, WEB, 1, "  Incorrect reader  ")
        db.session.commit()
        self.reject(
            ValidationError, rc.ALREADY_ANNULLED,
            lambda: rc.annul(db.session, WEB, 1, "Replace reason"),
        )
        for payload in (
            {}, {"notas": "Rewrite"},
            {"tipo": "objetivos", "document_revision_id": None},
        ):
            self.reject(
                ValidationError, rc.IMMUTABLE,
                lambda: rc.update(
                    db.session, WEB, 1, payload, today=DAY
                ),
            )
        self.reject(
            ValidationError, rc.IMMUTABLE,
            lambda: rc.delete(db.session, WEB, 1),
        )

    async def test_s4_flag_channels_types_and_audit(self):
        self.prepare()
        self.assertFalse(
            db.session.get(Document, 1).requires_read_confirmation
        )
        for role, channel in product(
            RoleEnum, ("web", "mcp", "cli", "system")
        ):
            if (role, channel) == (RoleEnum.ADMINISTRADOR, "web"):
                continue
            self.reject(
                PermissionDenied,
                "No tienes permiso para realizar esta acción.",
                lambda: documents.set_read_confirmation(
                    db.session, Actor(None, "probe", role, channel),
                    1, True,
                ),
            )
        for value in (None, 0, 1, "false", []):
            self.reject(
                ValidationError,
                "El requisito de lectura debe ser verdadero o falso.",
                lambda: documents.set_read_confirmation(
                    db.session, WEB, 1, value
                ),
            )
        documents.set_read_confirmation(db.session, WEB, 1, True)
        db.session.commit()
        audit = db.session.execute(db.text(
            "SELECT after FROM audit_logs "
            "WHERE entity_type='documents' ORDER BY id DESC LIMIT 1"
        )).scalar()
        self.assertIn("requires_read_confirmation", str(audit))

    async def test_s8_conversion_validates_after_document_lock(self):
        self.prepare()
        obj = rc.create(
            db.session, WEB,
            DATA | {"tipo": "objetivos", "document_revision_id": None},
            today=DAY,
        )
        db.session.commit()
        for state in (
            EstadoRevision.borrador, EstadoRevision.en_revision,
            EstadoRevision.aprobado, EstadoRevision.obsoleto,
        ):
            db.session.execute(
                DocumentRevision.__table__.update().values(estado=state)
            )
            db.session.commit()
            self.reject(
                ValidationError, rc.IN_FORCE,
                lambda: rc.update(
                    db.session, WEB, obj.id,
                    {"tipo": "documento", "document_revision_id": 1},
                    today=DAY,
                ),
            )
        db.session.execute(
            DocumentRevision.__table__.update()
            .values(estado=EstadoRevision.vigente)
        )
        db.session.commit()
        locked = []
        real_lock = document_revisions.lock_document

        def lock(session, id):
            row = real_lock(session, id)
            locked.append(id)
            return row

        def observe(conn, cursor, statement, parameters, context, many):
            if (
                "FROM document_revisions" in statement
                and "document_revisions.estado =" in statement
            ):
                self.assertEqual([1], locked)

        event.listen(db.engine, "before_cursor_execute", observe)
        try:
            with patch.object(
                document_revisions, "lock_document", side_effect=lock
            ):
                rc.update(
                    db.session, WEB, obj.id,
                    {"tipo": "documento", "document_revision_id": 1},
                    today=DAY,
                )
                db.session.commit()
        finally:
            event.remove(db.engine, "before_cursor_execute", observe)
        self.reject(
            ValidationError, rc.DUPLICATE,
            lambda: rc.create(db.session, WEB, DATA, today=DAY),
        )

    async def test_s4_s7_s8_exact_example_publish_and_annul(self):
        self.prepare()
        self.seed("personas", nombre="Approver")

        def publish(number):
            document_revisions.start_draft(
                db.session, WEB, 1,
                {"author_id": 1, "change_summary": f"Revision {number}"},
            )
            document_revisions.submit(db.session, WEB, number)
            document_revisions.approve(
                db.session, WEB, number, approver_id=2, today=DAY
            )
            document_revisions.publish(
                db.session, WEB, number, today=DAY
            )
            db.session.commit()

        publish(2)
        publish(3)
        documents.set_read_confirmation(db.session, WEB, 1, True)
        db.session.commit()
        payload = {
            "module": "confirmaciones_lectura",
            "data": {
                "persona_id": 1, "tipo": "documento",
                "document_revision_id": 3,
                "fecha_confirmacion": "2020-01-02",
                "notas": "Lectura del código ético",
            },
        }
        result = await self.call(
            mcp_actor(RoleEnum.OPERATIVO), "qms_create", payload
        )
        self.assertFalse(result.is_error, result.content)
        self.assertEqual(3, result.structured_content["document_revision_id"])
        self.assertTrue(rc.person_status(db.session, WEB, 1)[0]["confirmed"])
        self.assertEqual(
            [1], [r.persona_id for r in rc.current_readers(db.session, WEB, 1)]
        )
        for revision in (1, 2):
            before = hashes()
            refused = await self.call(mcp_actor(), "qms_create", {
                "module": "confirmaciones_lectura",
                "data": payload["data"] | {"document_revision_id": revision},
            })
            self.assertTrue(refused.is_error)
            self.assertEqual(
                "Error executing tool qms_create: " + rc.IN_FORCE,
                refused.content[0].text,
            )
            self.assertEqual(before, hashes())
        rc.annul(db.session, WEB, 1, "Wrong person")
        db.session.commit()
        before = hashes()
        status = await self.call(mcp_actor(), "qms_get", {
            "module": "personas", "id": 1,
        })
        self.assertFalse(status.structured_content["read_status"][0]["confirmed"])
        self.assertEqual([], rc.current_readers(db.session, WEB, 1))
        self.assertEqual(before, hashes())
        self.assertFalse(
            (await self.call(mcp_actor(), "qms_create", payload)).is_error
        )
        publish(4)
        self.assertFalse(rc.person_status(db.session, WEB, 1)[0]["confirmed"])
        self.assertEqual([], rc.current_readers(db.session, WEB, 1))

    async def test_s6_legacy_mcp_rows_reject_even_empty_update(self):
        self.prepare()
        db.session.execute(
            ConfirmacionLectura.__table__.insert(),
            [dict(DATA, notas=f"Legacy {i}") for i in range(2)],
        )
        db.session.commit()
        for id in (1, 2):
            for changes in (
                {}, {"notas": "Replace"},
                {"tipo": "objetivos", "document_revision_id": None},
            ):
                before = hashes()
                result = await self.call(mcp_actor(), "qms_update", {
                    "module": "confirmaciones_lectura",
                    "id": id, "data": changes,
                })
                self.assertTrue(result.is_error)
                self.assertEqual(
                    "Error executing tool qms_update: " + rc.IMMUTABLE,
                    result.content[0].text,
                )
                self.assertEqual(before, hashes())
