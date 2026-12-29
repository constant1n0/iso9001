"""Local administration commands."""

from __future__ import annotations

import getpass
import os
import re
import secrets
import time
from datetime import datetime, timezone

import click
from flask import Flask, current_app
from flask.cli import with_appcontext
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from werkzeug.security import generate_password_hash

from . import demo
from .extensions import db
from .models import (
    CompetenceCertificate,
    DocumentRevision,
    EquipmentCheckCertificate,
    OrganizationSettings,
    RoleEnum,
    User,
)
from .services import (
    api_tokens,
    competence,
    document_files,
    equipment_certificates,
    organization_settings,
)
from .services.actor import Actor
from .services.errors import Conflict, DomainError, NotFound
from .utils import security_logger


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_admin_input(
    username: str,
    email: str,
    password: str,
    password_confirmation: str,
) -> tuple[str, str]:
    """Validate initial administrator input before any database write."""
    normalized_username = username.strip()
    normalized_email = email.strip()

    if not 4 <= len(normalized_username) <= 150:
        raise click.ClickException("Username must contain 4 to 150 characters.")
    if len(normalized_email) > 255 or not EMAIL_PATTERN.fullmatch(normalized_email):
        raise click.ClickException("Enter a valid email address.")
    if len(password) < 8:
        raise click.ClickException("Password must contain at least 8 characters.")
    if password != password_confirmation:
        raise click.ClickException("Password confirmation does not match.")

    return normalized_username, normalized_email


def _user_exists() -> bool:
    """Return whether any account exists without loading account data."""
    return db.session.query(User.id).first() is not None


def _database_error_summary(error: SQLAlchemyError) -> str:
    """Name a database error without its text, which carries the statement's values.

    Only what identifies the failure is kept: the kind of error, the SQLSTATE
    code and the constraint, table or column that the driver reports.
    """
    original = getattr(error, "orig", None)
    details = [type(original).__name__] if original is not None else []
    code = getattr(original, "pgcode", None)
    if code:
        details.append(f"SQLSTATE {code}")
    diagnostics = getattr(original, "diag", None)
    for label in ("constraint", "table", "column"):
        name = getattr(diagnostics, f"{label}_name", None)
        if name:
            details.append(f"{label} {name}")
    kind = type(error).__name__
    summary = f"{kind} ({', '.join(details)})" if details else kind
    if isinstance(error, OperationalError) and not code:
        # The server gave no code: it was not reached, or it is not ready.
        return (f"{summary}. Check that the database is running, that its address and "
                "credentials are right and that the migrations were applied")
    return summary


@click.command("create-admin")
@with_appcontext
def create_admin() -> None:
    """Create the initial administrator through the local CLI."""
    try:
        if _user_exists():
            raise click.ClickException(
                "An account already exists; the administrator was not created."
            )
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException(
            "Existing accounts could not be checked."
        ) from error

    username = click.prompt("Username", type=str)
    email = click.prompt("Email", type=str)
    password = click.prompt("Password", type=str, hide_input=True)
    password_confirmation = click.prompt(
        "Confirm password",
        type=str,
        hide_input=True,
    )
    username, email = _validate_admin_input(
        username,
        email,
        password,
        password_confirmation,
    )

    try:
        # This second check narrows the local operator race, but does not claim
        # cross-process serialization. Operators must run this command once.
        if _user_exists():
            raise click.ClickException(
                "An account already exists; the administrator was not created."
            )

        user = User(
            username=username,
            email=email,
            password=generate_password_hash(password, method="pbkdf2:sha256"),
            role=RoleEnum.ADMINISTRADOR,
        )
        db.session.add(user)
        db.session.commit()
    except click.ClickException:
        db.session.rollback()
        raise
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException(
            "The administrator could not be created."
        ) from error

    click.echo("Initial administrator created.")


def _cli_actor() -> Actor:
    """The operator running the command: administrator rights, ``cli`` channel.

    Server access is the credential, so there is no user row; the OS account is
    kept in the label for attribution.
    """
    try:
        label = f"cli:{getpass.getuser()}"
    except (KeyError, OSError):
        label = "cli"
    return Actor(user_id=None, label=label, role=RoleEnum.ADMINISTRADOR, channel="cli")


def _find_user(identifier: str) -> User:
    """Find a user by username or by e-mail address (case-insensitive)."""
    value = identifier.strip()
    user = db.session.query(User).filter_by(username=value).one_or_none()
    if user is None:
        user = (
            db.session.query(User)
            .filter(db.func.lower(User.email) == value.lower())
            .one_or_none()
        )
    if user is None:
        raise click.ClickException(f"User {identifier!r} not found (tried username and email).")
    return user


def _day(value: datetime | None) -> str:
    return "-" if value is None else value.strftime("%Y-%m-%d")


