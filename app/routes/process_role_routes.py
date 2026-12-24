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

"""Process and role screens (ISO 9001 clauses 4.4, 5.3 and 8.1): adapters over two services.

Task RG-2 of ``process-role-registers``. Processes live under ``/procesos``
(blueprint ``proceso``) and roles under ``/roles`` (``rol``); the JSON
registers at ``/proceso_operacion/`` and ``/rol_responsabilidad/`` stay as
they are. Every role reads both; administrators and auditors create and edit;
administrators delete (policies ``PROCESS_OPERATIONS`` and
``ROLES_RESPONSIBILITIES``, decision PR5).

- The process list, by name, filters by type and owner (a value that names
  nothing is ignored, so it neither filters nor counts) and counts each
  process's related processes and the quality objectives and the risks or
  opportunities citing it (``process_operations.counts``).
- A process's page shows every field, its related processes (the relation is
  mutual), its previous and next processes (the sequence: one delivers its outputs to the
  other, D11 of ``quality-hardening``), the documents it cites (those the reader may read, each
  linked), the scope versions that cover it and the records citing it, each linked (PR2), the audits that cite it and the
  audit programmes that plan it among them (9.2 and 9.2.2, only to readers of audits). The related-process
  picker leaves out the process itself; picking none removes every relation.
- The role list, by name, shows whom each role reports to, how many people
  hold it (inactive ones included) and its quality commitment. A role's page
  shows its texts, its reporting line from the role it reports to up to the
  top, the roles reporting directly to it, the people holding it and its
  competence requirements (PR3). The "reports to" picker leaves out the role
  itself; a choice that would close a cycle is refused by the service.
- A process related to or cited by other records, and a role with competence
  requirements or subordinates, offer no delete; the service refuses it anyway.

A service ``ValidationError`` or ``Conflict`` is rolled back and flashed on the
re-rendered form, which keeps what was typed; a refused delete is flashed on
the record's page.
"""

from collections import Counter
from typing import Any

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from flask_login import login_required

from ..extensions import db
from ..forms import NO_MANAGER, ProcesoForm, RolForm, person_choices
from ..models import ProcesoOperacion, RolResponsabilidad, TipoProceso
from ..services import (awareness, documents, people, operational_controls,
                        process_environment, process_operations, qms_changes,
                        roles_responsibilities)
from ..services.actor import Actor
from ..utils.permissions import can, require_permission
from ..utils.web_actor import current_actor
from .auditoria_routes import committed
from .people_routes import all_roles, form_data, saved

processes_bp = Blueprint('proceso', __name__, url_prefix='/procesos')
roles_bp = Blueprint('rol', __name__, url_prefix='/roles')

PROCESSES, ROLES = 'process_operations', 'roles_responsibilities'
PROCESS_FIELDS = ('proceso', 'tipo', 'responsable_id', 'relacionados', 'anteriores', 'siguientes',
                  'documentos', 'entradas', 'salidas',
                  'recursos', 'criterio_calidad', 'criterios_aceptacion', 'no_conformidad')
ROLE_FIELDS = ('rol', 'reporta_a_id', 'procesos', 'compromiso_calidad', 'alta_direccion',
               'descripcion_politica_calidad')
ROLE_LISTS = (roles_responsibilities.RESPONSIBILITIES, roles_responsibilities.AUTHORITIES)
TYPES = [(member.name, member.value) for member in TipoProceso]


# -- processes -------------------------------------------------------------------------


def _process_page(process_id: int) -> ResponseReturnValue:
    return redirect(url_for('proceso.show_process', process_id=process_id))


def _by_name(found: list[ProcesoOperacion]) -> list[ProcesoOperacion]:
    return sorted(found, key=lambda process: (process.proceso.casefold(), process.id_proceso))


