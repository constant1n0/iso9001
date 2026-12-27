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

The mail form keeps the password write-only: it is never rendered back, a
blank one keeps the saved one. The test message goes only to the signed-in
administrator's own address, is rate limited per administrator, and its
failure is reported by kind (rejected login, no connection, other) without
the server's own words, which the application log keeps.

The logo travels with the company data. A refusal deletes the file just
stored; after a successful commit the replaced file is deleted. A failed
commit may have succeeded with its acknowledgement lost, so it keeps the new
file and logs it for ``flask cleanup-document-files``. The logo itself is
public (``/configuracion/logo``): the sign-in page shows it.
"""

import logging
import smtplib
from collections.abc import Callable, Iterable
from typing import Any

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask.typing import ResponseReturnValue
from flask_login import current_user, login_required
from flask_mail import Message
from flask_wtf import FlaskForm

from ..extensions import db, limiter, mail
from ..forms import CompanyForm, MailServerForm
from ..services import document_files, organization_settings
from ..services.errors import Conflict, ValidationError
from ..utils import outgoing_mail
from ..utils.outgoing_mail import default_sender
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor

bp = Blueprint('settings', __name__, url_prefix='/configuracion')
logger = logging.getLogger(__name__)

COMPANY_SAVED = 'Datos de la empresa guardados.'
MAIL_SAVED = 'Servidor de correo guardado.'
TEST_SENT = 'Correo de prueba enviado a {}.'
TEST_NO_ADDRESS = ('Tu cuenta no tiene correo electrónico: añade uno en «Mi perfil» antes de '
                   'enviar la prueba.')
TEST_NO_SENDER = ('Falta el correo del remitente: indícalo en «Servidor de correo» antes de '
                  'enviar la prueba.')
TEST_SUBJECT = 'Correo de prueba'
MAIL_FIELDS = ('smtp_servidor', 'smtp_puerto', 'smtp_seguridad', 'smtp_usuario',
               'smtp_password', 'quitar_password', 'remitente_email', 'remitente_nombre')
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


def _page(company_form: CompanyForm | None = None,
          mail_form: MailServerForm | None = None) -> ResponseReturnValue:
    """The settings page; a form not given is filled from the saved settings."""
    row = organization_settings.load(db.session, current_actor())
    if company_form is None:
        company_form = CompanyForm(obj=row)
    if mail_form is None:
        mail_form = MailServerForm(obj=row)
        if row is not None and row.smtp_seguridad is not None:
            mail_form.smtp_seguridad.data = row.smtp_seguridad.name
    saved_mail = organization_settings.mail_settings(
        db.session, secret_key=current_app.config.get('SECRET_KEY'))
    return render_template(
        'settings/show.html', company_form=company_form, mail_form=mail_form,
        saved_mail=saved_mail,
        password_saved=bool(row is not None and row.smtp_password_cifrada),
        USING_INSTALLATION=organization_settings.USING_INSTALLATION,
        PASSWORD_SAVED=organization_settings.PASSWORD_SAVED,
        PASSWORD_UNREADABLE=organization_settings.PASSWORD_UNREADABLE,
    )


def _requesting_administrator() -> str:
    """Rate-limit key of the test message: the signed-in administrator."""
    return f'user:{current_user.get_id()}'


@bp.route('/', methods=['GET'])
@login_required
@require_permission('read', 'settings')
def show() -> ResponseReturnValue:
    return _page()


@bp.route('/correo', methods=['POST'])
@login_required
@require_permission('update', 'settings')
def save_mail() -> ResponseReturnValue:
    actor = current_actor()
    form = MailServerForm()
    if form.validate_on_submit() and _saved(lambda: organization_settings.update_mail(
        db.session, actor, _form_data(form, MAIL_FIELDS),
        secret_key=current_app.config.get('SECRET_KEY'),
    )):
        flash(MAIL_SAVED, 'success')
        return redirect(url_for('settings.show'))
    return _page(mail_form=form)


@bp.route('/correo/prueba', methods=['POST'])
@login_required
@require_permission('update', 'settings')
@limiter.limit('10 per hour', key_func=_requesting_administrator)
def send_test_message() -> ResponseReturnValue:
    """Send a short message to the administrator's own address with the current settings."""
    address = current_user.email
    if not address:
        flash(TEST_NO_ADDRESS, 'danger')
        return redirect(url_for('settings.show'))
    sender = default_sender()
    if not sender:
        flash(TEST_NO_SENDER, 'danger')
        return redirect(url_for('settings.show'))
    message = Message(TEST_SUBJECT, sender=sender, recipients=[address],
                      body='Este es un correo de prueba de la configuración del correo saliente '
                           'de la aplicación de gestión de la calidad. Si lo recibes, el envío '
                           'funciona.\n')
    try:
        with outgoing_mail.interactive():
            mail.send(message)
    except outgoing_mail.UnreadableMailPassword:
        flash(organization_settings.PASSWORD_UNREADABLE, 'danger')
    except smtplib.SMTPAuthenticationError:
        logger.warning('Test message refused: authentication failed', exc_info=True)
        flash(organization_settings.TEST_REFUSED_LOGIN, 'danger')
    except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected):
        logger.warning('Test message failed: no connection to the mail server', exc_info=True)
        flash(organization_settings.TEST_NO_CONNECTION, 'danger')
    except smtplib.SMTPException:  # the server answered but refused the message
        logger.warning('Test message failed', exc_info=True)
        flash(organization_settings.TEST_FAILED, 'danger')
    except OSError:  # refused, unreachable, timed out or a certificate that does not verify
        logger.warning('Test message failed: no connection to the mail server', exc_info=True)
        flash(organization_settings.TEST_NO_CONNECTION, 'danger')
    except Exception:
        logger.warning('Test message failed', exc_info=True)
        flash(organization_settings.TEST_FAILED, 'danger')
    else:
        flash(TEST_SENT.format(address), 'success')
    return redirect(url_for('settings.show'))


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
