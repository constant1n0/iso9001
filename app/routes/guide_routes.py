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

"""The «Guía ISO 9001»: chapters 0 to 3 in the application's own words, a glossary and a map
of chapters 4 to 10 to the screens (S6 of ui-refresh). Read-only, for every signed-in role."""

from flask import Blueprint, render_template
from flask_login import login_required

bp = Blueprint('guide', __name__, url_prefix='/guia-iso-9001')


@bp.get('/')
@login_required
def show():
    """The guide; its map links the screens the user may open, as the sidebar does."""
    return render_template('guide/show.html')