@processes_bp.route('/', methods=['GET'])
@login_required
@require_permission('read', PROCESSES)
def list_processes() -> ResponseReturnValue:
    """Processes matching the filters with their counts; ``applied`` counts the filters used."""
    actor = current_actor()
    every = _by_name(process_operations.list_(db.session, actor))
    owners = people.names(db.session, actor, (p.responsable_id for p in every))
    fields = [('tipo', 'Tipo', TYPES),
              ('responsable_id', 'Responsable',
               sorted(((str(person_id), nombre) for person_id, nombre in owners.items()),
                      key=lambda choice: choice[1].casefold()))]
    chosen = {}
    for name, _, choices in fields:
        text = request.args.get(name, '')
        if text in {value for value, _ in choices}:
            chosen[name] = text
    found = every
    if chosen:
        owner = chosen.get('responsable_id')
        found = _by_name(process_operations.list_(
            db.session, actor, tipo=chosen.get('tipo'),
            responsable_id=None if owner is None else int(owner)))
    return render_template('procesos/list.html', procesos=found, personas=owners,
                           cuentas=process_operations.counts(db.session, actor),
                           campos=fields, elegidos=chosen, applied=len(chosen))


def _visible_documents(actor: Actor) -> dict[int, Any]:
    """The documents ``actor`` may read, by id (``documents``' rule: drafts only for
    administrators and auditors)."""
    if not can('read', 'documents'):
        return {}
    return {document.id: document for document in documents.list_(db.session, actor)}


@processes_bp.route('/<int:process_id>', methods=['GET'])
@login_required
@require_permission('read', PROCESSES)
def show_process(process_id: int) -> ResponseReturnValue:
    """A process's page: its fields, related processes, sequence, documents and citations."""
    actor = current_actor()
    proceso = process_operations.get(db.session, actor, process_id)
    relacionados = process_operations.related(db.session, actor, process_id)
    secuencia = process_operations.sequence(db.session, actor, process_id)
    visibles = _visible_documents(actor)
    citas = process_operations.cited_by(db.session, actor, process_id)
    alcances = (process_operations.cited_by_scopes(db.session, actor, process_id)
                if can('read', 'organization_context') else None)
    responsables = (roles_responsibilities.for_process(db.session, actor, process_id)
                    if can('read', ROLES) else None)
    environment = process_environment.items.list_(db.session, actor, proceso_id=process_id)
    controls = operational_controls.items.list_(db.session, actor, proceso_id=process_id)
    changes = (qms_changes.changes.list_(db.session, actor, proceso_id=process_id)
               if can('read', 'qms_changes') else None)
    cited = (citas.objetivos or citas.riesgos or citas.oportunidades or environment or controls
             or citas.auditorias or citas.lineas_programa)
    return render_template(
        'procesos/detail.html', proceso=proceso, relacionados=relacionados, citas=citas,
        anteriores=secuencia.anteriores, siguientes=secuencia.siguientes,
        documentos=[document for document in proceso.documentos if document.id in visibles],
        alcances=alcances, roles=responsables, environment=environment, controls=controls, changes=changes,
        proveedores=process_operations.provider_ids(db.session, process_id),
        responsable=people.names(db.session, actor, [proceso.responsable_id]).get(
            proceso.responsable_id),
        # Unknown change or scope citations are not proof that deletion is safe.
        eliminable=(not relacionados and not cited and changes is not None and not changes
                    and citas.auditorias is not None and alcances is not None and not alcances
                    and not secuencia.anteriores and not secuencia.siguientes
                    and not proceso.documentos and responsables is not None
                    and not responsables))


def _process_form(actor: Actor, proceso: ProcesoOperacion | None = None) -> ProcesoForm:
    """The process form; the pickers keep the stored owner and leave out the process."""
    form = ProcesoForm(obj=proceso)
    own = getattr(proceso, 'id_proceso', None)
    form.responsable_id.choices = person_choices(people.choices(
        db.session, actor, include=getattr(proceso, 'responsable_id', None)))
    others = [(p.id_proceso, p.proceso) for p in _by_name(
        process_operations.list_(db.session, actor)) if p.id_proceso != own]
    form.relacionados.choices = form.anteriores.choices = form.siguientes.choices = others
    visibles = _visible_documents(actor)
    form.documentos.choices = [(document.id, _document_label(document))
                               for document in visibles.values()]
    if own is not None and request.method == 'GET':
        form.relacionados.data = process_operations.related_ids(db.session, own)
        form.anteriores.data, form.siguientes.data = process_operations.sequence_ids(
            db.session, own)
        form.documentos.data = [i for i in proceso.documento_ids if i in visibles]
    return form


