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

"""The company that runs the installation and its outgoing mail server.

One ``OrganizationSettings`` row (id 1), created by the first save that holds
a value. Only administrators read and change it, and only in the web: the
policy keeps the ``mcp`` channel out (decision D1 of ``company-settings``).
Every field is optional; a blank one clears the stored value. A save writes
only the fields that changed, under a row lock, and audits them like every
register; a save that changes nothing writes nothing.

The logo is a PNG or JPEG of at most ``LOGO_MAX_BYTES``, kept under the document
storage directory (``LOGO_SUBDIRECTORY``); the adapter stores the file, saves
it with the company data and deletes the replaced file after the commit.
``identity`` reads what every page, PDF and e-mail may show (the names and the
logo) and needs no actor: it is public, the sign-in page shows it.

The outgoing mail server is optional: with no server saved, mail keeps the
settings of the code and the environment (``mail_settings`` returns ``None``).
The password is write-only: it is stored encrypted with Fernet under a key
derived from ``SECRET_KEY`` (HKDF-SHA256), a blank value keeps the saved one,
and a changed ``SECRET_KEY`` leaves it unreadable until it is typed again.
"""

from __future__ import annotations

import base64
import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, BinaryIO
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import OrganizationSettings, SeguridadCorreo
from . import audit, document_files, fields, policy
from .actor import Actor
from .attribution import stamp_created, stamp_updated
from .errors import Conflict, ValidationError
from .policy import Action, Resource

SETTINGS_ID = 1

NIF_INVALID = "El NIF solo admite letras y números (entre 5 y 20)."
PHONE_INVALID = "El teléfono solo admite números, espacios y los signos + - ( ) ."
WEB_INVALID = "La web debe ser una dirección como https://www.ejemplo.es."
SAVED_MEANWHILE = ("Otra persona acaba de guardar la configuración. Vuelve a cargar la página "
                   "y repite el cambio.")

# Free-text company fields and their column sizes.
COMPANY_TEXT = {
    "razon_social": 200,
    "nombre_comercial": 200,
    "direccion": 300,
    "codigo_postal": 10,
    "localidad": 120,
    "provincia": 120,
    "pais": 120,
}
COMPANY_FIELDS = frozenset({*COMPANY_TEXT, "nif", "telefono", "email", "web"})

_NIF = re.compile(r"[A-Z0-9]{5,20}")
_NIF_SEPARATORS = re.compile(r"[\s.\-]")
_PHONE = re.compile(r"[0-9+()\-. ]+")
_HOST = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
)
WEB_MAX_LENGTH = 255
PHONE_MAX_LENGTH = 40

LOGO_SUBDIRECTORY = "organization-logo"
LOGO_MAX_BYTES = 2 * 1024 * 1024
LOGO_TYPES = {"png": document_files.PNG, "jpg": document_files.JPEG, "jpeg": document_files.JPEG}
LOGO_ACCEPT = ",".join(f".{extension}" for extension in LOGO_TYPES)
LOGO_UNSUPPORTED = "Solo se admiten logotipos en PNG o JPEG."
LOGO_UNRECOGNIZED = "El contenido del fichero no es una imagen PNG o JPEG válida."
KEEP_LOGO = object()  # ``update_company(logo=...)`` default: leave the logo as it is

SERVER_INVALID = "El servidor de correo debe ser un nombre como smtp.ejemplo.es o una dirección IP."
SERVER_INCOMPLETE = ("Para usar un servidor de correo propio indica también el puerto, la "
                     "seguridad y el correo del remitente.")
KEY_MISSING = "No se puede guardar la contraseña: falta SECRET_KEY en la configuración."
PASSWORD_RETYPE = ("Has cambiado el servidor o has quitado el cifrado: escribe de nuevo la "
                   "contraseña, o marca «Borrar la contraseña guardada».")
USING_INSTALLATION = ("Ahora el correo sale con la configuración del servidor de la aplicación "
                      "(fichero .env).")
PASSWORD_SAVED = "Hay una contraseña guardada. Déjala en blanco para conservarla."
PASSWORD_UNREADABLE = ("La contraseña guardada no se puede leer porque ha cambiado SECRET_KEY. "
                       "Vuelve a escribirla y guarda.")
