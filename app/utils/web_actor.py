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

"""Web adapter helper: the acting principal for the current request."""

from flask import has_request_context, request
from flask_login import current_user

from ..services.actor import Actor


REASON_FIELD = "motivo"


def current_actor() -> Actor:
    """Build the ``Actor`` for the logged-in user, on the ``web`` channel.

    A POST or DELETE may carry the reason of a delete: the form field ``motivo``
    (the ``delete_form`` macro asks for it) or, for the JSON API, the ``motivo`` key of
    the JSON body. It travels on the actor so every delete the request causes,
    cascaded children included, shares it.
    """
    return Actor.from_user(current_user, channel="web", reason=_posted_reason())


def _posted_reason() -> str | None:
    """The delete reason sent with this request, or None."""
    if not has_request_context() or request.method not in ("POST", "DELETE"):
        return None
    reason = request.form.get(REASON_FIELD)
    if reason is None:
        body = request.get_json(silent=True)
        reason = body.get(REASON_FIELD) if isinstance(body, dict) else None
    return reason if isinstance(reason, str) else None