def _document_label(document: Any) -> str:
    label = f'{document.code} · {document.title}'
    return f'{label} (retirado)' if document.withdrawn_at else label


def _payload(form: ProcesoForm, actor: Actor, proceso: ProcesoOperacion | None) -> dict[str, Any]:
    """The service payload: the form's fields, plus the stored documents ``actor`` may not
    read, which the picker could not offer and an edit must not drop."""
    data = form_data(form, PROCESS_FIELDS)
    if proceso is not None:
        hidden = set(proceso.documento_ids) - set(_visible_documents(actor))
        data['documentos'] = sorted(set(data['documentos']) | hidden)
    return data


@processes_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', PROCESSES)
def new_process() -> ResponseReturnValue:
    actor = current_actor()
    form = _process_form(actor)
    if form.validate_on_submit() and (created := saved(lambda: process_operations.create(
            db.session, actor, _payload(form, actor, None)))):
        flash(f'Proceso «{created.proceso}» creado.', 'success')
        return _process_page(created.id_proceso)
    return render_template('procesos/form.html', form=form, proceso=None)


@processes_bp.route('/<int:process_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', PROCESSES)
def edit_process(process_id: int) -> ResponseReturnValue:
    """Edit a process; the related processes picked replace the current ones."""
    actor = current_actor()
    proceso = process_operations.get(db.session, actor, process_id)
    form = _process_form(actor, proceso)
    if form.validate_on_submit() and saved(lambda: process_operations.update(
            db.session, actor, process_id, _payload(form, actor, proceso))):
        flash('Proceso actualizado.', 'success')
        return _process_page(process_id)
    return render_template('procesos/form.html', form=form, proceso=proceso)


@processes_bp.route('/<int:process_id>/eliminar', methods=['POST'])
@login_required
@require_permission('delete', PROCESSES)
def delete_process(process_id: int) -> ResponseReturnValue:
    """Delete a process nothing relates to or cites (administrators)."""
    if committed(lambda: process_operations.delete(db.session, current_actor(), process_id)):
        flash('Proceso eliminado.', 'success')
        return redirect(url_for('proceso.list_processes'))
    return _process_page(process_id)


# -- roles -----------------------------------------------------------------------------


def _role_page(rol_id: int) -> ResponseReturnValue:
    return redirect(url_for('rol.show_role', rol_id=rol_id))


def _line(rol: RolResponsabilidad,
          by_id: dict[int, RolResponsabilidad]) -> list[RolResponsabilidad]:
    """The roles above ``rol``: the one it reports to first, then up to the top.

    The service keeps the line free of cycles; one stored all the same (two
    concurrent updates) ends the walk instead of looping.
    """
    line: list[RolResponsabilidad] = []
    seen, step = {rol.id_rol}, rol.reporta_a_id
    while step in by_id and step not in seen:
        seen.add(step)
        line.append(by_id[step])
        step = by_id[step].reporta_a_id
    return line


@roles_bp.route('/', methods=['GET'])
@login_required
@require_permission('read', ROLES)
def list_roles() -> ResponseReturnValue:
    """Every role by name, whom it reports to and how many people hold it."""
    actor = current_actor()
    found = all_roles(actor)
    holders = Counter(role.id_rol for person in people.list_(db.session, actor)
                      for role in person.roles)
    return render_template('roles/list.html', roles=found, titulares=holders,
                           nombres={role.id_rol: role.rol for role in found})