TEST_REFUSED_LOGIN = "El servidor de correo ha rechazado el usuario o la contraseña."
TEST_NO_CONNECTION = "No se ha podido conectar con el servidor de correo. Revisa el servidor, el puerto y la seguridad."
TEST_FAILED = "No se ha podido enviar el correo de prueba. Revisa la configuración e inténtalo de nuevo."
MAIL_FIELDS = frozenset({"smtp_servidor", "smtp_puerto", "smtp_seguridad", "smtp_usuario",
                         "smtp_password", "quitar_password", "remitente_email",
                         "remitente_nombre"})
_KEY_INFO = b"iso9001 company-settings smtp password v1"


@dataclass(frozen=True)
class MailSettings:
    """The outgoing mail server saved on the screen."""

    server: str
    port: int
    use_tls: bool  # STARTTLS
    use_ssl: bool  # TLS from the first byte
    username: str | None
    password: str | None
    password_unreadable: bool  # a password is saved but ``SECRET_KEY`` cannot open it
    sender_email: str
    sender_name: str | None


@dataclass(frozen=True)
class Identity:
    """What pages, PDFs and e-mails show of the company; every part may be missing."""

    name: str | None  # the trade name, else the legal name
    legal_name: str | None  # the legal name, else the trade name
    logo: str | None  # stored name of the logo file
    logo_type: str | None  # its media type

    @property
    def initials(self) -> str:
        """The first letter or digit of up to two words of the name, for the sidebar's round
        badge when no logo is saved (Log L13); ``""`` without a name."""
        firsts = (next((c for c in word if c.isalnum()), "") for word in (self.name or "").split())
        return "".join([c for c in firsts if c][:2]).upper()


NO_IDENTITY = Identity(None, None, None, None)


def load(session: Session, actor: Actor) -> OrganizationSettings | None:
    """The settings row for the configuration screen; ``None`` before the first save."""
    policy.require(actor, Action.READ, Resource.SETTINGS)
    return session.get(OrganizationSettings, SETTINGS_ID)


def identity(session: Session) -> Identity:
    """The company's names and logo, for anyone (no actor: the sign-in page shows them)."""
    row = session.get(OrganizationSettings, SETTINGS_ID)
    if row is None:
        return NO_IDENTITY
    return Identity(
        name=row.nombre_comercial or row.razon_social,
        legal_name=row.razon_social or row.nombre_comercial,
        logo=row.logo_archivo,
        logo_type=row.logo_tipo,
    )


def logo_directory(base_dir: str) -> str:
    """The logo's own subdirectory of the document storage directory."""
    return os.path.join(base_dir, LOGO_SUBDIRECTORY)


def logo_storage(base_dir: str) -> str:
    """``logo_directory``, created on first use for writing."""
    directory = logo_directory(base_dir)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    return directory


def store_logo(base_dir: str, stream: BinaryIO, name: str | None, *,
               max_bytes: int) -> document_files.StoredFile:
    """Check and keep an uploaded logo: PNG or JPEG, at most ``LOGO_MAX_BYTES``."""
    return document_files.store(
        logo_storage(base_dir), stream, name, max_bytes=min(max_bytes, LOGO_MAX_BYTES),
        allowed=LOGO_TYPES, unsupported=LOGO_UNSUPPORTED, unrecognized=LOGO_UNRECOGNIZED,
    )


def update_company(
    session: Session, actor: Actor, data: Mapping[str, Any], *, logo: Any = KEEP_LOGO,
) -> OrganizationSettings | None:
    """Save the company data given in ``data`` (the keys of ``COMPANY_FIELDS``).

    ``logo`` is a file kept by ``store_logo`` to set it, ``None`` to remove it,
    or ``KEEP_LOGO`` to leave it alone. The caller deletes the replaced file
    once the change is committed.
    """
    policy.require(actor, Action.UPDATE, Resource.SETTINGS)
    fields.reject_unknown(data, COMPANY_FIELDS)
    values: dict[str, Any] = {}
    if logo is None:
        values.update(logo_archivo=None, logo_tipo=None)
    elif logo is not KEEP_LOGO:
        if logo.mime not in LOGO_TYPES.values() or logo.size > LOGO_MAX_BYTES:
            raise ValidationError(LOGO_UNSUPPORTED)
        values.update(logo_archivo=logo.stored_name, logo_tipo=logo.mime)
    for key, max_length in COMPANY_TEXT.items():
        if key in data:
            values[key] = fields.text(data, key, max_length=max_length)
    if "nif" in data:
        values["nif"] = _nif(data)
    if "telefono" in data:
        values["telefono"] = _phone(data)
    if "email" in data:
        values["email"] = _optional_email(data, "email")
    if "web" in data:
        values["web"] = _web(data)
    return _save(session, actor, values)


