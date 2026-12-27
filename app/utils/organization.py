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

"""The company's identity in templates (S4 of ``company-settings``).

Every template gets ``organization`` (an ``organization_settings.Identity``) and
``organization_logo_url``; PDFs call ``organization_logo_data_uri()``, because
WeasyPrint reads only the static folder. The identity is read once per
application context and falls back to the generic look when the database
cannot answer, so an error page never fails because of it.
"""

from __future__ import annotations

import base64
import logging

from flask import Flask, current_app, g, has_request_context, url_for
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..services import document_files, organization_settings
from ..services.organization_settings import Identity

logger = logging.getLogger(__name__)


def current_identity() -> Identity:
    """The identity for this application context, read at most once."""
    if "organization_identity" not in g:
        try:
            with db.session.no_autoflush:
                g.organization_identity = organization_settings.identity(db.session)
        except SQLAlchemyError:
            logger.exception("The organization identity could not be read")
            g.organization_identity = organization_settings.NO_IDENTITY
    return g.organization_identity


def logo_url(identity: Identity) -> str | None:
    """The public logo route, versioned by the stored name so browsers refresh it.

    ``None`` outside a request: background jobs render PDFs and e-mails with only
    an application context, where no URL can be built, and inline the logo instead.
    """
    if not identity.logo or not has_request_context():
        return None
    return url_for("settings.logo", v=identity.logo)


def logo_data_uri(identity: Identity) -> str | None:
    """The logo inlined as a ``data:`` URI, or ``None`` without a readable logo."""
    if not identity.logo:
        return None
    directory = organization_settings.logo_directory(current_app.config["DOCUMENT_STORAGE_DIR"])
    try:
        with document_files.open_stored(directory, identity.logo) as handle:
            content = handle.read(organization_settings.LOGO_MAX_BYTES + 1)
    except (OSError, ValueError):
        logger.warning("The organization logo %s could not be read", identity.logo)
        return None
    return f"data:{identity.logo_type};base64,{base64.b64encode(content).decode('ascii')}"


def register(app: Flask) -> None:
    """Expose the identity to every template."""

    @app.context_processor
    def organization() -> dict[str, object]:
        identity = current_identity()
        return {"organization": identity, "organization_logo_url": logo_url(identity)}

    app.jinja_env.globals["organization_logo_data_uri"] = (
        lambda: logo_data_uri(current_identity())
    )
