"""Satisfaction targets: thin, CSRF-protected adapters over the service."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from ..extensions import db
from ..forms import SatisfactionTargetForm, person_choices
from ..models import IndicadorSatisfaccion
from ..services import crud, people, satisfaction_targets as targets
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from .people_routes import form_data, saved

bp = Blueprint('satisfaction_targets', __name__, url_prefix='/metas-satisfaccion')
FORM_FIELDS = tuple(f.name for f in targets.SPEC.fields)


@bp.get('/')
@login_required
@require_permission('read', 'satisfaction_targets')
def list_targets():
    actor = current_actor()
    persons = people.list_(db.session, actor)
    chosen = {}
    indicator = request.args.get('indicador', '')
    if indicator in IndicadorSatisfaccion.__members__:
        chosen['indicador'] = indicator
    retired = request.args.get('retirada', '')
    if retired in ('1', '0'):
        chosen['retirada'] = retired == '1'
    person = request.args.get('responsable_id', type=int)
    if person in {p.id for p in persons}:
        chosen['responsable_id'] = person
    page, per_page = crud.page_bounds(request.args.get('page', 1, type=int),
        request.args.get('per_page', crud.DEFAULT_PER_PAGE, type=int))
    rows, total = targets.list_page(db.session, actor, **chosen, page=page, per_page=per_page)
    return render_template('satisfaction_targets/list.html', rows=rows, total=total,
        page=page, per_page=per_page, chosen=chosen, persons=persons,
        names={p.id: p.nombre for p in persons}, indicators=IndicadorSatisfaccion)


def _form(found=None):
    actor = current_actor()
    form = SatisfactionTargetForm(obj=found)
    form.responsable_id.choices = person_choices(people.choices(
        db.session, actor, include=found.responsable_id if found else None))
    # SelectField stores member names, not enum labels.
    if request.method == 'GET' and found:
        form.indicador.data = found.indicador.name
        form.sentido.data = found.sentido.name
    return form


@bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'satisfaction_targets')
def new_target():
    form = _form()
    if form.validate_on_submit() and (row := saved(lambda: targets.create(
            db.session, current_actor(), form_data(form, FORM_FIELDS)))):
        flash('Meta de satisfacción registrada.', 'success')
        return redirect(url_for('satisfaction_targets.edit_target', target_id=row.id))
    return render_template('satisfaction_targets/form.html', form=form, target=None)


@bp.route('/<int:target_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'satisfaction_targets')
def edit_target(target_id):
    row = targets.get(db.session, current_actor(), target_id)
    form = _form(row)
    if form.validate_on_submit() and saved(lambda: targets.update(
            db.session, current_actor(), target_id, form_data(form, FORM_FIELDS))):
        flash('Meta de satisfacción actualizada.', 'success')
        return redirect(url_for('satisfaction_targets.list_targets'))
    return render_template('satisfaction_targets/form.html', form=form, target=row)