def _save(
    session: Session, actor: Actor, values: Mapping[str, Any]
) -> OrganizationSettings | None:
    """Create the row on the first save with a value, else update what changed."""
    row = session.get(OrganizationSettings, SETTINGS_ID, with_for_update=True)
    if row is None:
        if all(value is None for value in values.values()):
            return None
        row = OrganizationSettings(id=SETTINGS_ID, **values)
        stamp_created(row, actor)
        session.add(row)
        try:
            audit.record(session, actor, "create", row)
            session.flush()
        except IntegrityError as exc:  # another administrator created it meanwhile
            raise Conflict(SAVED_MEANWHILE) from exc
        return row
    changes = {key: value for key, value in values.items() if getattr(row, key) != value}
    if not changes:
        return row
    before = audit.snapshot(row)
    for key, value in changes.items():
        setattr(row, key, value)
    stamp_updated(row, actor)
    audit.record(session, actor, "update", row, before=before, after=audit.snapshot(row))
    return row


def _optional_email(data: Mapping[str, Any], key: str) -> str | None:
    if fields.text(data, key) is None:
        return None
    return fields.email(data, key)


def _nif(data: Mapping[str, Any]) -> str | None:
    """Upper case, without spaces, dots or hyphens: «b-1234 5678» is stored «B12345678»."""
    value = fields.text(data, "nif")
    if value is None:
        return None
    value = _NIF_SEPARATORS.sub("", value).upper()
    if not _NIF.fullmatch(value):
        raise ValidationError(NIF_INVALID)
    return value


def _phone(data: Mapping[str, Any]) -> str | None:
    value = fields.text(data, "telefono")
    if value is None:
        return None
    if (len(value) > PHONE_MAX_LENGTH or not _PHONE.fullmatch(value)
            or not any(char.isdigit() for char in value)):
        raise ValidationError(PHONE_INVALID)
    return value


def _web(data: Mapping[str, Any]) -> str | None:
    """An http or https address; «www.ejemplo.es» is stored «https://www.ejemplo.es»."""
    value = fields.text(data, "web")
    if value is None:
        return None
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        parts.port  # raises ValueError on a malformed port
        # «www.ñandú.es» is checked in its ASCII form and stored as typed.
        host = (parts.hostname or "").encode("idna").decode("ascii")
    except (ValueError, UnicodeError) as exc:
        raise ValidationError(WEB_INVALID) from exc
    if (len(value) > WEB_MAX_LENGTH or parts.scheme.lower() not in ("http", "https")
            or parts.username is not None or any(char.isspace() for char in value)
            or not _HOST.fullmatch(host)):
        raise ValidationError(WEB_INVALID)
    return value