@click.command("create-api-token")
@click.option("--user", "username", required=True, help="Owner's username or email.")
@click.option("--name", required=True, help="Label, for example the client's name.")
@click.option(
    "--scope", "scopes", multiple=True, type=click.Choice(sorted(api_tokens.VALID_SCOPES)),
    help="read or write; repeat for both. Default: read.",
)
@click.option(
    "--days", type=int, default=api_tokens.DEFAULT_DAYS, show_default=True,
    help=f"Days until expiry (1 to {api_tokens.MAX_DAYS}).",
)
@with_appcontext
def create_api_token(username: str, name: str, scopes: tuple[str, ...], days: int) -> None:
    """Issue an API token for a user and print it once."""
    secret_key = current_app.config.get("SECRET_KEY")
    if not secret_key:
        raise click.ClickException(
            "SECRET_KEY is not configured; API tokens cannot be issued without it."
        )
    user = _find_user(username)
    actor = _cli_actor()
    try:
        plaintext, token = api_tokens.issue(
            db.session, actor, secret_key=secret_key,
            user_id=user.id, name=name, scopes=scopes or api_tokens.DEFAULT_SCOPES,
            days=days,
        )
        db.session.commit()
    except DomainError as error:
        db.session.rollback()
        raise click.ClickException(error.message) from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException("The API token could not be created.") from error

    security_logger.log_api_token_issued(token.prefix, user.username, actor.label)
    click.echo(
        f"API token {token.prefix} created for {user.username} "
        f"(scopes: {token.scopes}; expires {_day(token.expires_at)})."
    )
    click.echo("Copy it now: it is shown only once and cannot be recovered.")
    click.echo(plaintext)


@click.command("list-api-tokens")
@click.option("--user", "username", default=None, help="Only this user's tokens (username or email).")
@with_appcontext
def list_api_tokens(username: str | None) -> None:
    """List API tokens (never their secrets)."""
    user_id = _find_user(username).id if username is not None else None
    try:
        tokens = api_tokens.list_(db.session, _cli_actor(), user_id=user_id)
        owners = {u.id: u.username for u in db.session.query(User).all()}
    except (DomainError, SQLAlchemyError) as error:
        db.session.rollback()
        raise click.ClickException("The API tokens could not be listed.") from error
    if not tokens:
        click.echo("No API tokens.")
        return
    now = datetime.now(timezone.utc)
    click.echo(f"{'ID':>4}  {'PREFIX':<8}  {'USER':<15}  {'NAME':<20}  {'SCOPES':<10}  "
               f"{'STATUS':<8}  {'EXPIRES':<10}  LAST USED")
    for t in tokens:
        click.echo(
            f"{t.id:>4}  {t.prefix:<8}  {owners.get(t.user_id, '?'):<15.15}  {t.name:<20.20}  "
            f"{t.scopes:<10}  {api_tokens.status(t, now):<8}  {_day(t.expires_at):<10}  "
            f"{_day(t.last_used_at)}"
        )


@click.command("revoke-api-token")
@click.argument("prefix")
@with_appcontext
def revoke_api_token(prefix: str) -> None:
    """Revoke an API token by its 8-character prefix."""
    actor = _cli_actor()
    try:
        token = api_tokens.revoke(db.session, actor, prefix.strip().lower())
        db.session.commit()
    except NotFound as error:
        db.session.rollback()
        raise click.ClickException("API token not found.") from error
    except Conflict as error:
        db.session.rollback()
        raise click.ClickException("The API token was already revoked.") from error
    except (DomainError, SQLAlchemyError) as error:
        db.session.rollback()
        raise click.ClickException("The API token could not be revoked.") from error
    security_logger.log_api_token_revoked(token.prefix, actor.label)
    click.echo(f"API token {token.prefix} revoked.")


# A stored file younger than this may belong to an upload whose revision is
# not committed yet, so the cleanup leaves it for a later run.
ORPHAN_GRACE_SECONDS = 3600


