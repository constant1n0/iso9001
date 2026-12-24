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

"""QMS scope screens (ISO 9001 clause 4.3): adapters over ``qms_scope``.

Task OC-3 of ``organization-context``, under the policy resource
``organization_context``: every role reads every version; administrators and
auditors start, edit and delete drafts; administrators approve (decisions OC3
and OC4). The scope lives under ``/alcance`` (blueprint ``alcance``):

- The current version, or a note that there is none yet, with the draft linked;
  the history; and each version's page with the applicability table and the
  draft actions.
- "Nuevo borrador" takes the texts (the current version's on first view) and
  copies the current version's applicability; there is at most one draft, so
  asking for another goes to it.
- The draft form edits the texts and one row per catalogue requirement
  ("aplica" and its justification); a requirement that does not apply without a
  reason is refused on its row (``qms_scope.applicability_errors``) and nothing
  is written. A version stored with the 2015 codes shows them as it stored them;
  the form of a draft in that state shows the 2026 rows it will be converted to.
- Approving is for administrators (``qms_scope.may_approve``); deleting a draft
  is for its writers. Current and obsolete versions never change: their forms
  return to the version's page with the reason.
- A version also shows the processes it covers and the documents it cites (those the reader may
  read), its products and services and its sites as lines (D10 of ``quality-hardening``), and the
  history counts them. The draft form offers the pickers and one text box per list of lines, one
  line per row as ``nombre | descripción``; the free texts of old versions stay as they were.
- Every role exports a version as a PDF (task OC-4): ``/alcance/pdf`` the
  current one and ``/alcance/<id>/pdf`` any one, as ``alcance_sgc_v<N>.pdf``,
  with its approval, texts and applicability table, and the requirements that
  do not apply listed again at the end. Without a current version, or when the
  PDF cannot be rendered, the page it came from shows again with the reason.

A service ``ValidationError`` or ``Conflict`` is rolled back: on a form it
shows again with what was typed and the reason flashed, on a one-button action
it is flashed on the version's page. Dates come from ``local_today``.
"""

from typing import Any

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from flask_login import login_required

from ..audit_notifications import local_today
from ..extensions import db
from ..forms import AlcanceBorradorForm, AlcanceForm
from ..models import AlcanceSGC, EstadoAlcance
from ..services import documents, people, process_operations, qms_scope
from ..services.actor import Actor
from ..services.errors import PermissionDenied
from ..utils.pdf import pdf_response, render_pdf
from ..utils.permissions import can, require_permission
from ..utils.web_actor import current_actor
from .auditoria_routes import committed
from .people_routes import form_data, saved

scope_bp = Blueprint('alcance', __name__, url_prefix='/alcance')

RESOURCE = 'organization_context'
NO_CURRENT = 'No hay ninguna versión vigente del alcance.'
PDF_ERROR = 'Error al generar el PDF del alcance.'
LINE_LISTS = (qms_scope.PRODUCT_LINES, qms_scope.SITE_LINES)


def _version_page(scope_id: int) -> ResponseReturnValue:
    return redirect(url_for('alcance.show_version', scope_id=scope_id))


def _visible_documents(actor: Actor) -> dict[int, Any]:
    """The documents ``actor`` may read, by id (``documents``' rule: drafts only for
    administrators and auditors)."""
    if not can('read', 'documents'):
        return {}
    return {document.id: document for document in documents.list_(db.session, actor)}


def _covered(actor: Actor, alcance: AlcanceSGC) -> dict[str, Any]:
    """What a version covers, for its page and its PDF: the processes, the documents the
    reader may read and the lines."""
    visibles = _visible_documents(actor)
    return dict(procesos=alcance.procesos,
                documentos=[document for document in alcance.documentos if document.id in visibles],
                lineas=qms_scope.lines_of(db.session, alcance.id))


def _version(actor: Actor, alcance: AlcanceSGC, **context: Any) -> str:
    """A version's page: its data, the applicability table and the draft actions."""
    return render_template(
        'alcance/version.html', alcance=alcance,
        requisitos=qms_scope.applicability(db.session, actor, alcance.id),
        personas=people.names(db.session, actor, (alcance.aprobado_por_id,)),
        aprobable=alcance.estado is EstadoAlcance.borrador and qms_scope.may_approve(actor),
        **_covered(actor, alcance), **context)


