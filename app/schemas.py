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

"""Marshmallow schemas of the JSON registers: each dumps its model's columns.

The auto schemas leave foreign keys and relations out, so the process and role
schemas declare them (RG-3 of ``process-role-registers``): a process dumps its
owner (``responsable_id``) and the ids of its related processes
(``relacionados``, both directions, as the MCP module shows them); a role dumps
the role it reports to (``reporta_a_id``). The routes never load with them: the
services validate every write.
"""

from marshmallow import fields
from sqlalchemy.orm import object_session

from .extensions import ma
from .models import (
    ParteInteresada,
    RolResponsabilidad,
    RecursoCapacitacion,
    ProcesoOperacion,
    AuditoriaIndicador,
    EficaciaMejora, EstadoMejora, Mejora, OrigenMejora,
)
from .services import process_operations, roles_responsibilities

# Esquema para Partes Interesadas
class ParteInteresadaSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = ParteInteresada
        load_instance = True

# Esquema para Roles y Responsabilidades
class RolResponsabilidadSchema(ma.SQLAlchemyAutoSchema):
    reporta_a_id = ma.auto_field()
    procesos = fields.Method("_process_ids", dump_only=True)
    lista_responsabilidades = fields.Method("_responsibilities", dump_only=True)
    lista_autoridades = fields.Method("_authorities", dump_only=True)

    class Meta:
        model = RolResponsabilidad
        load_instance = True

    def _process_ids(self, role: RolResponsabilidad) -> list[int]:
        """Ids of the processes the role is responsible for."""
        return role.proceso_ids

    def _responsibilities(self, role: RolResponsabilidad) -> list[str]:
        return roles_responsibilities.items_of(object_session(role), role.id_rol)[
            roles_responsibilities.RESPONSIBILITIES]

    def _authorities(self, role: RolResponsabilidad) -> list[str]:
        return roles_responsibilities.items_of(object_session(role), role.id_rol)[
            roles_responsibilities.AUTHORITIES]

# Esquema para Recursos y Capacitación
class RecursoCapacitacionSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = RecursoCapacitacion
        load_instance = True

# Esquema para Procesos de Operación
class ProcesoOperacionSchema(ma.SQLAlchemyAutoSchema):
    responsable_id = ma.auto_field()
    relacionados = fields.Method("_related_ids", dump_only=True)
    control_proveedor = fields.Method("_provider_control", dump_only=True)

    class Meta:
        model = ProcesoOperacion
        load_instance = True

    def _related_ids(self, process: ProcesoOperacion) -> list[int]:
        """Ids of the processes related to ``process``, ascending."""
        return process_operations.related_ids(object_session(process), process.id_proceso)

    def _provider_control(self, process: ProcesoOperacion) -> bool:
        """Derived flag (D17): true when at least one provider cites the process."""
        return bool(process_operations.provider_ids(object_session(process), process.id_proceso))

# Esquema para Auditorías e Indicadores
class AuditoriaIndicadorSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = AuditoriaIndicador
        load_instance = True

# Esquema para Mejoras
class MejoraSchema(ma.SQLAlchemyAutoSchema):
    responsable_id = ma.auto_field()
    no_conformidad_id = ma.auto_field()
    hallazgo_id = ma.auto_field()
    accion_revision_id = ma.auto_field()
    oportunidad_id = ma.auto_field()
    objetivo_id = ma.auto_field()
    aprobado_por_id = ma.auto_field()
    revisor_eficacia_id = ma.auto_field()
    origen = fields.Enum(OrigenMejora)
    estado = fields.Enum(EstadoMejora, dump_only=True)
    eficacia = fields.Enum(EficaciaMejora, dump_only=True, allow_none=True)

    class Meta:
        model = Mejora
        load_instance = True
