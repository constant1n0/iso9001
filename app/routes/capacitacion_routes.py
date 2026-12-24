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

from flask import Blueprint, render_template, redirect, url_for, flash, request
from ..audit_notifications import local_today
from ..forms import CapacitacionForm, person_choices
from ..extensions import db
from ..services import people, training
from ..services.errors import ValidationError
from flask_login import login_required
from ..utils.pdf import pdf_response, render_pdf
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from ..utils.web_args import date_arg

bp = Blueprint('capacitacion', __name__, url_prefix='/capacitaciones')

# The old free text ``evaluacion_final`` is never posted: the page shows it read-only (D16).
FORM_FIELDS = ('tema', 'fecha', 'personal', 'persona_id', 'duracion_horas', 'evaluacion_resultado',
               'fecha_evaluacion', 'evaluador_id', 'evaluacion_comentario')


def _form_data(form):
    """Whitelisted service payload taken from a validated form."""
    return {name: getattr(form, name).data for name in FORM_FIELDS}


def _saved(write):
    """Run a service write and commit it; on a refusal roll back and flash why.

    The route then shows the form again, keeping what the user typed.
    """
    try:
        write()
        db.session.commit()
    except ValidationError as error:
        db.session.rollback()
        flash(error.message, 'danger')
        return False
    return True


@bp.route('/', methods=['GET'])
@login_required
def listar_capacitaciones():
    actor = current_actor()
    capacitaciones = training.list_(
        db.session,
        actor,
        tema=request.args.get('tema'),
        fecha=date_arg('fecha'),
        personal=request.args.get('personal'),
    )
    personas = people.names(db.session, actor, (c.persona_id for c in capacitaciones))
    return render_template('capacitaciones/listar.html', capacitaciones=capacitaciones,
                           personas=personas)

@bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'training')
def nueva_capacitacion():
    actor = current_actor()
    form = CapacitacionForm()
    form.persona_id.choices = person_choices(people.choices(db.session, actor))
    form.evaluador_id.choices = person_choices(people.choices(db.session, actor))
    if form.validate_on_submit() and _saved(
        lambda: training.create(db.session, actor, _form_data(form), today=local_today())
    ):
        flash('Capacitación registrada exitosamente', 'success')
        return redirect(url_for('capacitacion.listar_capacitaciones'))
    return render_template('capacitaciones/nueva.html', form=form)

# Ruta para editar una capacitación
@bp.route('/editar/<int:id>', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'training')
def editar_capacitacion(id):
    """
    Carga el formulario de edición de una capacitación y guarda los cambios en la base de datos.
    """
    actor = current_actor()
    capacitacion = training.get(db.session, actor, id)
    form = CapacitacionForm(obj=capacitacion)
    form.persona_id.choices = person_choices(
        people.choices(db.session, actor, include=capacitacion.persona_id))
    form.evaluador_id.choices = person_choices(
        people.choices(db.session, actor, include=capacitacion.evaluador_id))
    if form.validate_on_submit() and _saved(
        lambda: training.update(db.session, actor, id, _form_data(form), today=local_today())
    ):
        flash('Capacitación actualizada exitosamente', 'success')
        return redirect(url_for('capacitacion.listar_capacitaciones'))
    return render_template('capacitaciones/editar.html', form=form, capacitacion=capacitacion)

# Ruta para eliminar una capacitación
@bp.route('/eliminar/<int:id>', methods=['POST'])
@login_required
def eliminar_capacitacion(id):
    """
    Elimina una capacitación de la base de datos.
    """
    training.delete(db.session, current_actor(), id)
    db.session.commit()
    flash('Capacitación eliminada exitosamente', 'success')
    return redirect(url_for('capacitacion.listar_capacitaciones'))

@bp.route('/exportar_pdf/<int:id>', methods=['GET'])
@login_required
def exportar_pdf(id):
    """
    Genera un PDF para un registro de capacitación específico usando su ID.
    """
    actor = current_actor()
    capacitacion = training.get(db.session, actor, id)
    evaluador = people.names(db.session, actor, [capacitacion.evaluador_id]).get(
        capacitacion.evaluador_id)
    return pdf_response(render_pdf('capacitaciones/pdf_template.html', capacitacion=capacitacion,
                                   evaluador=evaluador), f'capacitacion_{id}.pdf')
