"""Spanish awareness screens; all writes go through the aggregate service."""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from wtforms import SelectMultipleField

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import AwarenessForm, AwarenessResultForm, BaseForm, person_choices, CHOOSE_PERSON
from ..models import AwarenessState, DocumentRevision
from ..services import awareness, crud, people
from ..services.errors import ValidationError
from ..utils.permissions import require_permission
from ..utils.web_actor import REASON_FIELD, current_actor
from .auditoria_routes import committed
from .people_routes import all_roles, form_data, saved

bp = Blueprint('awareness', __name__, url_prefix='/sensibilizacion')
FORM_FIELDS = tuple(f.name for f in awareness.SPEC.fields) + ('attendee_ids', 'revision_ids', 'role_ids')
RESULT_FIELDS = ('result', 'method', 'reinforcement_action')


def _check_form(form):
    """Never silently drop lifecycle fields, files or non-form request bodies."""
    if request.method != 'POST':
        return
    if request.files or ((set(request.form) - set(form._fields) - {REASON_FIELD})) or (
            request.get_data(cache=True) and request.mimetype not in
            ('application/x-www-form-urlencoded', 'multipart/form-data')):
        abort(400)
    for key in request.form:
        values = request.form.getlist(key)
        if key != REASON_FIELD and len(values) > 1 and not isinstance(form[key], SelectMultipleField):
            abort(400)


def _draft(row):
    try:
        awareness.require_draft(row)
    except ValidationError as error:
        flash(error.message, 'danger')
        return redirect(url_for('awareness.show_session', session_id=row.id))
    return None


def _form(row=None):
    form = AwarenessForm(obj=row)
    actor = current_actor()
    offered = people.list_(db.session, actor)
    held = set(row.attendee_ids) | {row.presenter_id} if row else set()
    offered = [p for p in offered if p.activo or p.id in held]
    form.presenter_id.choices = person_choices(offered, CHOOSE_PERSON)
    form.attendee_ids.choices = [(p.id, p.nombre) for p in offered]
    # Like read confirmations, show identifiers only, not protected draft content.
    revisions = db.session.execute(db.select(DocumentRevision.id, DocumentRevision.document_id,
        DocumentRevision.numero).order_by(DocumentRevision.document_id, DocumentRevision.numero))
    form.revision_ids.choices = [(r.id, f'Documento n.º {r.document_id} · Revisión {r.numero} (id {r.id})')
                                 for r in revisions]
    form.role_ids.choices = [(role.id_rol, role.rol) for role in all_roles(actor)]
    if request.method == 'GET' and row is None:
        form.fecha.data = local_today()
    return form


@bp.get('/')
@login_required
@require_permission('read', 'awareness')
def list_sessions():
    filters = dict(state=request.args.get('state'), presenter_id=request.args.get('presenter_id', type=int))
    if filters['state'] not in AwarenessState.__members__:
        filters['state'] = None
    if filters['presenter_id'] not in {p.id for p in people.list_(db.session, current_actor())}:
        filters['presenter_id'] = None
    page, per_page = crud.page_bounds(request.args.get('page', 1, type=int),
                                      request.args.get('per_page', crud.DEFAULT_PER_PAGE, type=int))
    rows, total = awareness.list_page(db.session, current_actor(), **filters, page=page, per_page=per_page)
    return render_template('awareness/list.html', sessions=rows, filters=filters, states=AwarenessState,
        people=people.list_(db.session, current_actor()), page=page, per_page=per_page, total=total,
        names=people.names(db.session, current_actor(), [r.presenter_id for r in rows]))


@bp.get('/estado')
@login_required
@require_permission('read', 'awareness')
def coverage():
    filters = dict(status=request.args.get('status'), reason=request.args.get('reason'))
    if filters['status'] not in awareness.COVERAGE_STATES:
        filters['status'] = None
    if filters['reason'] not in awareness.COVERAGE_REASONS:
        filters['reason'] = None
    period = current_app.config['AWARENESS_PERIOD_MONTHS']
    rows = awareness.coverage(db.session, current_actor(), today=local_today(),
                              period_months=period, **filters)
    return render_template('awareness/coverage.html', rows=rows, filters=filters,
                           states=awareness.COVERAGE_STATES, reasons=awareness.COVERAGE_REASONS,
                           period_months=period)


@bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'awareness')
def new_session():
    return _edit()


@bp.route('/<int:session_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'awareness')
def edit_session(session_id):
    row = awareness.get(db.session, current_actor(), session_id)
    return _draft(row) or _edit(row)


def _edit(row=None):
    form = _form(row)
    _check_form(form)
    if form.validate_on_submit():
        data = form_data(form, FORM_FIELDS)
        found = saved(lambda: awareness.create(db.session, current_actor(), data) if row is None else
                      awareness.update(db.session, current_actor(), row.id, data))
        if found:
            flash('Sesión de sensibilización guardada.', 'success')
            return redirect(url_for('awareness.show_session', session_id=found.id))
    return render_template('awareness/form.html', form=form, session=row)


@bp.get('/<int:session_id>')
@login_required
@require_permission('read', 'awareness')
def show_session(session_id):
    row = awareness.get(db.session, current_actor(), session_id)
    return render_template('awareness/show.html', session=row, topics=awareness.TOPICS,
        action_form=BaseForm(), result_form=AwarenessResultForm(),
        names=people.names(db.session, current_actor(), row.attendee_ids + [row.presenter_id]))


@bp.route('/<int:session_id>/resultados/<int:person_id>', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'awareness')
def result(session_id, person_id):
    row = awareness.get(db.session, current_actor(), session_id)
    if response := _draft(row):
        return response
    attendee = next((a for a in row.attendees if a.persona_id == person_id), None)
    if attendee is None:
        abort(404)
    form = AwarenessResultForm(obj=attendee)
    if request.method == 'GET':
        form.result.data = attendee.result.name if attendee.result else 'comprende'
        form.method.data = attendee.method.name if attendee.method else 'pregunta'
    _check_form(form)
    if form.validate_on_submit() and saved(lambda: awareness.update(db.session, current_actor(), row.id,
            {'results': {str(person_id): form_data(form, RESULT_FIELDS)}})):
        flash('Resultado guardado.', 'success')
        return redirect(url_for('awareness.show_session', session_id=row.id))
    return render_template('awareness/form.html', form=form, session=row, result_person=person_id)


@bp.post('/<int:session_id>/cerrar')
@login_required
@require_permission('update', 'awareness')
def close_session(session_id):
    form = BaseForm()
    _check_form(form)
    if form.validate_on_submit() and committed(lambda: awareness.close(db.session, current_actor(), session_id)):
        flash('Sesión cerrada. Su contenido queda inmutable.', 'success')
    return redirect(url_for('awareness.show_session', session_id=session_id))


@bp.post('/<int:session_id>/eliminar')
@login_required
@require_permission('delete', 'awareness')
def delete_session(session_id):
    form = BaseForm()
    _check_form(form)
    if form.validate_on_submit() and committed(lambda: awareness.delete(db.session, current_actor(), session_id)):
        flash('Borrador eliminado.', 'success')
        return redirect(url_for('awareness.list_sessions'))
    return redirect(url_for('awareness.show_session', session_id=session_id))
