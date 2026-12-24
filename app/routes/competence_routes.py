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

"""Competence screens (ISO 9001 clause 7.2): thin adapters over ``services.competence``.

Two registers under ``/competencias``: the competence each role requires
(``/requisitos/``, filtered by role) and the competence each person has
demonstrated, whose forms are reached from the person's page and return there.
``/matriz`` compares both for every role and its active holders, against
today in the application's time zone. Every role reads; administrators and
auditors create and edit; administrators delete (policy ``COMPETENCE``,
decision Q1 of ``qms-people``).

Certificates (D16 of ``quality-hardening``): a record's edit page lists its files and takes new
ones (administrators and auditors); every role reads and downloads them, and administrators
delete them with a reason. Files are kept by ``services.competence`` in the certificates'
subdirectory of the document storage and served as downloads, never rendered by the browser.

A service ``ValidationError`` or ``Conflict`` is rolled back and flashed on the
re-rendered form, which keeps what was typed. A refused delete (a requirement
that records cite, or any other ``Conflict``) is rolled back and flashed. Other
domain errors reach the global handlers (an unknown id is a 404, a policy
refusal redirects to the dashboard).
"""

import logging
import os

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for,
)
from flask.typing import ResponseReturnValue
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import (
    NO_ROLE, CompetenceRecordForm, CompetenceRequirementForm, person_choices,
    requirement_choices, role_choices, training_choices,
)
from ..models import CompetenceRecord, CompetenceRequirement
from ..services import competence, document_files, people, training
from ..services.actor import Actor
from ..services.errors import Conflict, ValidationError
from ..utils.permissions import require_permission
from ..utils.web_actor import current_actor
from .people_routes import all_roles, form_data, requirement_labels, saved

bp = Blueprint('competence', __name__, url_prefix='/competencias')
logger = logging.getLogger(__name__)

REQUIREMENT_FIELDS = ('rol_id', 'tipo', 'descripcion', 'criterio')
RECORD_FIELDS = (
    'requisito_id', 'evidencia', 'capacitacion_id', 'fecha_obtencion', 'fecha_caducidad',
    'evaluacion_eficacia', 'fecha_evaluacion', 'evaluador_id',
)


# -- requirements per role ------------------------------------------------------


def _requirement_form(
    actor: Actor, requirement: CompetenceRequirement | None = None
) -> CompetenceRequirementForm:
    """The requirement form with every role to choose from."""
    form = CompetenceRequirementForm(obj=requirement)
    form.rol_id.choices = [NO_ROLE, *role_choices(all_roles(actor))]
    if requirement is not None and request.method == 'GET':
        form.tipo.data = requirement.tipo.name  # the select uses member names
    return form


@bp.route('/requisitos/', methods=['GET'])
@login_required
@require_permission('read', 'competence')
def list_requirements() -> ResponseReturnValue:
    actor = current_actor()
    rol_id = request.args.get('rol_id', type=int)
    roles = all_roles(actor)
    role_names = {role.id_rol: role.rol for role in roles}
    found = sorted(competence.requirements.list_(db.session, actor, rol_id=rol_id),
                   key=lambda r: (role_names.get(r.rol_id, '').casefold(), r.id))
    return render_template('competence/requirements.html', requirements=found, roles=roles,
                           role_names=role_names, rol_id=rol_id)


