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

The logo travels with the company data. A refusal deletes the file just
stored; after a successful commit the replaced file is deleted. A failed
commit may have succeeded with its acknowledgement lost, so it keeps the new
file and logs it for ``flask cleanup-document-files``. The logo itself is
public (``/configuracion/logo``): the sign-in page shows it.
"""

import logging
from collections.abc import Callable, Iterable
from typing import Any

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask.typing import ResponseReturnValue
from flask_login import login_required
from flask_wtf import FlaskForm

from ..extensions import db
from ..forms import CompanyForm
from ..services import document_files, organization_settings
from ..services.errors import Conflict, ValidationError
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor

bp = Blueprint('settings', __name__, url_prefix='/configuracion')
logger = logging.getLogger(__name__)

COMPANY_SAVED = 'Datos de la empresa guardados.'
LOGO_MAX_AGE = 24 * 3600  # seconds a browser keeps the logo of the current version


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
    if not form.validate_on_submit():
        return _page(form)
    base = current_app.config['DOCUMENT_STORAGE_DIR']
    previous = organization_settings.identity(db.session).logo
    stored = None
    try:
        upload = form.logo.data
        if upload and upload.filename:
            stored = organization_settings.store_logo(
                base, upload.stream, upload.filename,
                max_bytes=current_app.config['DOCUMENT_MAX_BYTES'])
        logo = stored if stored is not None else (
            None if form.quitar_logo.data else organization_settings.KEEP_LOGO)
        organization_settings.update_company(
            db.session, actor, _form_data(form, sorted(organization_settings.COMPANY_FIELDS)),
            logo=logo)
    except (ValidationError, Conflict) as error:
        db.session.rollback()
        _discard(base, stored)
        flash(error.message, 'danger')
        return _page(form)
    except BaseException:
        db.session.rollback()
        _discard(base, stored)
        raise
    try:
        db.session.commit()
    except BaseException:
        db.session.rollback()
        if stored is not None:
            logger.warning('Logo file %s kept after a failed commit; '
                           'flask cleanup-document-files deletes it if unreferenced',
                           stored.stored_name)
        raise
    current = previous if logo is organization_settings.KEEP_LOGO else (
        logo.stored_name if logo is not None else None)
    if previous and previous != current:
        try:
            _discard(base, previous)
        except OSError:  # the change is saved; the cleanup command removes the file later
            logger.warning('Replaced logo file %s could not be deleted; '
                           'flask cleanup-document-files deletes it', previous)
    flash(COMPANY_SAVED, 'success')
    return redirect(url_for('settings.show'))


def _discard(base: str, stored: 'document_files.StoredFile | str | None') -> None:
    """Delete a logo file that no saved setting references."""
    if stored is None:
        return
    name = stored if isinstance(stored, str) else stored.stored_name
    document_files.remove(organization_settings.logo_directory(base), name)


@bp.route('/logo', methods=['GET'])
def logo() -> ResponseReturnValue:
    """The company logo, for anyone: the sign-in page shows it."""
    identity = organization_settings.identity(db.session)
    if not identity.logo:
        abort(404)
    directory = organization_settings.logo_directory(current_app.config['DOCUMENT_STORAGE_DIR'])
    try:
        handle = document_files.open_stored(directory, identity.logo)
    except (OSError, ValueError):
        logger.warning('The organization logo %s could not be read', identity.logo)
        abort(404)
    current = request.args.get('v') == identity.logo
    return send_file(handle, mimetype=identity.logo_type, etag=identity.logo,
                     max_age=LOGO_MAX_AGE if current else 0)
