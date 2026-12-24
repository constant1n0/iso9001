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

"""Training resources (``RecursoCapacitacion``) on the generic CRUD helper.

The web screens (``routes/register_routes.py``) list every record with ``list_``;
the JSON register pages through them with ``list_page``.

Decision D15 of ``quality-hardening`` (ISO 9001 7.1): a resource has a ``tipo``
(``TipoRecursoCapacitacion``, optional), an owner ``responsable_id`` (a person, active when
newly chosen, see ``people.check_reference``) and an ``estado`` (``EstadoRecursoCapacitacion``,
``activo`` unless given). ``tipo`` and ``estado`` are given as member names. Nothing cites a
resource, so a retired one only carries the mark. ``list_`` and ``list_page`` filter by
``tipo`` and ``estado``.
"""

from __future__ import annotations

from functools import partial
from typing import Any

from sqlalchemy.orm import Session

from ..models import EstadoRecursoCapacitacion, RecursoCapacitacion, TipoRecursoCapacitacion
from . import crud, fields, people
from .actor import Actor
from .policy import Resource


def _optional_type(data: Any, key: str) -> TipoRecursoCapacitacion | None:
    """The type as a member or its name; ``None`` or blank means none."""
    if data[key] is None or data[key] == "":
        return None
    return fields.enum_member(data, key, TipoRecursoCapacitacion)


SPEC = crud.Spec(
    model=RecursoCapacitacion,
    resource=Resource.TRAINING_RESOURCES,
    not_found="Recurso de capacitación no encontrado.",
    fields=(
        crud.Field("recurso_necesario", partial(fields.text, required=True, strip=False), required=True),
        crud.Field("capacitacion_personal", fields.boolean),
        crud.Field("descripcion_documentacion", partial(fields.text, strip=False)),
        crud.Field("tipo", _optional_type),
        crud.Field("responsable_id", fields.integer, check=people.check_reference),
        crud.Field("estado", partial(fields.enum_member, enum_cls=EstadoRecursoCapacitacion)),
    ),
    order_by=(RecursoCapacitacion.id_recurso,),
)

get = partial(crud.get, SPEC)
create = partial(crud.create, SPEC)
update = partial(crud.update, SPEC)
delete = partial(crud.delete, SPEC)


def _conditions(tipo: TipoRecursoCapacitacion | str | None,
                estado: EstadoRecursoCapacitacion | str | None) -> list[Any]:
    """The filters shared by ``list_`` and ``list_page``; they combine with AND."""
    where: list[Any] = []
    if tipo is not None:
        where.append(RecursoCapacitacion.tipo == _member(TipoRecursoCapacitacion, tipo))
    if estado is not None:
        where.append(RecursoCapacitacion.estado == _member(EstadoRecursoCapacitacion, estado))
    return where


def _member(enum_cls: Any, value: Any) -> Any:
    return fields.enum_member({"v": value}, "v", enum_cls)


def list_(session: Session, actor: Actor, *,
          tipo: TipoRecursoCapacitacion | str | None = None,
          estado: EstadoRecursoCapacitacion | str | None = None) -> list[RecursoCapacitacion]:
    """Every resource by id; filters combine with AND."""
    return crud.list_(SPEC, session, actor, _conditions(tipo, estado))


def list_page(session: Session, actor: Actor, *,
              tipo: TipoRecursoCapacitacion | str | None = None,
              estado: EstadoRecursoCapacitacion | str | None = None,
              page: int = 1, per_page: int = crud.DEFAULT_PER_PAGE,
              ) -> tuple[list[RecursoCapacitacion], int]:
    """One page in the ``list_`` order plus the total matching the same filters."""
    return crud.list_page(SPEC, session, actor, _conditions(tipo, estado),
                          page=page, per_page=per_page)
