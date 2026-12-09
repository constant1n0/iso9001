"""Leadership screens: thin adapters over the immutable 5.1 register."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import CHOOSE_PERSON, LeadershipAnnulmentForm, LeadershipForm, person_choices
from ..models import LEADERSHIP_SUBCLAUSES
from ..services import communication_log, leadership, management_reviews, quality_objectives
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from .people_routes import form_data, saved

bp = Blueprint('leadership', __name__, url_prefix='/liderazgo')


@bp.get('/')
@login_required
@require_permission('read', 'leadership')
def list_evidence():
    actor = current_actor()
    return render_template('leadership/list.html', rows=leadership.list_(
        db.session, actor, subclause=request.args.get('subclause'),
        person_id=request.args.get('person_id', type=int)),
        clauses=LEADERSHIP_SUBCLAUSES, label=leadership.clause_label,
        persons=leadership.filter_people(db.session, actor))


@bp.get('/alta-direccion')
@login_required
@require_permission('read', 'leadership')
def top_management():
    return render_template('leadership/management.html',
                           persons=leadership.top_management(db.session, current_actor()))


@bp.get('/cobertura')
@login_required
@require_permission('read', 'leadership')
def coverage():
    return render_template('leadership/coverage.html',
                           rows=leadership.coverage(db.session, current_actor()),
                           label=leadership.clause_label)


@bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'leadership')
def new_evidence():
    actor = current_actor()
    form = LeadershipForm()
    form.person_id.choices = person_choices(leadership.top_management(db.session, actor), CHOOSE_PERSON)
    form.review_ids.choices = [(row.id, f'Revisión #{row.id} · {row.fecha}')
                              for row in management_reviews.reviews.list_(db.session, actor)]
    form.communication_ids.choices = [(row.id, f'Comunicación #{row.id} · {row.evidence}')
                                     for row in communication_log.items.list_(db.session, actor)]
    form.objective_ids.choices = [(row.id, row.titulo)
                                 for row in quality_objectives.objectives.list_(db.session, actor)]
    if form.validate_on_submit():
        created = saved(lambda: leadership.create(db.session, actor,
            form_data(form, leadership.WRITABLE), today=local_today()))
        if created:
            flash('Evidencia registrada.', 'success')
            return redirect(url_for('leadership.show_evidence', evidence_id=created.id))
    return render_template('leadership/form.html', form=form, title='Registrar evidencia')


@bp.get('/<int:evidence_id>')
@login_required
@require_permission('read', 'leadership')
def show_evidence(evidence_id):
    return render_template('leadership/show.html',
        row=leadership.get(db.session, current_actor(), evidence_id),
        label=leadership.clause_label)


@bp.route('/<int:evidence_id>/anular', methods=['GET', 'POST'])
@login_required
@require_permission('delete', 'leadership')
def annul_evidence(evidence_id):
    actor = current_actor()
    row = leadership.get(db.session, actor, evidence_id)
    form = LeadershipAnnulmentForm()
    if form.validate_on_submit() and saved(lambda: leadership.annul(
            db.session, actor, evidence_id, form.reason.data)):
        flash('Evidencia anulada.', 'success')
        return redirect(url_for('leadership.show_evidence', evidence_id=row.id))
    return render_template('leadership/form.html', form=form, title='Anular evidencia')