@bp.route('/requisitos/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'competence')
def new_requirement() -> ResponseReturnValue:
    actor = current_actor()
    form = _requirement_form(actor)
    created = form.validate_on_submit() and saved(
        lambda: competence.requirements.create(db.session, actor,
                                               form_data(form, REQUIREMENT_FIELDS))
    )
    if created:
        flash('Requisito de competencia creado exitosamente', 'success')
        return redirect(url_for('competence.list_requirements', rol_id=created.rol_id))
    return render_template('competence/form.html', form=form, requirement=None)


@bp.route('/requisitos/<int:requirement_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'competence')
def edit_requirement(requirement_id: int) -> ResponseReturnValue:
    actor = current_actor()
    requirement = competence.requirements.get(db.session, actor, requirement_id)
    form = _requirement_form(actor, requirement)
    updated = form.validate_on_submit() and saved(
        lambda: competence.requirements.update(db.session, actor, requirement_id,
                                               form_data(form, REQUIREMENT_FIELDS))
    )
    if updated:
        flash('Requisito de competencia actualizado exitosamente', 'success')
        return redirect(url_for('competence.list_requirements', rol_id=updated.rol_id))
    return render_template('competence/form.html', form=form,
                           requirement=requirement)


@bp.route('/requisitos/<int:requirement_id>/eliminar', methods=['POST'])
@login_required
@require_permission('delete', 'competence')
def delete_requirement(requirement_id: int) -> ResponseReturnValue:
    """Delete a requirement; one that records cite stays, with a flash saying why."""
    try:
        competence.requirements.delete(db.session, current_actor(), requirement_id)
        db.session.commit()
    except Conflict as error:
        db.session.rollback()
        flash(error.message, 'danger')
    else:
        flash('Requisito de competencia eliminado exitosamente', 'success')
    return redirect(url_for('competence.list_requirements'))


@bp.route('/matriz', methods=['GET'])
@login_required
@require_permission('read', 'competence')
def matrix() -> ResponseReturnValue:
    """Required versus demonstrated competence, optionally for one role."""
    actor = current_actor()
    rol_id = request.args.get('rol_id', type=int)
    groups = competence.matrix(db.session, actor, rol_id=rol_id, today=local_today())
    return render_template('competence/matrix.html', groups=groups, roles=all_roles(actor),
                           rol_id=rol_id)


# -- records of a person ----------------------------------------------------------


def _record_form(actor: Actor, record: CompetenceRecord | None = None) -> CompetenceRecordForm:
    """The record form; the evaluator select keeps the stored one even when inactive."""
    form = CompetenceRecordForm(obj=record)
    form.requisito_id.choices = requirement_choices(requirement_labels(actor))
    form.capacitacion_id.choices = training_choices(training.list_(db.session, actor))
    form.evaluador_id.choices = person_choices(people.choices(
        db.session, actor, include=record.evaluador_id if record is not None else None))
    if record is not None and request.method == 'GET':
        form.evaluacion_eficacia.data = record.evaluacion_eficacia.name
    return form


@bp.route('/personas/<int:person_id>/nueva', methods=['GET', 'POST'])
@login_required
@require_permission('create', 'competence')
def new_record(person_id: int) -> ResponseReturnValue:
    actor = current_actor()
    person = people.get(db.session, actor, person_id)
    form = _record_form(actor)
    if form.validate_on_submit() and saved(
        lambda: competence.records.create(
            db.session, actor, form_data(form, RECORD_FIELDS) | {'persona_id': person_id})
    ):
        flash('Competencia registrada exitosamente', 'success')
        return redirect(url_for('people.show_person', person_id=person_id))
    return render_template('competence/form.html', form=form, person=person,
                           record=None)


@bp.route('/<int:record_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', 'competence')
def edit_record(record_id: int) -> ResponseReturnValue:
    actor = current_actor()
    record = competence.records.get(db.session, actor, record_id)
    person_id = record.persona_id
    person = people.get(db.session, actor, person_id)
    form = _record_form(actor, record)
    if form.validate_on_submit() and saved(
        lambda: competence.records.update(db.session, actor, record_id,
                                          form_data(form, RECORD_FIELDS))
    ):
        flash('Competencia actualizada exitosamente', 'success')
        return redirect(url_for('people.show_person', person_id=person_id))
    return render_template('competence/form.html', form=form, person=person,
                           record=record, accept=document_files.CERTIFICATE_ACCEPT,
                           human_size=document_files.human_size,
                           max_size=document_files.human_size(min(
                               current_app.config['DOCUMENT_MAX_BYTES'],
                               competence.CERTIFICATE_MAX_BYTES)))


@bp.route('/<int:record_id>/eliminar', methods=['POST'])
@login_required
@require_permission('delete', 'competence')
def delete_record(record_id: int) -> ResponseReturnValue:
    """Delete a record; a refused delete is flashed on the person's page."""
    actor = current_actor()
    person_id = competence.records.get(db.session, actor, record_id).persona_id
    try:
        competence.records.delete(db.session, actor, record_id)
        db.session.commit()
    except Conflict as error:
        db.session.rollback()
        flash(error.message, 'danger')
    else:
        flash('Competencia eliminada exitosamente', 'success')
    return redirect(url_for('people.show_person', person_id=person_id))


# -- certificates of a record -------------------------------------------------------


def _storage() -> str:
    return competence.certificate_storage(current_app.config['DOCUMENT_STORAGE_DIR'])


def _remove_file(stored_name: str) -> None:
    """Delete a stored file nothing references; a failure leaves it for the cleanup command."""
    try:
        document_files.remove(_storage(), stored_name)
    except OSError:
        logger.warning('Stored certificate %s could not be deleted; '
                       'flask cleanup-document-files will remove it.', stored_name)


@bp.route('/<int:record_id>/certificados', methods=['POST'])
@login_required
@require_permission('update', 'competence')
def upload_certificate(record_id: int) -> ResponseReturnValue:
    """Attach the uploaded ``file`` to a record as a certificate."""
    actor = current_actor()
    competence.records.get(db.session, actor, record_id)  # an unknown record is a 404
    back = redirect(url_for('competence.edit_record', record_id=record_id))
    upload = request.files.get('file')
    if upload is None or not upload.filename:
        flash('Selecciona un fichero.', 'danger')
        return back
    stored = None
    try:
        stored = competence.store_certificate(
            current_app.config['DOCUMENT_STORAGE_DIR'], upload.stream, upload.filename,
            max_bytes=current_app.config['DOCUMENT_MAX_BYTES'])
        competence.add_certificate(db.session, actor, record_id, stored)
    except BaseException as error:  # refused before the commit: nothing records the file
        db.session.rollback()
        if stored is not None:
            _remove_file(stored.stored_name)
        if isinstance(error, (ValidationError, Conflict)):
            flash(error.message, 'danger')
            return back
        raise
    try:
        db.session.commit()
    except BaseException:
        # The commit may have succeeded with its acknowledgement lost: keep the file.
        db.session.rollback()
        logger.error('The commit of a competence certificate failed; stored file %s is kept '
                     'for flask cleanup-document-files.', stored.stored_name)
        raise
    flash('Certificado adjuntado.', 'success')
    return back


@bp.route('/certificados/<int:certificate_id>', methods=['GET'])
@login_required
@require_permission('read', 'competence')
def download_certificate(certificate_id: int) -> ResponseReturnValue:
    """Send a certificate as a download, never rendered by the browser.

    The ETag is the file's SHA-256 and ranges are served from the size on disk.
    """
    certificate = competence.get_certificate(db.session, current_actor(), certificate_id)
    try:
        handle = document_files.open_stored(_storage(), certificate.attachment_path)
    except (ValueError, FileNotFoundError):
        logger.error('The stored file of competence certificate %s is missing or invalid.',
                     certificate_id)
        abort(404)
    try:
        size = os.fstat(handle.fileno()).st_size
        response = send_file(handle, mimetype=certificate.attachment_mime, conditional=False,
                             etag=certificate.attachment_sha256, max_age=None)
        response.content_length = size
        response.headers['Content-Disposition'] = document_files.content_disposition(
            certificate.attachment_name)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response.make_conditional(request, accept_ranges=True, complete_length=size)
    except BaseException:  # the response never took the handle over: close it here
        handle.close()
        raise


@bp.route('/certificados/<int:certificate_id>/eliminar', methods=['POST'])
@login_required
@require_permission('delete', 'competence')
def delete_certificate(certificate_id: int) -> ResponseReturnValue:
    """Delete a certificate (administrators, with a reason) and then its file."""
    actor = current_actor()
    record_id = competence.get_certificate(db.session, actor, certificate_id).competencia_id
    stored_name = competence.delete_certificate(db.session, actor, certificate_id)
    db.session.commit()
    _remove_file(stored_name)
    flash('Certificado eliminado.', 'success')
    return redirect(url_for('competence.edit_record', record_id=record_id))
