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

"""Nonconformity service: the reference pattern for every other module.

Rules this module follows, and the services that copy it should too:

- No Flask. Every function takes an explicit ``Session`` and ``Actor``.
- The adapter owns the transaction: services flush, never commit or roll back.
- ``policy.require`` first, then load, validate, mutate, stamp and audit.
- Writes accept a mapping restricted to a field whitelist; unknown keys are a
  ``ValidationError``, so a caller can never set ``id`` or attribution columns.
- ``IntegrityError`` becomes ``Conflict`` (the session then needs a rollback,
  which the adapter performs).

``responsable_id`` cites the person responsible (``personas``, see
``people.check_reference``); ``responsable`` keeps the legacy free-text name,
which a write that leaves it blank takes from that person (``people.fill_name``).

States (decisions N2 and N5 of ``nc-capa-loop``): ``estado`` is never part of
a write. A new nonconformity starts ``abierta``; while open, its state follows
its corrective actions (``expected_state``, applied by ``sync_state`` after
every write of ``corrective_actions``). ``close`` (administrators and
auditors, once every action proved effective), ``cancel`` (administrators and
auditors, with a reason) and ``reopen`` (administrators) are the explicit
transitions; closing and cancelling record the date the adapter passes. Every
state change goes through ``_transition``, which keeps ``fecha_cierre`` and
``motivo_cancelacion`` consistent. A ``cerrada`` or ``cancelada``
nonconformity is read-only until it is reopened.

Writes that can move the state take the nonconformity's row lock first
(``lock``), so concurrent ones serialize on PostgreSQL and the second sees
the first one's outcome.

An audit finding may cite the nonconformity it created (``audit_findings``);
``delete`` clears that link with an audit row on the finding before the row goes
(the foreign key would set it NULL anyway, unaudited). A nonconformity that a
change to the QMS names as its origin is never deleted (``CITED_BY_CHANGES``,
CP1 of ``change-planning``).

A nonconformity whose origin is ``proveedor`` may name the external provider
(``proveedor_id``, decision EP4 of ``external-providers``); naming one with any
other origin is refused (``PROVIDER_NEEDS_ORIGIN``), and so is moving the
origin away while a provider is named (``CLEAR_PROVIDER_FIRST``): the same
write, or an earlier one, must clear it. Records without a provider stay
valid. ``list_`` and ``list_page`` filter by it and by ``proceso_id``.

Output disposition (8.7) is optional. ``tratamiento=concesion`` requires both
``concesion_autorizada_por_id`` (an active person when newly linked) and
``fecha_concesion``; every other treatment, including none, forbids both.
``_check_concesion`` judges the resulting values on partial updates before any
mutation; the database CHECK repeats the rule. Justification is optional text.

Clause 10.2 links: a nonconformity cites the risks (``riesgos``) and opportunities
(``oportunidades``) updated because of it and the other nonconformities similar to it
(``similares``), as lists of ids that replace the links (``nc_riesgos``,
``nc_oportunidades``, ``nc_similares``). Duplicates collapse; unknown ids and a
nonconformity citing itself are refused. The lists follow the rule of the other
fields: a closed or cancelled nonconformity takes none. Those tables have no audit
rows of their own, so the audit rows of a nonconformity carry the three lists next to
the columns. A risk or an opportunity it cites is never deleted (see ``risks``), nor
is a nonconformity cited as similar (``CITED_AS_SIMILAR``); deleting a citing
nonconformity removes its own citations. ``citing_risk``, ``citing_opportunity`` and
``citing_similar`` read the reverse side.

Product identification (8.7, D4 of ``quality-hardening``): a nonconformity may record the
product or service affected (``producto_servicio``), the lot or batch (``lote``) and the
quantity (``cantidad``, ``Numeric(12, 3)``: parts, kilograms or litres, so fractions are
legitimate; positive, ``QUANTITY_NOT_POSITIVE``). ``list_`` and ``list_page`` filter by
``producto_lote``, a case-insensitive contains over the product or the lot.

The legacy free text ``accion_correctiva`` is no longer written (D3): a write that sends
a value other than the stored one is refused with ``LEGACY_CORRECTIVE_TEXT`` (the same
value, or a blank one for a record without text, is accepted and changes nothing), so a
client that echoes the record back keeps working. Stored values are kept.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from sqlalchemy import exists, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (
    VerificacionProveedor,
    AccionCorrectiva, CambioSGC, EstadoNoConformidad, GravedadNoConformidad, HallazgoAuditoria,
    NoConformidad, OrigenNoConformidad, ProcesoOperacion, Proveedor, ResultadoVerificacion,
    RoleEnum, TratamientoSalidaNoConforme, User, KnowledgeItem, Mejora, Reclamacion,
    ProductionControlRecord, ProductionPreservationRecord, PropertyIncident,
    PostDeliveryActivity, MantenimientoInfraestructura, EjecucionControl, Oportunidad, Riesgo,
    nc_similares,
)
from . import audit, crud, fields, people, policy
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, NotFound, PermissionDenied, ValidationError
from .policy import Action, Resource

OPEN_STATES = (
    EstadoNoConformidad.abierta,
    EstadoNoConformidad.accion_planificada,
    EstadoNoConformidad.en_verificacion,
)
TERMINAL_STATES = (EstadoNoConformidad.cerrada, EstadoNoConformidad.cancelada)
# Beyond writing nonconformities (the policy matrix), these roles cancel, close or reopen.
CANCEL_ROLES = frozenset({RoleEnum.ADMINISTRADOR, RoleEnum.AUDITOR})
CLOSE_ROLES = CANCEL_ROLES
REOPEN_ROLES = frozenset({RoleEnum.ADMINISTRADOR})
NOT_FOUND = "No conformidad no encontrada."
ALREADY_TERMINAL = "La no conformidad ya está cerrada o cancelada."
DETECTED_AFTER_DONE = (
    "La fecha de detección no puede ser posterior a la fecha de realización de sus "
    "acciones correctivas."
)
READ_ONLY_MESSAGE = (
    "Esta no conformidad está cerrada o cancelada y no se puede modificar; "
    "un administrador puede reabrirla."
)
PROVIDER_NEEDS_ORIGIN = (
    "Solo una no conformidad de origen «Proveedor» puede indicar el proveedor."
)
CLEAR_PROVIDER_FIRST = (
    "La no conformidad indica un proveedor: quita antes el proveedor para cambiar el origen."
)
UNKNOWN_PROVIDER = "El campo «proveedor_id» no corresponde a ningún proveedor."
UNKNOWN_PROCESS = "El campo «proceso_id» no corresponde a ningún proceso."
CONCESSION_INCOMPLETE = "La concesión requiere una persona que la autorice y una fecha."
CONCESSION_ONLY = "Solo una concesión puede indicar la persona que la autoriza y su fecha."
LEGACY_CORRECTIVE_TEXT = (
    "La acción correctiva en texto libre es un campo heredado y ya no se modifica: "
    "registre las acciones correctivas."
)
QUANTITY_NOT_POSITIVE = "La cantidad afectada debe ser un número mayor que cero."
PRODUCT_MAX, LOT_MAX = 200, 100  # mirror NoConformidad.producto_servicio and .lote
QUANTITY_LIMIT = Decimal(10) ** 9  # ``Numeric(12, 3)``: nine digits before the point
THREE_PLACES = Decimal("0.001")
CITED_BY_CHANGES = (
    "No se puede eliminar una no conformidad a la que se refieren cambios en el SGC."
)
CITED_AS_SIMILAR = (
    "No se puede eliminar una no conformidad que otra cita como similar: quita antes esa cita."
)
SELF_SIMILAR = "Una no conformidad no puede citarse a sí misma como similar."
RISKS, OPPORTUNITIES, SIMILAR = "riesgos", "oportunidades", "similares"
# Per list: the model and its key, the refusal for a malformed list, and for unknown ids.
_LISTS = {
    RISKS: (Riesgo, Riesgo.id,
            "El campo «riesgos» debe ser una lista de identificadores de riesgo.",
            "Riesgos desconocidos en «riesgos»: {ids}."),
    OPPORTUNITIES: (Oportunidad, Oportunidad.id,
                    "El campo «oportunidades» debe ser una lista de identificadores de oportunidad.",
                    "Oportunidades desconocidas en «oportunidades»: {ids}."),
    SIMILAR: (NoConformidad, NoConformidad.id,
              "El campo «similares» debe ser una lista de identificadores de no conformidad.",
              "No conformidades desconocidas en «similares»: {ids}."),
}
# RESTRICT citations; corrective actions and audit findings have explicit cleanup below.
REFERENCES = (
    KnowledgeItem.no_conformidad_id, Mejora.no_conformidad_id,
    Reclamacion.no_conformidad_id, ProductionControlRecord.nonconformity_id,
    ProductionPreservationRecord.nonconformity_id, PropertyIncident.nonconformity_id,
    PostDeliveryActivity.nonconformity_id, MantenimientoInfraestructura.no_conformidad_id,
    EjecucionControl.no_conformidad_id, VerificacionProveedor.no_conformidad_id,
)


def get(session: Session, actor: Actor, nc_id: int) -> NoConformidad:
    """Return one nonconformity or raise ``NotFound``."""
    policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
    return _load(session, nc_id)


def closer_label(session: Session, nc: NoConformidad) -> str | None:
    """Username of the user who closed ``nc``, or ``None`` (not closed by a user, or removed)."""
    if nc.closed_by_id is None:
        return None
    return session.scalar(select(User.username).where(User.id == nc.closed_by_id))


def _load(session: Session, nc_id: int) -> NoConformidad:
    nc = session.get(NoConformidad, nc_id)
    if nc is None:
        raise NotFound(NOT_FOUND)
    return nc


def lock(session: Session, nc_id: int) -> NoConformidad:
    """Load a nonconformity afresh with its row locked (``FOR UPDATE``), or raise ``NotFound``.

    The lock lasts until the adapter ends the transaction; SQLite ignores it.
    """
    found = None
    if people.is_db_id(nc_id):
        found = session.scalars(
            select(NoConformidad).where(NoConformidad.id == nc_id).with_for_update()
            .execution_options(populate_existing=True)
        ).one_or_none()
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


# Newest first; the id breaks ties between rows detected on the same day.
_ORDER = (NoConformidad.fecha_detectada.desc(), NoConformidad.id.desc())


# Enum filters: the column, the enum, and the refusal for anything else.
_ENUM_FILTERS = {
    "estado": (NoConformidad.estado, EstadoNoConformidad, "El estado no es válido."),
    "origen": (NoConformidad.origen, OrigenNoConformidad, "El origen no es válido."),
    "gravedad": (NoConformidad.gravedad, GravedadNoConformidad, "La gravedad no es válida."),
}


def _enum_condition(key: str, value: Any) -> Any:
    """``column == member`` for an enum filter given as the member or its name."""
    column, enum_cls, refusal = _ENUM_FILTERS[key]
    try:
        return column == fields.enum_member({key: value}, key, enum_cls)
    except ValidationError:
        raise ValidationError(refusal) from None


def _conditions(
    descripcion: str | None,
    estado: EstadoNoConformidad | str | None,
    fecha_detectada: date | None,
    origen: OrigenNoConformidad | str | None,
    gravedad: GravedadNoConformidad | str | None,
    proveedor_id: int | None = None,
    proceso_id: int | None = None,
    producto_lote: str | None = None,
) -> list[Any]:
    """The filters shared by ``list_`` and ``list_page``; they combine with AND.

    A ``proveedor_id`` or ``proceso_id`` that cannot be a stored id matches nothing;
    ``producto_lote`` keeps those whose product or lot contains the text, ignoring case.
    """
    where: list[Any] = []
    if proveedor_id is not None:
        where.append(NoConformidad.proveedor_id == proveedor_id
                     if people.is_db_id(proveedor_id) else false())
    if proceso_id is not None:
        where.append(NoConformidad.proceso_id == proceso_id
                     if people.is_db_id(proceso_id) else false())
    if descripcion:
        where.append(NoConformidad.descripcion.ilike(f"%{descripcion}%"))
    if producto_lote:
        literal = producto_lote.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
        where.append(or_(NoConformidad.producto_servicio.ilike(f"%{literal}%", escape="\\"),
                         NoConformidad.lote.ilike(f"%{literal}%", escape="\\")))
    for key, value in (("estado", estado), ("origen", origen), ("gravedad", gravedad)):
        if value:
            where.append(_enum_condition(key, value))
    if fecha_detectada:
        where.append(NoConformidad.fecha_detectada == fecha_detectada)
    return where


def list_(
    session: Session,
    actor: Actor,
    *,
    descripcion: str | None = None,
    estado: EstadoNoConformidad | str | None = None,
    fecha_detectada: date | None = None,
    origen: OrigenNoConformidad | str | None = None,
    gravedad: GravedadNoConformidad | str | None = None,
    proveedor_id: int | None = None,
    proceso_id: int | None = None,
    producto_lote: str | None = None,
) -> list[NoConformidad]:
    """List nonconformities, newest first; filters combine with AND.

    ``estado``, ``origen`` and ``gravedad`` take the enum member or its name;
    ``proveedor_id`` and ``proceso_id`` keep those naming that provider or process.

    Raises:
        ValidationError: An enum filter holds anything else.
    """
    policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
    where = _conditions(descripcion, estado, fecha_detectada, origen, gravedad, proveedor_id,
                        proceso_id, producto_lote)
    return list(session.scalars(select(NoConformidad).where(*where).order_by(*_ORDER)))


def list_page(
    session: Session,
    actor: Actor,
    *,
    descripcion: str | None = None,
    estado: EstadoNoConformidad | str | None = None,
    fecha_detectada: date | None = None,
    origen: OrigenNoConformidad | str | None = None,
    gravedad: GravedadNoConformidad | str | None = None,
    proveedor_id: int | None = None,
    proceso_id: int | None = None,
    producto_lote: str | None = None,
    page: int = 1,
    per_page: int = crud.DEFAULT_PER_PAGE,
) -> tuple[list[NoConformidad], int]:
    """One page in the ``list_`` order plus the total matching the same filters."""
    policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
    page, per_page = crud.page_bounds(page, per_page)
    where = _conditions(descripcion, estado, fecha_detectada, origen, gravedad, proveedor_id,
                        proceso_id, producto_lote)
    total = session.scalar(select(func.count()).select_from(NoConformidad).where(*where))
    query = (
        select(NoConformidad).where(*where).order_by(*_ORDER)
        .limit(per_page).offset((page - 1) * per_page)
    )
    return list(session.scalars(query)), total


# ``accion_correctiva`` (legacy text) is accepted only unchanged: see ``_check_legacy_text``.
WRITABLE_FIELDS = frozenset({
    "descripcion", "fecha_detectada", "responsable", "responsable_id", "origen", "gravedad",
    "contencion", "causa_raiz", "proveedor_id",
    "producto_servicio", "lote", "cantidad", "proceso_id", "tratamiento", "concesion_autorizada_por_id", "fecha_concesion",
    "justificacion_concesion", RISKS, OPPORTUNITIES, SIMILAR,
})
RESPONSABLE_MAX = 50  # mirrors NoConformidad.responsable and the web form
_OPTIONAL_ENUMS = {"origen": OrigenNoConformidad, "gravedad": GravedadNoConformidad,
                   "tratamiento": TratamientoSalidaNoConforme}


def _optional_enum(data: Mapping[str, Any], key: str) -> Any:
    """An optional enum member given as the member or its name; blank means none."""
    if data[key] is None or data[key] == "":
        return None
    return fields.enum_member(data, key, _OPTIONAL_ENUMS[key])


def _quantity(data: Mapping[str, Any]) -> Decimal | None:
    """``data["cantidad"]`` as a positive decimal rounded half up to three places, or ``None``."""
    value = data["cantidad"]
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        raise ValidationError("El campo «cantidad» debe ser un número.")
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValidationError("El campo «cantidad» debe ser un número.") from None
    if not parsed.is_finite():
        raise ValidationError("El campo «cantidad» debe ser un número finito.")
    if parsed <= 0:  # before rounding too, so quantize never meets a huge negative value
        raise ValidationError(QUANTITY_NOT_POSITIVE)
    if parsed >= QUANTITY_LIMIT:  # checked first too, so quantize never meets a huge exponent
        raise ValidationError("El campo «cantidad» admite como máximo nueve cifras enteras.")
    rounded = parsed.quantize(THREE_PLACES, rounding=ROUND_HALF_UP)
    if rounded >= QUANTITY_LIMIT:  # 999999999.9995 rounds up past the column
        raise ValidationError("El campo «cantidad» admite como máximo nueve cifras enteras.")
    if rounded <= 0:
        raise ValidationError(QUANTITY_NOT_POSITIVE)
    return rounded


def _check_legacy_text(data: Mapping[str, Any], current: NoConformidad | None) -> None:
    """The legacy corrective text is read-only: a write may only repeat what is stored."""
    sent = fields.text(data, "accion_correctiva", strip=False)
    stored = None if current is None else current.accion_correctiva
    if stored is not None:
        stored = stored.replace("\r\n", "\n").replace("\r", "\n")
    if sent != stored:
        raise ValidationError(LEGACY_CORRECTIVE_TEXT)


def _clean(
    session: Session, data: Mapping[str, Any], current: NoConformidad | None = None
) -> dict[str, Any]:
    """Validate the keys present in ``data`` and return the normalized values.

    ``current`` is the nonconformity being updated (``None`` when creating).
    """
    fields.reject_unknown(data, WRITABLE_FIELDS | {"accion_correctiva"})
    clean: dict[str, Any] = {}
    if "descripcion" in data:
        clean["descripcion"] = fields.text(data, "descripcion", required=True)
    if "fecha_detectada" in data:
        value = data["fecha_detectada"]
        if not isinstance(value, date) or isinstance(value, datetime):
            raise ValidationError("La fecha detectada es obligatoria y debe ser una fecha.")
        clean["fecha_detectada"] = value
    if "responsable" in data:
        clean["responsable"] = fields.text(data, "responsable", max_length=RESPONSABLE_MAX)
    for key in _OPTIONAL_ENUMS.keys() & data.keys():
        clean[key] = _optional_enum(data, key)
    if "fecha_concesion" in data:
        clean["fecha_concesion"] = (None if data["fecha_concesion"] is None
                                    else fields.required_date(data, "fecha_concesion"))
    for key in ("contencion", "causa_raiz", "justificacion_concesion"):
        if key in data:
            clean[key] = fields.text(data, key)
    if "accion_correctiva" in data:
        _check_legacy_text(data, current)  # never part of the values written
    for key, limit in (("producto_servicio", PRODUCT_MAX), ("lote", LOT_MAX)):
        if key in data:
            clean[key] = fields.text(data, key, max_length=limit)
    if "cantidad" in data:
        clean["cantidad"] = _quantity(data)
    if "responsable_id" in data:  # last: these query the database
        clean["responsable_id"] = people.reference(
            session, data, "responsable_id",
            current.responsable_id if current is not None else None,
        )
    if "proveedor_id" in data:
        clean["proveedor_id"] = _provider_reference(
            session, data, current.proveedor_id if current is not None else None)
    if "proceso_id" in data:
        clean["proceso_id"] = _process_reference(
            session, data, current.proceso_id if current is not None else None)
    if "concesion_autorizada_por_id" in data:
        clean["concesion_autorizada_por_id"] = people.reference(
            session, data, "concesion_autorizada_por_id",
            current.concesion_autorizada_por_id if current is not None else None)
    return clean


def _process_reference(
    session: Session, data: Mapping[str, Any], current: int | None
) -> int | None:
    """An optional process id that exists (or is kept)."""
    value = fields.integer(data, "proceso_id")
    if value is not None and value != current and (
            not people.is_db_id(value) or session.get(ProcesoOperacion, value) is None):
        raise ValidationError(UNKNOWN_PROCESS)
    return value


def _wanted(data: Mapping[str, Any]) -> dict[str, set[int]]:
    """The ids each link list given in ``data`` names (``None`` names none)."""
    wanted: dict[str, set[int]] = {}
    for key, (_model, _column, malformed, _unknown) in _LISTS.items():
        if key not in data:
            continue
        value = [] if data[key] is None else data[key]
        if not isinstance(value, (list, tuple)) or not all(
                isinstance(item, int) and not isinstance(item, bool) for item in value):
            raise ValidationError(malformed)
        wanted[key] = set(value)
    return wanted


def _records(session: Session, key: str, ids: set[int]) -> list[Any]:
    """The records named by ``ids`` for list ``key``, by id; each must exist."""
    model, column, _malformed, unknown = _LISTS[key]
    searchable = [item for item in ids if people.is_db_id(item)]
    found = list(session.scalars(
        select(model).where(column.in_(searchable)).order_by(column))) if searchable else []
    missing = sorted(ids - {record.id for record in found})
    if missing:
        raise ValidationError(unknown.format(ids=", ".join(map(str, missing))))
    return found


def _current_ids(nc: NoConformidad, key: str) -> set[int]:
    return set({RISKS: nc.riesgo_ids, OPPORTUNITIES: nc.oportunidad_ids,
                SIMILAR: nc.similar_ids}[key])


def _snapshot(nc: NoConformidad) -> dict[str, Any]:
    """Column values plus the three link lists, as stored on the audit rows."""
    return audit.snapshot(nc) | {RISKS: nc.riesgo_ids, OPPORTUNITIES: nc.oportunidad_ids,
                                 SIMILAR: nc.similar_ids}


def _check_concesion(values: Mapping[str, Any], current: NoConformidad | None = None) -> None:
    """Authority and date are present iff the resulting treatment is concession."""
    treatment, authority, on = (
        values.get(key, getattr(current, key, None))
        for key in ("tratamiento", "concesion_autorizada_por_id", "fecha_concesion"))
    if treatment is TratamientoSalidaNoConforme.concesion:
        if authority is None or on is None:
            raise ValidationError(CONCESSION_INCOMPLETE)
    elif authority is not None or on is not None:
        raise ValidationError(CONCESSION_ONLY)


def _provider_reference(
    session: Session, data: Mapping[str, Any], current: int | None
) -> int | None:
    """``data["proveedor_id"]`` as an optional provider id that exists (or is kept)."""
    value = fields.integer(data, "proveedor_id")
    if value is not None and value != current and (
            not people.is_db_id(value) or session.get(Proveedor, value) is None):
        raise ValidationError(UNKNOWN_PROVIDER)
    return value


def _check_provider(values: Mapping[str, Any], current: NoConformidad | None = None) -> None:
    """A provider is named only with the ``proveedor`` origin (decision EP4).

    Judged on the values the write leaves: a provider newly named with another
    origin is ``PROVIDER_NEEDS_ORIGIN``; an origin moved away from a named
    provider is ``CLEAR_PROVIDER_FIRST``.
    """
    kept = None if current is None else current.proveedor_id
    provider = values.get("proveedor_id", kept)
    origen = values["origen"] if "origen" in values else getattr(current, "origen", None)
    if provider is None or origen is OrigenNoConformidad.proveedor:
        return
    raise ValidationError(PROVIDER_NEEDS_ORIGIN if provider != kept else CLEAR_PROVIDER_FIRST)


def _fill_responsable(
    session: Session, data: Mapping[str, Any], current: NoConformidad | None = None
) -> Mapping[str, Any]:
    """``data`` with a blank ``responsable`` taken from the linked person."""
    return people.fill_name(session, data, current, link="responsable_id",
                            text="responsable", max_length=RESPONSABLE_MAX)


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as exc:
        raise Conflict() from exc


def _cited_by_changes(session: Session, nc_id: int) -> bool:
    return bool(session.scalar(select(exists().where(CambioSGC.no_conformidad_id == nc_id))))


def create(session: Session, actor: Actor, data: Mapping[str, Any]) -> NoConformidad:
    """Create a nonconformity; ``descripcion`` and ``fecha_detectada`` are required."""
    policy.require(actor, Action.CREATE, Resource.NONCONFORMITIES)
    data = _fill_responsable(session, data)
    missing = {"descripcion", "fecha_detectada"} - set(data)
    if missing:
        raise ValidationError(f"Faltan campos obligatorios: {', '.join(sorted(missing))}.")
    values, wanted = _clean(session, data), _wanted(data)
    _check_provider(values)
    _check_concesion(values)
    # Every list is set, even empty: loading one later would autoflush the audit row.
    linked = {key: _records(session, key, wanted.get(key, set())) for key in _LISTS}
    nc = NoConformidad(estado=EstadoNoConformidad.abierta, **values, **linked)
    stamp_created(nc, actor)
    session.add(nc)
    try:
        row = audit.record(session, actor, "create", nc)  # flushes to obtain the id
    except IntegrityError as exc:
        raise Conflict() from exc
    row.after = _snapshot(nc)  # the row is still pending: add the lists
    return nc


def update(
    session: Session, actor: Actor, nc_id: int, data: Mapping[str, Any]
) -> NoConformidad:
    """Apply the given fields; a call that changes nothing writes nothing.

    A closed or cancelled nonconformity is read-only (``ValidationError``).
    """
    policy.require(actor, Action.UPDATE, Resource.NONCONFORMITIES)
    nc = lock(session, nc_id)
    if nc.estado in TERMINAL_STATES:
        raise ValidationError(READ_ONLY_MESSAGE)
    values = _clean(session, _fill_responsable(session, data, nc), current=nc)
    wanted = {key: ids for key, ids in _wanted(data).items() if ids != _current_ids(nc, key)}
    before = _snapshot(nc)
    if not wanted and all(getattr(nc, key) == value for key, value in values.items()):
        return nc
    if nc.id in wanted.get(SIMILAR, ()):
        raise ValidationError(SELF_SIMILAR)
    linked = {key: _records(session, key, ids) for key, ids in wanted.items()}
    _check_provider(values, nc)
    _check_concesion(values, nc)
    if "fecha_detectada" in values:
        _check_detection_date(session, nc.id, values["fecha_detectada"])
    for key, value in (values | linked).items():
        setattr(nc, key, value)
    stamp_updated(nc, actor)
    audit.record(session, actor, "update", nc, before=before, after=_snapshot(nc))
    _flush(session)
    return nc


def _check_detection_date(session: Session, nc_id: int, detected: date) -> None:
    """A detection date never falls after a done date already recorded on its actions."""
    earliest_done = session.scalar(
        select(func.min(AccionCorrectiva.fecha_realizada))
        .where(AccionCorrectiva.no_conformidad_id == nc_id)
    )
    if earliest_done is not None and detected > earliest_done:
        raise ValidationError(DETECTED_AFTER_DONE)


def may_cancel(actor: Actor, nc: NoConformidad) -> bool:
    """Whether ``actor`` may cancel ``nc`` now (role, token scope and state)."""
    return _may(actor, CANCEL_ROLES) and nc.estado not in TERMINAL_STATES


def may_close(actor: Actor, nc: NoConformidad) -> bool:
    """Whether ``actor`` may try to close ``nc`` now (role, token scope and state).

    Whether its actions allow it is checked by ``close`` (see ``close_blockers``).
    """
    return _may(actor, CLOSE_ROLES) and nc.estado not in TERMINAL_STATES


def may_reopen(actor: Actor, nc: NoConformidad) -> bool:
    """Whether ``actor`` may reopen ``nc`` now (role, token scope and state)."""
    return _may(actor, REOPEN_ROLES) and nc.estado in TERMINAL_STATES


def _may(actor: Actor, roles: frozenset[RoleEnum]) -> bool:
    return (
        policy.can(actor, Action.UPDATE, Resource.NONCONFORMITIES) and actor.role in roles
    )


def _require_role(actor: Actor, roles: frozenset[RoleEnum]) -> None:
    """The policy check for writing nonconformities, narrowed to ``roles``."""
    policy.require(actor, Action.UPDATE, Resource.NONCONFORMITIES)
    if actor.role not in roles:
        raise PermissionDenied()


def cancel(
    session: Session, actor: Actor, nc_id: int, motivo: str | None, *, today: date,
) -> NoConformidad:
    """Cancel an open nonconformity, recording why; administrators and auditors only.

    Args:
        motivo: Why it is cancelled; required and stored trimmed.
        today: The closing date to record (the adapter's local date).

    Raises:
        PermissionDenied: The actor may not cancel nonconformities.
        ValidationError: The reason is blank or the record is already closed
            or cancelled.
    """
    _require_role(actor, CANCEL_ROLES)
    nc = lock(session, nc_id)
    if not isinstance(motivo, str) or not motivo.strip():
        raise ValidationError("El motivo de la cancelación es obligatorio.")
    if nc.estado in TERMINAL_STATES:
        raise ValidationError(ALREADY_TERMINAL)
    _transition(session, actor, nc, EstadoNoConformidad.cancelada,
                today=today, motivo=motivo.strip())
    return nc


def close(session: Session, actor: Actor, nc_id: int, *, today: date) -> NoConformidad:
    """Close an open nonconformity; administrators and auditors only (decision N5).

    Every corrective action must be verified effective; an ineffective one
    followed by a later action no longer counts (``close_blockers``).

    Args:
        today: The closing date to record (the adapter's local date).

    Raises:
        PermissionDenied: The actor may not close nonconformities.
        ValidationError: Already closed or cancelled, or the actions do not
            allow it yet; the message says what is missing.
    """
    _require_role(actor, CLOSE_ROLES)
    nc = lock(session, nc_id)
    if nc.estado in TERMINAL_STATES:
        raise ValidationError(ALREADY_TERMINAL)
    missing = close_blockers(_actions(session, nc.id))
    if missing:
        raise ValidationError(f"No se puede cerrar la no conformidad: {'; '.join(missing)}.")
    _transition(session, actor, nc, EstadoNoConformidad.cerrada, today=today,
                closed_by_id=actor.user_id)
    return nc


def reopen(session: Session, actor: Actor, nc_id: int) -> NoConformidad:
    """Reopen a closed or cancelled nonconformity; administrators only.

    It lands on the state its corrective actions call for (``expected_state``,
    ``abierta`` without actions); the closing date and the cancellation reason
    are cleared.
    """
    _require_role(actor, REOPEN_ROLES)
    nc = lock(session, nc_id)
    if nc.estado not in TERMINAL_STATES:
        raise ValidationError("Solo se puede reabrir una no conformidad cerrada o cancelada.")
    _transition(session, actor, nc, expected_state(_actions(session, nc.id)))
    return nc


def _actions(session: Session, nc_id: int) -> list[AccionCorrectiva]:
    """The corrective actions of a nonconformity, in the order they were registered."""
    return list(session.scalars(
        select(AccionCorrectiva).where(AccionCorrectiva.no_conformidad_id == nc_id)
        .order_by(AccionCorrectiva.id)
    ))


def _latest_failed(actions: Sequence[AccionCorrectiva]) -> bool:
    """Whether the latest action was verified not effective: a new one is needed."""
    return bool(actions) and actions[-1].resultado_verificacion is ResultadoVerificacion.no_eficaz


def expected_state(actions: Sequence[AccionCorrectiva]) -> EstadoNoConformidad:
    """The open state that ``actions``, in registration order, call for (decision N5).

    ``abierta`` without actions; ``accion_planificada`` while an action is not
    done or the latest one was verified not effective; otherwise
    ``en_verificacion``, which only an explicit ``close`` leaves. An
    ineffective action followed by a later one stays as evidence.
    """
    if not actions:
        return EstadoNoConformidad.abierta
    if _latest_failed(actions) or any(a.fecha_realizada is None for a in actions):
        return EstadoNoConformidad.accion_planificada
    return EstadoNoConformidad.en_verificacion


def _count(number: int, singular: str, plural: str) -> str:
    return f"{number} {singular if number == 1 else plural}"


def close_blockers(actions: Sequence[AccionCorrectiva]) -> list[str]:
    """What keeps a nonconformity with ``actions`` from closing, in Spanish; empty if nothing."""
    if not actions:
        return ["no tiene ninguna acción correctiva"]
    missing = []
    not_done = sum(a.fecha_realizada is None for a in actions)
    unverified = sum(
        a.fecha_realizada is not None and a.resultado_verificacion is None for a in actions
    )
    if not_done:
        missing.append(_count(not_done, "acción sin realizar", "acciones sin realizar"))
    if unverified:
        missing.append(_count(unverified, "acción pendiente de verificar",
                              "acciones pendientes de verificar"))
    if _latest_failed(actions):
        missing.append(
            "la última acción correctiva no fue eficaz; registra una nueva acción correctiva"
        )
    return missing


def sync_state(session: Session, actor: Actor, nc: NoConformidad) -> None:
    """Move an open ``nc`` to the state its actions call for (``expected_state``).

    ``corrective_actions`` calls it after each write, holding the row lock; a
    closed or cancelled nonconformity is left as it is.
    """
    if nc.estado in TERMINAL_STATES:
        return
    wanted = expected_state(_actions(session, nc.id))
    if wanted is not nc.estado:
        _transition(session, actor, nc, wanted)


def _transition(
    session: Session, actor: Actor, nc: NoConformidad, estado: EstadoNoConformidad,
    *, today: date | None = None, motivo: str | None = None, closed_by_id: int | None = None,
) -> None:
    """Move ``nc`` to ``estado``, then stamp, audit and flush; the only writer of states.

    Callers check permissions and whether the move is allowed first. ``closed_by_id`` is the
    closer, passed by ``close`` alone.
    """
    before = audit.snapshot(nc)
    _set_state(nc, estado, today=today, motivo=motivo, closed_by_id=closed_by_id)
    stamp_updated(nc, actor)
    audit.record(session, actor, "update", nc, before=before)
    _flush(session)


def _set_state(
    nc: NoConformidad, estado: EstadoNoConformidad,
    *, today: date | None = None, motivo: str | None = None, closed_by_id: int | None = None,
) -> None:
    """Set ``estado`` and keep its companions consistent.

    ``fecha_cierre`` holds ``today`` in a terminal state, which needs it (there
    is no server-clock fallback), and is empty otherwise;
    ``motivo_cancelacion`` is kept only while ``cancelada``. ``closed_by_id`` and ``closed_at``
    are stamped only by a closing (a cancellation clears them) and are empty in every other
    state; a closing by a system actor without a user stores no closer but still the moment.
    """
    terminal = estado in TERMINAL_STATES
    if terminal and today is None:
        raise ValueError("A closed or cancelled state needs the adapter's date.")
    nc.estado = estado
    nc.fecha_cierre = today if terminal else None
    nc.motivo_cancelacion = motivo if estado is EstadoNoConformidad.cancelada else None
    closing = estado is EstadoNoConformidad.cerrada
    nc.closed_by_id = closed_by_id if closing else None
    nc.closed_at = datetime.now(timezone.utc) if closing else None


def delete(session: Session, actor: Actor, nc_id: int) -> None:
    """Hard-delete a nonconformity and its corrective actions, with full audit snapshots.

    The audit finding that cites it keeps existing, without the link. One a
    change to the QMS or another RESTRICT citation names is refused (``Conflict``)
    before anything is deleted, even when SQLite foreign keys are disabled; so is one
    another nonconformity cites as similar (``Conflict`` with ``CITED_AS_SIMILAR``).
    Its own risk, opportunity and similar citations go with it.
    PostgreSQL foreign keys still protect against concurrent new citations.
    """
    policy.require(actor, Action.DELETE, Resource.NONCONFORMITIES)
    nc = lock(session, nc_id)
    if _cited_by_changes(session, nc.id):
        raise Conflict(CITED_BY_CHANGES)
    if session.scalar(select(exists().where(nc_similares.c.similar_id == nc.id))):
        raise Conflict(CITED_AS_SIMILAR)
    if any(session.scalar(select(exists().where(column == nc.id)))
           for column in REFERENCES):
        # Preserve the existing FK-conflict feedback on PostgreSQL and SQLite.
        raise Conflict()
    for action in _actions(session, nc.id):
        audit.record(session, actor, "delete", action)
        session.delete(action)
    for finding in session.scalars(
        select(HallazgoAuditoria).where(HallazgoAuditoria.no_conformidad_id == nc.id)
    ):
        before = audit.snapshot(finding)
        finding.no_conformidad_id = None
        stamp_updated(finding, actor)
        audit.record(session, actor, "update", finding, before=before)
    _flush(session)  # the actions' rows go before the row they reference
    audit.record(session, actor, "delete", nc, before=_snapshot(nc))
    session.delete(nc)  # its ``nc_riesgos``, ``nc_oportunidades`` and ``nc_similares`` go with it
    _flush(session)


def _citing(session: Session, actor: Actor, condition: Any) -> list[NoConformidad]:
    policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
    return list(session.scalars(select(NoConformidad).where(condition).order_by(*_ORDER)))


def citing_risk(session: Session, actor: Actor, risk_id: Any) -> list[NoConformidad]:
    """The nonconformities that cite the risk, newest first; an id nothing stores has none."""
    if not people.is_db_id(risk_id):
        policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
        return []
    return _citing(session, actor, NoConformidad.riesgos.any(Riesgo.id == risk_id))


def citing_opportunity(session: Session, actor: Actor, opportunity_id: Any) -> list[NoConformidad]:
    """The nonconformities that cite the opportunity, newest first."""
    if not people.is_db_id(opportunity_id):
        policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
        return []
    return _citing(session, actor, NoConformidad.oportunidades.any(Oportunidad.id == opportunity_id))


def citing_similar(session: Session, actor: Actor, nc_id: Any) -> list[NoConformidad]:
    """The nonconformities that cite ``nc_id`` as similar to them, newest first."""
    if not people.is_db_id(nc_id):
        policy.require(actor, Action.READ, Resource.NONCONFORMITIES)
        return []
    return _citing(session, actor, NoConformidad.similares.any(NoConformidad.id == nc_id))