@roles_bp.route('/<int:rol_id>', methods=['GET'])
@login_required
@require_permission('read', ROLES)
def show_role(rol_id: int) -> ResponseReturnValue:
    """A role's page: its texts, reporting line, subordinates, holders and requirements.

    Each holder shows the latest closed session citing the role that they attended
    (or «Pendiente»), only to users who may read awareness sessions; the changes
    citing the role, only to users who may read changes. A role either cites is
    not offered for deletion, whoever reads them.
    """
    actor = current_actor()
    rol = roles_responsibilities.get(db.session, actor, rol_id)
    holders = roles_responsibilities.holders(db.session, actor, rol_id)
    every = all_roles(actor)
    subordinados = [role for role in every if role.reporta_a_id == rol.id_rol]
    comunicacion = ({found.person.id: found for found in awareness.role_communication(
        db.session, actor, rol_id, holders.personas)} if can('read', 'awareness') else None)
    cambios = (qms_changes.citing_role(db.session, actor, rol_id)
               if can('read', 'qms_changes') else None)
    return render_template(
        'roles/detail.html', rol=rol, items=roles_responsibilities.items_of(db.session, rol_id),
        linea=_line(rol, {role.id_rol: role for role in every}),
        subordinados=subordinados, personas=holders.personas, requisitos=holders.requisitos,
        comunicacion=comunicacion, cambios=cambios,
        eliminable=(not subordinados and not holders.requisitos
                    and not roles_responsibilities.cited_by_records(db.session, rol_id)))


def _role_form(actor: Actor, rol: RolResponsabilidad | None = None) -> RolForm:
    """The role form; the "reports to" picker leaves out the role itself.

    The processes picker offers every process; the item lists show one item per line.
    """
    form = RolForm(obj=rol)
    own = getattr(rol, 'id_rol', None)
    form.reporta_a_id.choices = [NO_MANAGER, *((role.id_rol, role.rol)
                                               for role in all_roles(actor) if role.id_rol != own)]
    form.procesos.choices = [(p.id_proceso, p.proceso)
                             for p in _by_name(process_operations.list_(db.session, actor))]
    if rol is not None and request.method == 'GET':
        form.procesos.data = rol.proceso_ids
        items = roles_responsibilities.items_of(db.session, own)
        for key in ROLE_LISTS:
            getattr(form, key).data = '\n'.join(items[key])
    return form


def _role_payload(form: RolForm) -> dict[str, Any]:
    """The service payload: the form's fields and each item list, one item per non-blank line."""
    data = form_data(form, ROLE_FIELDS)
    for key in ROLE_LISTS:
        data[key] = [line.strip() for line in (getattr(form, key).data or '').splitlines()
                     if line.strip()]
    return data


@roles_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@require_permission('create', ROLES)
def new_role() -> ResponseReturnValue:
    actor = current_actor()
    form = _role_form(actor)
    if form.validate_on_submit() and (created := saved(lambda: roles_responsibilities.create(
            db.session, actor, _role_payload(form)))):
        flash(f'Rol «{created.rol}» creado.', 'success')
        return _role_page(created.id_rol)
    return render_template('roles/form.html', form=form, rol=None)


@roles_bp.route('/<int:rol_id>/editar', methods=['GET', 'POST'])
@login_required
@require_permission('update', ROLES)
def edit_role(rol_id: int) -> ResponseReturnValue:
    """Edit a role; a "reports to" that closes a cycle is flashed on the form."""
    actor = current_actor()
    rol = roles_responsibilities.get(db.session, actor, rol_id)
    form = _role_form(actor, rol)
    if form.validate_on_submit() and saved(lambda: roles_responsibilities.update(
            db.session, actor, rol_id, _role_payload(form))):
        flash('Rol actualizado.', 'success')
        return _role_page(rol_id)
    return render_template('roles/form.html', form=form, rol=rol)


@roles_bp.route('/<int:rol_id>/eliminar', methods=['POST'])
@login_required
@require_permission('delete', ROLES)
def delete_role(rol_id: int) -> ResponseReturnValue:
    """Delete a role without requirements or subordinates (administrators)."""
    if committed(lambda: roles_responsibilities.delete(db.session, current_actor(), rol_id)):
        flash('Rol eliminado.', 'success')
        return redirect(url_for('rol.list_roles'))
    return _role_page(rol_id)
