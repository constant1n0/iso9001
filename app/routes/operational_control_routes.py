"""Thin web adapters for operational plans and immutable execution evidence."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import OperationalControlForm, OperationalControlExecutionForm, person_choices
from ..services import crud, nonconformities, people, operational_controls, process_operations
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from .auditoria_routes import committed
from .people_routes import form_data, saved

bp = Blueprint('operational_controls', __name__, url_prefix='/controles')
RESOURCE = 'operational_controls'
MASTER_FIELDS = tuple(field.name for field in operational_controls.SPEC.fields)
ENTRY_FIELDS = tuple(field.name for field in operational_controls.EXECUTION_SPEC.fields
                     if field.name != 'control_id')


def _paging():
    return crud.page_bounds(request.args.get('page', 1, type=int),
                            request.args.get('per_page', 20, type=int))


@bp.get('/')
@login_required
@require_permission('read', RESOURCE)
def list_items():
    page, per_page = _paging()
    selected = {key: request.args.get(key, '') for key in ('retirado', 'vencida')}
    selected = {key: value if value in ('0', '1') else '' for key, value in selected.items()}
    processes = process_operations.list_(db.session, current_actor())
    proceso_id = request.args.get('proceso_id', type=int)
    if proceso_id not in {p.id_proceso for p in processes}:
        proceso_id = None
    today = local_today()
    items, total = operational_controls.items.list_page(db.session, current_actor(),
        proceso_id=proceso_id, today=today,
        **{key: {'0': False, '1': True}.get(value) for key, value in selected.items()},
        page=page, per_page=per_page)
    late = {item.id: operational_controls.is_overdue(item, today=today) for item in items}
    return render_template('operational_controls/list.html', items=items, late=late,
        **selected, proceso_id=proceso_id, processes=processes,
        page=page, per_page=per_page, total=total)


def _master_form(item=None):
    form = OperationalControlForm(obj=item)
    form.responsable_id.choices = person_choices(people.choices(db.session, current_actor(),
        **({'include': item.responsable_id} if item else {})))
    processes = process_operations.list_(db.session, current_actor())
    form.proceso_id.choices = [(p.id_proceso, p.proceso) for p in processes]
    if item is None and request.method == 'GET':
        selected = request.args.get('proceso_id', type=int)
        if selected in {p.id_proceso for p in processes}:
            form.proceso_id.data = selected
    return form, processes


def _render_form(form, title, processes):
    # All available process references remain visible without client-side state.
    return render_template('operational_controls/form.html', form=form, title=title,
                           processes=processes)


@bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', RESOURCE)
def new_item():
    form, processes = _master_form()
    if form.validate_on_submit() and (item := saved(lambda: operational_controls.items.create(
            db.session, current_actor(), form_data(form, MASTER_FIELDS)))):
        flash('Control registrado.', 'success')
        return redirect(url_for('operational_controls.show_item', item_id=item.id))
    return _render_form(form, 'Nuevo control operacional', processes)


@bp.get('/<int:item_id>')
@login_required
@require_permission('read', RESOURCE)
def show_item(item_id):
    item = operational_controls.items.get(db.session, current_actor(), item_id)
    page, per_page = _paging()
    entries, total = operational_controls.executions.list_page(db.session, current_actor(),
        control_id=item.id, page=page, per_page=per_page)
    owners = people.names(db.session, current_actor(), [item.responsable_id])
    return render_template('operational_controls/show.html', item=item, entries=entries, owners=owners,
        late=operational_controls.is_overdue(item, today=local_today()),
        page=page, per_page=per_page, total=total)


@bp.route('/<int:item_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', RESOURCE)
def edit_item(item_id):
    item = operational_controls.items.get(db.session, current_actor(), item_id)
    form, processes = _master_form(item)
    if form.validate_on_submit() and saved(lambda: operational_controls.items.update(
            db.session, current_actor(), item.id, form_data(form, MASTER_FIELDS))):
        flash('Control actualizado.', 'success')
        return redirect(url_for('operational_controls.show_item', item_id=item.id))
    return _render_form(form, 'Editar control operacional', processes)


@bp.post('/<int:item_id>/eliminar')
@login_required
@require_permission('delete', RESOURCE)
def delete_item(item_id):
    if committed(lambda: operational_controls.items.delete(db.session, current_actor(), item_id)):
        return redirect(url_for('operational_controls.list_items'))
    return redirect(url_for('operational_controls.show_item', item_id=item_id))


@bp.route('/<int:item_id>/ejecuciones/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', RESOURCE)
def new_execution(item_id):
    item = operational_controls.items.get(db.session, current_actor(), item_id)
    form = OperationalControlExecutionForm()
    form.no_conformidad_id.choices = [('', '— Sin no conformidad —')] + [
        (nc.id, f'NC-{nc.id} · {nc.descripcion}')
        for nc in nonconformities.list_(db.session, current_actor())]
    if form.validate_on_submit() and saved(lambda: operational_controls.executions.create(
            db.session, current_actor(), {'control_id': item.id} | form_data(form, ENTRY_FIELDS),
            today=local_today())):
        flash('Ejecución registrada y próxima fecha actualizada.', 'success')
        return redirect(url_for('operational_controls.show_item', item_id=item.id))
    return _render_form(form, 'Registrar ejecución · ' + item.descripcion, [item.process])