@click.command("cleanup-document-files")
@click.option("--dry-run", is_flag=True, help="Report what would be deleted; delete nothing.")
@with_appcontext
def cleanup_document_files(dry_run: bool) -> None:
    """Delete stored attachment files that no document revision references.

    Equipment-check certificates, in the ``equipment-certificates`` subdirectory, and
    competence certificates, in ``competence-certificates``, are cleaned the same way
    against the certificates that reference them, and the company logo, in
    ``organization-logo``, against the saved settings. The database is only read, and every
    reference is read before anything is deleted. Files changed within the last hour are
    kept, and entries that are not stored files (such as uploads in progress) are never
    touched.
    """
    base = current_app.config["DOCUMENT_STORAGE_DIR"]
    if not os.path.isdir(base):
        raise click.ClickException(f"Document storage directory not found: {base}")
    # Never follow a symlink in place of a certificate directory: it could point anywhere.
    subdirectories = []  # (path, prefix, noun, column) of each file directory present
    for name, prefix, noun, column in (
            (equipment_certificates.SUBDIRECTORY, "Equipment certificates: ",
             "certificate file", EquipmentCheckCertificate.attachment_path),
            (competence.CERTIFICATE_SUBDIRECTORY, "Competence certificates: ",
             "competence certificate file", CompetenceCertificate.attachment_path),
            (organization_settings.LOGO_SUBDIRECTORY, "Organization logo: ",
             "logo file", OrganizationSettings.logo_archivo)):
        path = os.path.join(base, name)
        if os.path.isdir(path) and not os.path.islink(path):
            subdirectories.append((path, prefix, noun, column))
    # List before reading the references, so a file stored meanwhile is never an orphan.
    listing = document_files.stored_names(base)
    listings = [document_files.stored_names(path) for path, *_ in subdirectories]
    try:
        referenced = set(db.session.scalars(
            select(DocumentRevision.attachment_path)
            .where(DocumentRevision.attachment_path.is_not(None))))
        references = [set(db.session.scalars(select(column).where(column.is_not(None))))
                      for *_, column in subdirectories]
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException("The referenced files could not be read.") from error
    cutoff = time.time() - ORPHAN_GRACE_SECONDS
    failed = _clean_orphans(base, listing, referenced, cutoff, dry_run, prefix="", noun="file")
    for (path, prefix, noun, _), found, kept in zip(subdirectories, listings, references,
                                                    strict=True):
        failed += _clean_orphans(path, found, kept, cutoff, dry_run, prefix=prefix, noun=noun)
    if failed:
        raise click.ClickException(f"Could not delete: {', '.join(failed)}")


def _clean_orphans(base, listing, referenced, cutoff, dry_run, *, prefix, noun):
    """Report one directory and delete its old unreferenced files; return those that failed."""
    unreferenced = [entry for entry in listing.stored if entry.name not in referenced]
    orphans = [entry.name for entry in unreferenced if entry.modified <= cutoff]
    click.echo(
        f"{prefix}{len(listing.stored) - len(unreferenced)} referenced, {len(orphans)} orphaned, "
        f"{len(unreferenced) - len(orphans)} too recent, {listing.ignored} ignored."
    )
    if dry_run:
        click.echo(f"Dry run: would delete {len(orphans)} orphaned {noun}(s)"
                   + (f": {', '.join(orphans)}" if orphans else "."))
        return []
    failed = []
    for name in orphans:
        try:
            document_files.remove(base, name)
        except OSError:
            failed.append(name)
    click.echo(f"Deleted {len(orphans) - len(failed)} orphaned {noun}(s).")
    return failed


@click.command("seed-demo")
@with_appcontext
def seed_demo() -> None:
    """Fill an empty database with the fictional company Talleres Ejemplo.

    Refuses when any account exists: records are never deleted, so fictional
    data must not reach a system in use. The three demo accounts take the
    password in ISO9001_DEMO_PASSWORD, or a random one that is printed once.
    """
    try:
        if _user_exists():
            raise click.ClickException(
                "An account already exists; the demo data was not loaded. It can "
                "only be loaded into a new, empty database."
            )
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException(
            f"Existing accounts could not be checked: {_database_error_summary(error)}."
        ) from error

    password = os.environ.get("ISO9001_DEMO_PASSWORD")
    generated = password is None
    if generated:
        password = secrets.token_urlsafe(12)
    username, _, _ = demo.ACCOUNTS[0]
    _validate_admin_input(username, f"{username}@example.com", password, password)

    try:
        demo.load(db.session, password)
    except Exception as error:
        if isinstance(error, DomainError):
            detail = error.message
        elif isinstance(error, SQLAlchemyError):
            detail = _database_error_summary(error)
        else:
            detail = type(error).__name__
        raise click.ClickException(
            f"The demo data could not be loaded, so nothing was saved: {detail}"
        ) from error

    click.echo("Demo data loaded: Talleres Ejemplo, S.L. (fictional).")
    click.echo("Users: " + ", ".join(
        f"{name} ({role.lower()})" for name, role, _ in demo.ACCOUNTS))
    if generated:
        click.echo(f"Password: {password}")
        click.echo("Copy it now: it is shown only once. All three users share it.")
    else:
        click.echo("All three users take the password in ISO9001_DEMO_PASSWORD.")
    click.echo(
        "Sign in at the /login page of this installation "
        "(http://localhost:8000/login with Docker Compose)."
    )


def register_commands(app: Flask) -> None:
    """Register local administration commands on the application."""
    app.cli.add_command(create_admin)
    app.cli.add_command(seed_demo)
    app.cli.add_command(cleanup_document_files)
    app.cli.add_command(create_api_token)
    app.cli.add_command(list_api_tokens)
    app.cli.add_command(revoke_api_token)
