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

"""«Administración › Configuración»: thin adapters over ``services.organization_settings``.

One page with one form per part of the settings, each posting to its own route.
Only administrators open it (the ``SETTINGS`` grant). A service
``ValidationError`` or ``Conflict`` is rolled back and flashed on the
re-rendered page, which keeps what was typed.
"""

from collections.abc import Callable, Iterable
from typing import Any

from flask import Blueprint, flash, redirect, render_template, url_for
from flask.typing import ResponseReturnValue
from flask_login import login_required
from flask_wtf import FlaskForm

from ..extensions import db
from ..forms import CompanyForm
from ..services import organization_settings
from ..services.errors import Conflict, ValidationError
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor

bp = Blueprint('settings', __name__, url_prefix='/configuracion')

COMPANY_SAVED = 'Datos de la empresa guardados.'


def _form_data(form: FlaskForm, names: Iterable[str]) -> dict[str, Any]:
    """Whitelisted service payload taken from a validated form."""
    return {name: getattr(form, name).data for name in names}


def _saved(write: Callable[[], object]) -> bool:
    """Run a service write and commit it; on a refusal roll back and flash why."""
    try:
        write()
        db.session.commit()
    except (ValidationError, Conflict) as error:
        db.session.rollback()
        flash(error.message, 'danger')
        return False
    return True


def _page(company_form: CompanyForm) -> ResponseReturnValue:
    return render_template('settings/show.html', company_form=company_form)


@bp.route('/', methods=['GET'])
@login_required
@require_permission('read', 'settings')
def show() -> ResponseReturnValue:
    row = organization_settings.load(db.session, current_actor())
    return _page(CompanyForm(obj=row))


@bp.route('/empresa', methods=['POST'])
@login_required
@require_permission('update', 'settings')
def save_company() -> ResponseReturnValue:
    actor = current_actor()
    form = CompanyForm()
    if form.validate_on_submit() and _saved(lambda: organization_settings.update_company(
        db.session, actor, _form_data(form, sorted(organization_settings.COMPANY_FIELDS))
    )):
        flash(COMPANY_SAVED, 'success')
        return redirect(url_for('settings.show'))
    return _page(form)
