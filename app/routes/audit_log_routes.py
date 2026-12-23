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

"""Audit log screen: a read-only, paged and filterable view of the append-only log."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, render_template, request
from flask_login import login_required

from ..extensions import db
from ..services import audit, audit_log, crud
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor

bp = Blueprint('audit_log', __name__, url_prefix='/registro-auditoria')

_MIN_YEAR, _MAX_YEAR = 1900, 2200


def _timezone() -> ZoneInfo:
    return ZoneInfo(current_app.config['APP_TIMEZONE'])


@bp.app_template_filter('audit_time')
def audit_time(moment: datetime | None) -> str:
    """The instant in the application's timezone; naive values are UTC."""
    if moment is None:
        return '—'
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(_timezone()).strftime('%d/%m/%Y %H:%M:%S')


def _day(name: str) -> date | None:
    """The query value as a date, or ``None`` when blank, malformed or absurd."""
    try:
        day = date.fromisoformat(request.args.get(name, ''))
    except ValueError:
        return None
    return day if _MIN_YEAR <= day.year <= _MAX_YEAR else None


@bp.get('/')
@login_required
@require_permission('read', 'audit_log')
def list_entries():
    actor, session = current_actor(), db.session
    entity_types = audit_log.entity_types(session, actor)
    users = audit_log.actors(session, actor)
    chosen = {}
    if (entity_type := request.args.get('entity_type', '')) in entity_types:
        chosen['entity_type'] = entity_type
    if (entity_id := request.args.get('entity_id', type=int)) is not None:
        chosen['entity_id'] = entity_id
    if (user := request.args.get('actor_user_id', type=int)) in {u for u, _ in users}:
        chosen['actor_user_id'] = user
    if (action := request.args.get('action', '')) in audit.ACTIONS:
        chosen['action'] = action
    for name in ('date_from', 'date_to'):
        if (day := _day(name)) is not None:
            chosen[name] = day
    page, per_page = crud.page_bounds(request.args.get('page', 1, type=int),
        request.args.get('per_page', crud.DEFAULT_PER_PAGE, type=int))
    rows, total = audit_log.list_page(session, actor, **chosen, tz=_timezone(),
        page=page, per_page=per_page)
    return render_template('audit_log/list.html', rows=rows, total=total, page=page,
        per_page=per_page, chosen=chosen, entity_types=entity_types, users=users,
        actions=sorted(audit.ACTIONS),
        query={k: (v.isoformat() if isinstance(v, date) else v) for k, v in chosen.items()})


@bp.get('/<int:entry_id>')
@login_required
@require_permission('read', 'audit_log')
def show_entry(entry_id):
    entry = audit_log.get(db.session, current_actor(), entry_id)
    return render_template('audit_log/detail.html', entry=entry,
        changes=audit_log.changes(entry))