def update_mail(
    session: Session, actor: Actor, data: Mapping[str, Any], *, secret_key: str | None,
) -> OrganizationSettings | None:
    """Save the outgoing mail server given in ``data`` (the keys of ``MAIL_FIELDS``).

    ``smtp_password`` is set only when it is not blank; ``quitar_password``
    removes the saved one. A server needs its port, security and sender. A
    blank server clears every mail field and the password: mail goes back to
    the installation's settings and nothing saved stays unused. The saved
    password is never kept for another server or for an unencrypted
    connection: either change needs it typed again (or removed).
    """
    policy.require(actor, Action.UPDATE, Resource.SETTINGS)
    fields.reject_unknown(data, MAIL_FIELDS)
    values: dict[str, Any] = {}
    if "smtp_servidor" in data:
        values["smtp_servidor"] = _server(data)
    if "smtp_puerto" in data:
        values["smtp_puerto"] = fields.integer(data, "smtp_puerto", minimum=1, maximum=65535)
    if "smtp_seguridad" in data:
        values["smtp_seguridad"] = (None if data["smtp_seguridad"] in (None, "")
                                    else fields.enum_member(data, "smtp_seguridad", SeguridadCorreo))
    if "smtp_usuario" in data:
        values["smtp_usuario"] = fields.text(data, "smtp_usuario", max_length=255)
    if "remitente_email" in data:
        values["remitente_email"] = _optional_email(data, "remitente_email")
    if "remitente_nombre" in data:
        values["remitente_nombre"] = fields.text(data, "remitente_nombre", max_length=120)
    row = session.get(OrganizationSettings, SETTINGS_ID)
    saved_password = row is not None and bool(row.smtp_password_cifrada)
    password = data.get("smtp_password")
    typed = isinstance(password, str) and bool(password)
    remove = data.get("quitar_password") is True
    if "smtp_servidor" in data and values["smtp_servidor"] is None:
        values.update(smtp_puerto=None, smtp_seguridad=None, smtp_usuario=None,
                      remitente_email=None, remitente_nombre=None)
        typed, remove = False, True
    else:
        needed = {key: values.get(key, getattr(row, key, None))
                  for key in ("smtp_servidor", "smtp_puerto", "smtp_seguridad", "remitente_email")}
        if needed["smtp_servidor"] and not all(needed.values()):
            raise ValidationError(SERVER_INCOMPLETE)
        if saved_password and not typed and not remove and (
                needed["smtp_servidor"] != row.smtp_servidor
                or (needed["smtp_seguridad"] is SeguridadCorreo.ninguna
                    and row.smtp_seguridad is not SeguridadCorreo.ninguna)):
            raise ValidationError(PASSWORD_RETYPE)
    if typed:
        if not secret_key:
            raise ValidationError(KEY_MISSING)
        values["smtp_password_cifrada"] = _cipher(secret_key).encrypt(
            password.encode("utf-8")).decode("ascii")
        values["smtp_clave_cambiada_en"] = datetime.now(timezone.utc)
    elif remove and saved_password:
        values["smtp_password_cifrada"] = None
        values["smtp_clave_cambiada_en"] = datetime.now(timezone.utc)
    return _save(session, actor, values)


def mail_settings(session: Session, *, secret_key: str | None) -> MailSettings | None:
    """The saved outgoing mail server, or ``None`` to keep the installation's settings."""
    row = session.get(OrganizationSettings, SETTINGS_ID)
    if row is None or not row.smtp_servidor:
        return None
    password, unreadable = None, False
    if row.smtp_password_cifrada:
        try:
            password = _cipher(secret_key or "").decrypt(
                row.smtp_password_cifrada.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError):
            unreadable = True
    security = row.smtp_seguridad or SeguridadCorreo.starttls
    return MailSettings(
        server=row.smtp_servidor,
        port=row.smtp_puerto,
        use_tls=security is SeguridadCorreo.starttls,
        use_ssl=security is SeguridadCorreo.ssl,
        username=row.smtp_usuario,
        password=password,
        password_unreadable=unreadable,
        sender_email=row.remitente_email,
        sender_name=row.remitente_nombre,
    )


def _cipher(secret_key: str) -> Fernet:
    """Fernet keyed by HKDF-SHA256 of ``SECRET_KEY``, so the key itself is never stored."""
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
               info=_KEY_INFO).derive(secret_key.encode("utf-8"))
    return Fernet(base64.urlsafe_b64encode(key))


def _server(data: Mapping[str, Any]) -> str | None:
    """A host name (also internationalized) or an IP address, as typed."""
    value = fields.text(data, "smtp_servidor", max_length=253)
    if value is None:
        return None
    try:
        ipaddress.ip_address(value)
        return value
    except ValueError:
        pass
    try:
        ascii_host = value.lower().encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValidationError(SERVER_INVALID) from exc
    if not _HOST.fullmatch(ascii_host):
        raise ValidationError(SERVER_INVALID)
    return value
