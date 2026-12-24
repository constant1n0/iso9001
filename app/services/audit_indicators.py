# Este archivo es parte de "ISO9001 QMS".
#
# "ISO9001 QMS" es software libre: puede redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a su
# elección) cualquier versión posterior.
#
# "ISO9001 QMS" se distribuye con la esperanza de que sea útil,
# pero SIN NINGUNA GARANTÍA; incluso sin la garantía implícita de
# COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. Consulte la
# Licencia Pública General GNU para obtener más detalles.
#
# Debería haber recibido una copia de la Licencia Pública General GNU
# junto con este programa. En caso contrario, consulte <https://www.gnu.org/licenses/>.

"""Audit indicators (``AuditoriaIndicador``) on the generic CRUD helper.

A legacy register, read-only history since decision D19 of ``quality-hardening`` (9.1.1): the web
screens (``routes/register_routes.py``) list every record with ``list_``, the JSON register pages
with ``list_page``, and new indicators belong in quality objectives. The web, the JSON API and MCP
refuse to create or edit entries (``READ_ONLY``, raised by ``refuse_create`` and ``refuse_update``); an administrator
still deletes an entry, with a reason like any permanent delete. ``create`` and ``update`` stay as
generic CRUD for the adapters that must not call them.

``fecha_auditoria`` accepts a ``datetime`` or an ISO 8601 string (an explicit
``null`` is a validation error); when absent the column default sets it on create.
"""

from __future__ import annotations

from functools import partial
from typing import Any

from sqlalchemy.orm import Session

from ..models import AuditoriaIndicador
from . import crud, fields, policy
from .actor import Actor
from .errors import ValidationError
from .policy import Action, Resource

AREA_MAX = 50  # mirrors AuditoriaIndicador.area_auditoria
READ_ONLY = (
    "El registro de indicadores de auditoría es un histórico de solo lectura: registra los "
    "indicadores nuevos como objetivos de calidad."
)

SPEC = crud.Spec(
    model=AuditoriaIndicador,
    resource=Resource.AUDIT_INDICATORS,
    not_found="Auditoría e indicador no encontrado.",
    fields=(
        crud.Field("area_auditoria", partial(fields.text, required=True, max_length=AREA_MAX), required=True),
        crud.Field("fecha_auditoria", partial(fields.optional_datetime, nullable=False)),
        crud.Field("resultado", partial(fields.text, strip=False)),
        crud.Field("accion_correctiva", partial(fields.text, strip=False)),
        crud.Field("indicador_desempeno", partial(fields.text, strip=False)),
    ),
    order_by=(AuditoriaIndicador.id_auditoria,),
)

get = partial(crud.get, SPEC)
create = partial(crud.create, SPEC)
update = partial(crud.update, SPEC)
delete = partial(crud.delete, SPEC)
list_ = partial(crud.list_, SPEC)
list_page = partial(crud.list_page, SPEC)


def refuse_create(session: Session, actor: Actor, data: Any) -> None:
    """Refuse creating an entry of the legacy register (``ValidationError``).

    The permission check still comes first, so a caller who may not write is told so.
    """
    policy.require(actor, Action.CREATE, Resource.AUDIT_INDICATORS)
    raise ValidationError(READ_ONLY)


def refuse_update(session: Session, actor: Actor, record_id: int, data: Any) -> None:
    """Refuse editing an entry (``ValidationError``); an unknown entry is still ``NotFound``."""
    policy.require(actor, Action.UPDATE, Resource.AUDIT_INDICATORS)
    get(session, actor, record_id)
    raise ValidationError(READ_ONLY)
