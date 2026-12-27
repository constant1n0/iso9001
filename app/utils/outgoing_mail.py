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

"""Where outgoing mail goes and who sends it (S3 and S4 of ``company-settings``).

Flask-Mail reads ``app.config`` once, at start-up. ``extensions.SettingsMail``
asks this module for a connection on every send instead: the server saved in
«Administración › Configuración» when there is one, else the installation's
settings (code and environment). Testing and suppression keep coming from the
application, so tests never reach a real server.

Every connection has a timeout (shorter for the interactive test message,
inside ``interactive()``) and verifies the server's certificate. A saved
password that ``SECRET_KEY`` can no longer open stops the send with
``UnreadableMailPassword`` and a logged cause, instead of an anonymous login
the server would refuse for a misleading reason. The sender is the saved one,
else ``MAIL_DEFAULT_SENDER``; its display name is the saved sender name, else
the company name.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from email.utils import quote

from flask import current_app
from flask_mail import Connection

from ..extensions import db
from ..services import organization_settings

SMTP_TIMEOUT_SECONDS = 30
INTERACTIVE_TIMEOUT_SECONDS = 10  # the test message keeps an administrator waiting
logger = logging.getLogger(__name__)
_timeout: ContextVar[int] = ContextVar("smtp_timeout", default=SMTP_TIMEOUT_SECONDS)


class UnreadableMailPassword(RuntimeError):
    """The saved mail password cannot be decrypted with the current ``SECRET_KEY``."""


@contextmanager
def interactive() -> Iterator[None]:
    """Use the shorter timeout for connections opened inside the block."""
    token = _timeout.set(INTERACTIVE_TIMEOUT_SECONDS)
    try:
        yield
    finally:
        _timeout.reset(token)


@dataclass(frozen=True)
class MailState:
    """The settings a Flask-Mail ``Connection`` reads."""

    server: str
    port: int | None
    use_tls: bool
    use_ssl: bool
    username: str | None
    password: str | None
    default_sender: str | tuple[str, str] | None
    debug: int
    max_emails: int | None
    suppress: bool
    ascii_attachments: bool


class TimedConnection(Connection):
    """A Flask-Mail connection that never waits forever and checks certificates."""

    def configure_host(self) -> smtplib.SMTP:
        context = ssl.create_default_context()
        timeout = _timeout.get()
        if self.mail.use_ssl:
            host = smtplib.SMTP_SSL(self.mail.server, self.mail.port,
                                    timeout=timeout, context=context)
        else:
            host = smtplib.SMTP(self.mail.server, self.mail.port, timeout=timeout)
        host.set_debuglevel(int(self.mail.debug))
        if self.mail.use_tls:
            host.starttls(context=context)
        if self.mail.username and self.mail.password:
            host.login(self.mail.username, self.mail.password)
        return host


def _saved() -> organization_settings.MailSettings | None:
    with db.session.no_autoflush:
        return organization_settings.mail_settings(
            db.session, secret_key=current_app.config.get("SECRET_KEY"))


def default_sender() -> str | tuple[str, str] | None:
    """The sender of every message: an address, or ``"name" <address>``.

    The display name is quoted (RFC 5322) and kept on one line, so a legal name
    such as «Talleres Norte, S.L.» never splits into two addresses and a line
    break can never add a header. Flask-Mail parses the value again and encodes
    a name with accents itself.
    """
    saved = _saved()
    name = organization_settings.identity(db.session).name
    if saved is not None:
        address, name = saved.sender_email, saved.sender_name or name
    else:
        address = current_app.config.get("MAIL_DEFAULT_SENDER")
    if not address or not isinstance(address, str) or not name or "<" in address:
        return address
    return f'"{quote(" ".join(name.split()))}" <{address}>'


def effective_state() -> MailState:
    """The saved server, else the installation's, with the application's switches."""
    base = current_app.extensions["mail"]
    saved = _saved()
    if saved is None:
        server, port, use_tls, use_ssl = base.server, base.port, base.use_tls, base.use_ssl
        username, password = base.username, base.password
    else:
        if saved.password_unreadable and saved.username:
            logger.error("The saved mail password cannot be decrypted: SECRET_KEY has changed. "
                         "Type it again in Administración › Configuración.")
            raise UnreadableMailPassword()
        server, port, use_tls, use_ssl = saved.server, saved.port, saved.use_tls, saved.use_ssl
        username, password = saved.username, saved.password
    return MailState(
        server=server, port=port, use_tls=use_tls, use_ssl=use_ssl,
        username=username, password=password, default_sender=default_sender(),
        debug=base.debug, max_emails=base.max_emails, suppress=base.suppress,
        ascii_attachments=base.ascii_attachments,
    )


def connection() -> TimedConnection:
    """A connection to the effective server, for ``SettingsMail.connect``."""
    return TimedConnection(effective_state())