def _parse_lines(text: str | None) -> list[dict[str, Any]]:
    """The lines typed in a box, one per row as ``nombre | descripción``; blank rows are skipped."""
    lines = []
    for row in (text or '').splitlines():
        if row.strip():
            name, _, description = row.partition('|')
            lines.append({'nombre': name.strip(), 'descripcion': description.strip() or None})
    return lines


def _format_lines(lines: list[dict[str, Any]]) -> str:
    """The lines as ``_parse_lines`` reads them."""
    return '\n'.join(f"{line['nombre']} | {line['descripcion']}" if line['descripcion']
                     else line['nombre'] for line in lines)


@scope_bp.route('/', methods=['GET'])
@login_required
@require_permission('read', RESOURCE)
def show_current() -> ResponseReturnValue:
    """The version in force, or a note that there is none; the draft is linked."""
    actor = current_actor()
    vigente = qms_scope.current(db.session, actor)
    borrador = qms_scope.draft(db.session, actor)
    if vigente is None:
        return render_template('alcance/none.html', borrador=borrador)
    return _version(actor, vigente, actual=True, borrador=borrador)


@scope_bp.route('/historial', methods=['GET'])
@login_required
@require_permission('read', RESOURCE)
def history() -> ResponseReturnValue:
    """Every version, the newest first."""
    actor = current_actor()
    versiones = qms_scope.history(db.session, actor)
    return render_template('alcance/history.html', versiones=versiones,
                           lineas={version.id: qms_scope.lines_of(db.session, version.id)
                                   for version in versiones},
                           personas=people.names(db.session, actor, (
                               version.aprobado_por_id for version in versiones)))


@scope_bp.route('/<int:scope_id>', methods=['GET'])
@login_required
@require_permission('read', RESOURCE)
def show_version(scope_id: int) -> ResponseReturnValue:
    actor = current_actor()
    return _version(actor, qms_scope.get(db.session, actor, scope_id))


# -- a version as a PDF ----------------------------------------------------------------


def _pdf(actor: Actor, alcance: AlcanceSGC, back: str) -> ResponseReturnValue:
    """``alcance`` as a PDF; one that cannot be rendered returns to ``back``.

    The template gets the version, its applicability (``requisitos``), the
    requirements that do not apply (``no_aplican``) and the approver's name.
    """
    requisitos = qms_scope.applicability(db.session, actor, alcance.id)
    try:
        pdf = render_pdf(
            'alcance/pdf_template.html', alcance=alcance, requisitos=requisitos,
            no_aplican=[r for r in requisitos if not r.aplica],
            personas=people.names(db.session, actor, (alcance.aprobado_por_id,)),
            **_covered(actor, alcance))
    except Exception:
        current_app.logger.exception('Error generating the QMS scope PDF')
        flash(PDF_ERROR, 'danger')
        return redirect(back)
    return pdf_response(pdf, f'alcance_sgc_v{alcance.version}.pdf')


@scope_bp.route('/pdf', methods=['GET'])
@login_required
@require_permission('read', RESOURCE)
def export_pdf() -> ResponseReturnValue:
    """The version in force as a PDF; without one, the scope page with the reason."""
    actor = current_actor()
    vigente = qms_scope.current(db.session, actor)
    if vigente is None:
        flash(NO_CURRENT, 'warning')
        return redirect(url_for('alcance.show_current'))
    return _pdf(actor, vigente, url_for('alcance.show_current'))


@scope_bp.route('/<int:scope_id>/pdf', methods=['GET'])
@login_required
@require_permission('read', RESOURCE)
def export_version_pdf(scope_id: int) -> ResponseReturnValue:
    """Any version as a PDF, a draft or an obsolete one included."""
    actor = current_actor()
    alcance = qms_scope.get(db.session, actor, scope_id)
    return _pdf(actor, alcance, url_for('alcance.show_version', scope_id=scope_id))


@scope_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', RESOURCE)
def new_draft() -> ResponseReturnValue:
    """Start a draft from the given texts, copying the current version's applicability."""
    actor = current_actor()
    borrador = qms_scope.draft(db.session, actor)
    if borrador is not None:
        flash(qms_scope.ONE_DRAFT, 'warning')
        return _version_page(borrador.id)
    vigente = qms_scope.current(db.session, actor)
    form = AlcanceForm(obj=vigente)
    if form.validate_on_submit() and (created := saved(lambda: qms_scope.new_draft(
            db.session, actor, form_data(form, qms_scope.TEXT_FIELDS)))):
        flash(f'Borrador del alcance creado (versión {created.version}).', 'success')
        return _version_page(created.id)
    return render_template('alcance/new.html', form=form, vigente=vigente)


