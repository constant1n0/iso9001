"""Private certificate storage; no standalone attach, update or delete operation."""
import os

from ..models import EquipmentCheckCertificate
from . import crud, document_files, document_revisions, fields, policy
from .errors import NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

MAX_BYTES = 20 * 1024 * 1024
SUBDIRECTORY = 'equipment-certificates'
PDF_ONLY = 'Solo se admiten certificados PDF.'
SPEC = crud.Spec(
    model=EquipmentCheckCertificate, resource=Resource.MEASURING_EQUIPMENT,
    not_found='Certificado no encontrado.',
    fields=(crud.Field('check_id', fields.integer, required=True),
            *(crud.Field(name, fields.integer if name == 'attachment_size' else fields.text,
                         required=True) for name in (
                'attachment_path', 'attachment_name', 'attachment_size',
                'attachment_sha256', 'attachment_mime'))),
    order_by=(EquipmentCheckCertificate.id,),
)


def storage(base_dir):
    """Certificates live in their own subdirectory, cleaned against their own references."""
    directory = os.path.join(base_dir, SUBDIRECTORY)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    return directory


def store(base_dir, stream, name, *, max_bytes):
    """Reuse document validation and storage, restricted to PDF and at most 20 MB."""
    if not document_files.display_name(name).lower().endswith('.pdf'):
        raise ValidationError(PDF_ONLY)
    return document_files.store(storage(base_dir), stream, name,
                                max_bytes=min(max_bytes, MAX_BYTES))


def _record(session, actor, check_id, stored):
    """Called only by check creation, in the same transaction, never afterwards."""
    policy.require(actor, Action.CREATE, Resource.MEASURING_EQUIPMENT)
    if actor.channel != 'web':
        raise PermissionDenied()
    values = document_revisions._attachment_values(stored)
    if stored.mime != document_files.PDF or stored.size > MAX_BYTES:
        raise ValidationError(PDF_ONLY)
    return crud.create(SPEC, session, actor, {'check_id': check_id} | values)


def metadata(check):
    """Public read-only metadata; presence is represented by null versus an object."""
    certificate = check.certificate
    if certificate is None:
        return None
    return {'name': certificate.attachment_name, 'size': certificate.attachment_size,
            'sha256': certificate.attachment_sha256}


def get(session, actor, check_id):
    from . import equipment
    check = equipment.checks.get(session, actor, check_id)
    if check.certificate is None:
        raise NotFound(SPEC.not_found)
    return check.certificate
