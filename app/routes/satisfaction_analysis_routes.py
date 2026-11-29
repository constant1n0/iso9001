"""Read-only satisfaction analysis with an explicit inclusive period selector."""
from datetime import date

from flask import Blueprint, flash, render_template, request
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..services import satisfaction_analysis
from ..services.errors import ValidationError
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor

bp = Blueprint('satisfaction_analysis', __name__, url_prefix='/analisis-satisfaccion')


@bp.get('/')
@login_required
@require_permission('read', 'customer_satisfaction')
def show_analysis():
    today = local_today()
    start = request.args.get('periodo_desde', date(today.year, 1, 1).isoformat())
    end = request.args.get('periodo_hasta', today.isoformat())
    result = None
    try:
        try:
            since, until = date.fromisoformat(start), date.fromisoformat(end)
        except ValueError:
            raise ValidationError('Las fechas del periodo deben tener formato AAAA-MM-DD.') from None
        result = satisfaction_analysis.analyse(db.session, current_actor(), since, until)
    except ValidationError as error:
        flash(error.message, 'danger')
    return render_template('satisfaction_analysis/show.html', result=result, start=start, end=end)
