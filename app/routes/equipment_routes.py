"""Thin equipment and immutable calibration-history web adapters."""
import os

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_file, url_for)
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import EquipoMedicionForm, ComprobacionEquipoForm, person_choices
from ..services import crud, document_files, equipment, equipment_certificates, people
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from .auditoria_routes import committed
from .people_routes import form_data, saved

bp = Blueprint('equipment', __name__, url_prefix='/equipos')
RESOURCE = 'measuring_equipment'
MASTER_FIELDS = tuple(field.name for field in equipment.EQUIPMENT_SPEC.fields)
CHECK_FIELDS = tuple(field.name for field in equipment.CHECK_SPEC.fields if field.name != 'equipo_id')
LABELS = dict(apto='Apto', no_apto='No apto · fuera de servicio',
              vencido='Vencido', sin_comprobar='Sin comprobar', retirado='Retirado')


def _paging():
    return crud.page_bounds(request.args.get('page', 1, type=int),
                            request.args.get('per_page', 20, type=int))


@bp.get('/')
@login_required
@require_permission('read', RESOURCE)
def list_equipment():
    page, per_page = _paging()
    code = request.args.get('codigo', '')
    items, total = equipment.equipment.list_page(
        db.session, current_actor(), codigo=code, page=page, per_page=per_page)
    states = {item.id: LABELS[equipment.status(db.session, item, today=local_today())] for item in items}
    return render_template('equipment/list.html', items=items, states=states,
                           codigo=code, page=page, per_page=per_page, total=total)


def _master_form(item=None):
    form = EquipoMedicionForm(obj=item)
    form.responsable_id.choices = person_choices(people.choices(
        db.session, current_actor(), **({'include': item.responsable_id} if item else {})))
    return form


@bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', RESOURCE)
def new_equipment():
    form = _master_form()
    if form.validate_on_submit() and (item := saved(lambda: equipment.equipment.create(
            db.session, current_actor(), form_data(form, MASTER_FIELDS)))):
        flash('Equipo registrado.', 'success')
        return redirect(url_for('equipment.show_equipment', equipment_id=item.id))
    return render_template('equipment/form.html', form=form, title='Nuevo equipo')


@bp.get('/<int:equipment_id>')
@login_required
@require_permission('read', RESOURCE)
def show_equipment(equipment_id):
    item = equipment.equipment.get(db.session, current_actor(), equipment_id)
    page, per_page = _paging()
    checks, total = equipment.checks.list_page(db.session, current_actor(), equipo_id=item.id,
                                               page=page, per_page=per_page)
    owners = people.names(db.session, current_actor(), [item.responsable_id])
    return render_template('equipment/show.html', item=item, checks=checks,
        state=LABELS[equipment.status(db.session, item, today=local_today())],
        owners=owners, page=page, per_page=per_page, total=total,
        standard_uses=equipment.checks.list_(db.session, current_actor(), patron_id=item.id))


@bp.route('/<int:equipment_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', RESOURCE)
def edit_equipment(equipment_id):
    item = equipment.equipment.get(db.session, current_actor(), equipment_id)
    form = _master_form(item)
    if form.validate_on_submit() and saved(lambda: equipment.equipment.update(
            db.session, current_actor(), item.id, form_data(form, MASTER_FIELDS))):
        flash('Equipo actualizado.', 'success')
        return redirect(url_for('equipment.show_equipment', equipment_id=item.id))
    return render_template('equipment/form.html', form=form, title='Editar equipo')


@bp.post('/<int:equipment_id>/eliminar')
@login_required
@require_permission('delete', RESOURCE)
def delete_equipment(equipment_id):
    if committed(lambda: equipment.equipment.delete(db.session, current_actor(), equipment_id)):
        return redirect(url_for('equipment.list_equipment'))
    return redirect(url_for('equipment.show_equipment', equipment_id=equipment_id))


@bp.route('/<int:equipment_id>/comprobaciones/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', RESOURCE)
def new_check(equipment_id):
    item = equipment.equipment.get(db.session, current_actor(), equipment_id)
    form = ComprobacionEquipoForm()
    form.patron_id.choices = [('', 'Sin equipo patrón')] + [
        (candidate.id, candidate.codigo + ' · ' + candidate.nombre)
        for candidate in equipment.equipment.list_(db.session, current_actor())
        if candidate.id != item.id]
    if form.validate_on_submit():
        stored = written = None

        def create_check():
            nonlocal stored
            upload = form.certificate_file.data
            if upload and upload.filename:
                stored = equipment_certificates.store(current_app.config['DOCUMENT_STORAGE_DIR'],
                    upload.stream, upload.filename, max_bytes=current_app.config['DOCUMENT_MAX_BYTES'])
            return equipment.checks.create(db.session, current_actor(),
                {'equipo_id': item.id} | form_data(form, CHECK_FIELDS),
                today=local_today(), certificate=stored)

        try:
            written = saved(create_check)
        finally:
            if written is None:
                db.session.rollback()
                if stored is not None:
                    document_files.remove(equipment_certificates.storage(
                        current_app.config['DOCUMENT_STORAGE_DIR']), stored.stored_name)
        if written is not None:
            flash('Comprobación registrada. El estado del equipo se ha recalculado.', 'success')
            return redirect(url_for('equipment.show_equipment', equipment_id=item.id))
    return render_template('equipment/form.html', form=form,
                           title='Registrar comprobación · ' + item.codigo,
                           certificate_max_size=document_files.human_size(min(
                               current_app.config['DOCUMENT_MAX_BYTES'], equipment_certificates.MAX_BYTES)))


@bp.get('/comprobaciones/<int:check_id>')
@login_required
@require_permission('read', RESOURCE)
def show_check(check_id):
    check = equipment.checks.get(db.session, current_actor(), check_id)
    return render_template('equipment/check.html', check=check)


@bp.get('/comprobaciones/<int:check_id>/certificado')
@login_required
@require_permission('read', RESOURCE)
def download_certificate(check_id):
    certificate = equipment_certificates.get(db.session, current_actor(), check_id)
    try:
        handle = document_files.open_stored(equipment_certificates.storage(
            current_app.config['DOCUMENT_STORAGE_DIR']), certificate.attachment_path)
    except (ValueError, FileNotFoundError):
        abort(404)
    try:
        size = os.fstat(handle.fileno()).st_size
        response = send_file(handle, mimetype=document_files.PDF, conditional=False,
                             etag=certificate.attachment_sha256, max_age=None)
        response.content_length = size
        response.headers['Content-Disposition'] = document_files.content_disposition(
            certificate.attachment_name)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response.make_conditional(request, accept_ranges=True, complete_length=size)
    except BaseException:
        handle.close()
        raise