def _posted_rows() -> dict[str, dict[str, Any]]:
    """The applicability the draft form posts: one row per catalogue requirement."""
    return {code: {'aplica': f'aplica-{code}' in request.form,
                   'justificacion': request.form.get(f'justificacion-{code}', '')}
            for code, _ in qms_scope.catalogue()}


@scope_bp.route('/<int:scope_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', RESOURCE)
def edit_draft(scope_id: int) -> ResponseReturnValue:
    """Edit a draft's texts and applicability in one form; other versions never change."""
    actor = current_actor()
    alcance = qms_scope.get(db.session, actor, scope_id)
    if alcance.estado is not EstadoAlcance.borrador:
        flash(qms_scope.IMMUTABLE, 'danger')
        return _version_page(scope_id)
    form = AlcanceBorradorForm(obj=alcance)
    visibles = _visible_documents(actor)
    form.procesos.choices = [(p.id_proceso, p.proceso) for p in sorted(
        process_operations.list_(db.session, actor),
        key=lambda process: (process.proceso.casefold(), process.id_proceso))]
    form.documentos.choices = [(document.id, f'{document.code} · {document.title}')
                               for document in visibles.values()]
    if request.method == 'GET':
        form.procesos.data = alcance.proceso_ids
        form.documentos.data = [i for i in alcance.documento_ids if i in visibles]
        stored_lines = qms_scope.lines_of(db.session, scope_id)
        form.lineas_productos_servicios.data = _format_lines(stored_lines[qms_scope.PRODUCT_LINES])
        form.lineas_centros.data = _format_lines(stored_lines[qms_scope.SITE_LINES])
    # The catalogue's rows only; a draft stored with 2015 codes shows its 2026 conversion.
    stored = qms_scope.applicability_for_edit(db.session, actor, scope_id)
    filas = {r.apartado: {'aplica': r.aplica, 'justificacion': r.justificacion or ''}
             for r in stored}
    errores: dict[str, str] = {}
    if request.method == 'POST':
        filas = _posted_rows()
        errores = qms_scope.applicability_errors(filas)

    def write() -> AlcanceSGC:
        data = form_data(form, qms_scope.TEXT_FIELDS) | {'aplicabilidad': filas}
        # The stored documents the reader may not read stay: the picker could not offer them.
        hidden = set(alcance.documento_ids) - set(visibles)
        data |= {qms_scope.PROCESSES: form.procesos.data,
                 qms_scope.DOCUMENTS: sorted(set(form.documentos.data) | hidden)}
        data |= {key: _parse_lines(getattr(form, key).data) for key in LINE_LISTS}
        return qms_scope.update_draft(db.session, actor, scope_id, data)

    if form.validate_on_submit() and not errores and saved(write):
        flash('Borrador del alcance actualizado.', 'success')
        return _version_page(scope_id)
    return render_template('alcance/form.html', form=form, alcance=alcance,
                           requisitos=stored, filas=filas, errores=errores)


@scope_bp.route('/<int:scope_id>/eliminar', methods=['POST'])
@login_required
@require_permission('update', RESOURCE)
def delete_draft(scope_id: int) -> ResponseReturnValue:
    """Delete a draft with its applicability (its writers: administrators and auditors)."""
    if committed(lambda: qms_scope.delete_draft(db.session, current_actor(), scope_id)):
        flash('Borrador del alcance eliminado.', 'success')
        return redirect(url_for('alcance.show_current'))
    return _version_page(scope_id)


@scope_bp.route('/<int:scope_id>/aprobar', methods=['POST'])
@login_required
@require_permission('update', RESOURCE)
def approve(scope_id: int) -> ResponseReturnValue:
    """Put a draft in force today; the current version becomes obsolete (administrators)."""
    actor = current_actor()
    if not qms_scope.may_approve(actor):
        raise PermissionDenied()
    if committed(lambda: qms_scope.approve(db.session, actor, scope_id, today=local_today())):
        version = qms_scope.get(db.session, actor, scope_id).version
        flash(f'Versión {version} del alcance aprobada; está vigente desde hoy.', 'success')
        return redirect(url_for('alcance.show_current'))
    return _version_page(scope_id)
