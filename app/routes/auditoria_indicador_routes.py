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

from flask import Blueprint
from ..schemas import AuditoriaIndicadorSchema
from ..services import audit_indicators
from .json_register import register_json_api

bp = Blueprint('auditoria_indicador', __name__, url_prefix='/auditoria_indicador')



class _LegacyIndicators:
    """Reads and deletes like the service; creating and editing are refused (D19)."""

    get = staticmethod(audit_indicators.get)
    list_page = staticmethod(audit_indicators.list_page)
    delete = staticmethod(audit_indicators.delete)
    create = staticmethod(audit_indicators.refuse_create)
    update = staticmethod(audit_indicators.refuse_update)


register_json_api(bp, _LegacyIndicators, AuditoriaIndicadorSchema, 'Auditoría e indicador eliminados correctamente')
