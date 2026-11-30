"""The two anonymous, read-only quality-policy endpoints (public-policy T1)."""
from types import SimpleNamespace

from flask import Blueprint, abort, render_template

from ..extensions import db, limiter
from ..models import EstadoRevision
from ..services import documents
from .document_routes import send_revision_attachment

bp = Blueprint('public_policy', __name__, url_prefix='/politica-calidad')


@bp.after_request
def prevent_caching(response):
    """Recheck publication and revision state on every request, including errors."""
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.get('', provide_automatic_options=False)
@limiter.limit('60 per minute')
def index():
    """Minimal public page; absence says nothing about internal documents."""
    return render_template('public/policy.html', policies=documents.public_policies(db.session))


@bp.get('/<int:document_id>/revisions/<int:revision_id>/attachment',
        provide_automatic_options=False)
@limiter.limit('60 per minute')
def attachment(document_id, revision_id):
    """Guessing ids never bypasses the same public eligibility query as the page."""
    rows = documents.public_policies(db.session, document_id=document_id, revision_id=revision_id)
    if not rows:
        abort(404)
    row = rows[0]
    revision = SimpleNamespace(**row, id=row['revision_id'], estado=EstadoRevision.vigente)
    return send_revision_attachment(revision, public=True)
