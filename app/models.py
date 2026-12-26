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

from __future__ import annotations

import enum
import hashlib
import hmac
from dataclasses import dataclass
from datetime import date, datetime

from flask import current_app
from flask_login import UserMixin
from itsdangerous import BadData, URLSafeTimedSerializer as Serializer
from sqlalchemy import BigInteger, Integer, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declared_attr, object_session

from .extensions import db


PASSWORD_RESET_SALT = 'password-reset-salt'
PASSWORD_STATE_DOMAIN = b'iso9001-password-reset-state-v1\x00'


@dataclass(frozen=True)
class ResetTokenVerification:
    """Verified reset subject and the password state used by its token."""

    user: User
    expected_password_hash: str

# Enum para definir los roles de usuario
class RoleEnum(enum.Enum):
    ADMINISTRADOR = 'Administrador'
    AUDITOR = 'Auditor'
    OPERATIVO = 'Operativo'

class RecordMetadataMixin:
    """Who created and last changed a record, and when.

    Columns are nullable with no default of any kind: services stamp them
    explicitly (see ``services.attribution``) and rows that predate the
    columns keep NULL instead of an invented attribution.
    """

    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)

    @declared_attr
    def created_by_id(cls):
        return db.Column(
            db.Integer,
            db.ForeignKey(
                'users.id',
                name=f'fk_{cls.__tablename__}_created_by_id_users',
                ondelete='SET NULL',
            ),
            nullable=True,
        )

    @declared_attr
    def updated_by_id(cls):
        return db.Column(
            db.Integer,
            db.ForeignKey(
                'users.id',
                name=f'fk_{cls.__tablename__}_updated_by_id_users',
                ondelete='SET NULL',
            ),
            nullable=True,
        )


def text_enum(enum_cls: type[enum.Enum], constraint: str, length: int = 20) -> db.Enum:
    """An enum stored as its member names in a text column, checked by ``constraint``.

    ``length`` is the column's size; it must fit the longest member name.
    """
    return db.Enum(
        enum_cls, native_enum=False, length=length, create_constraint=True, name=constraint
    )


class TipoContexto(enum.Enum):
    """Whether a context issue or an interested party is internal or external.

    Decisions OC1 and OC2 of ``organization-context`` (ISO 9001 clauses 4.1 and 4.2).
    """

    interna = 'Interna'
    externa = 'Externa'


# Modelo para almacenar Partes Interesadas
class ParteInteresada(RecordMetadataMixin, db.Model):
    """An interested party and its needs and expectations (ISO 9001 clause 4.2).

    Decision OC2 of ``organization-context`` adds its type, whether it is
    relevant (``pertinente``; NULL is "sin evaluar", as on the rows that
    predate it), an owner, the next review and whether it has climate-related
    requirements. A person who owns a party cannot be deleted.
    """

    __tablename__ = 'partes_interesadas'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_partes_interesadas_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_partes_interesadas_responsable_id', 'responsable_id'),
    )

    id_interesado = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True, index=True)
    necesidades_expectativas = db.Column(db.Text)
    requisitos_identificados = db.Column(db.Text)
    objetivo_estrategico = db.Column(db.Text)
    tipo = db.Column(text_enum(TipoContexto, 'ck_partes_interesadas_tipo'))
    pertinente = db.Column(db.Boolean)
    responsable_id = db.Column(db.Integer, nullable=True)
    fecha_revision = db.Column(db.Date)  # the next review
    requisitos_climaticos = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )

class StakeholderRequirement(RecordMetadataMixin, db.Model):
    """A requirement of an interested party and whether the QMS addresses it (4.2 c).

    ``addressed`` is a decision, never NULL, and ``how_addressed`` holds how the
    QMS addresses it (a process or an objective) or why it does not. A party that
    has requirements cannot be deleted (``ON DELETE RESTRICT``).
    """

    __tablename__ = 'stakeholder_requirements'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_stakeholder_requirements'),
        *(db.CheckConstraint(f'length(trim({column})) > 0',
                             name=f'ck_stakeholder_requirements_{column}')
          for column in ('requirement', 'how_addressed')),
        db.ForeignKeyConstraint(
            ['stakeholder_id'], ['partes_interesadas.id_interesado'],
            name='fk_stakeholder_requirements_stakeholder_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index('ix_stakeholder_requirements_stakeholder_id', 'stakeholder_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    stakeholder_id = db.Column(db.Integer, nullable=False)
    requirement = db.Column(db.Text, nullable=False)
    addressed = db.Column(db.Boolean, nullable=False)
    how_addressed = db.Column(db.Text, nullable=False)


# The processes a role is responsible for (decision D12 of ``quality-hardening``) and the
# responsibilities and authorities of a role as ordered items (``tipo`` tells the two lists
# apart). Plain tables, not audited themselves: the audit rows of a role carry ``procesos``,
# ``lista_responsabilidades`` and ``lista_autoridades`` when they change. The links are
# ``ON DELETE RESTRICT`` (a process a role cites cannot be deleted); the items go with their role.
rol_procesos = db.Table(
    'rol_procesos',
    db.Column('rol_id', db.Integer, nullable=False),
    db.Column('proceso_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('rol_id', 'proceso_id', name='pk_rol_procesos'),
    db.ForeignKeyConstraint(
        ['rol_id'], ['roles_responsabilidades.id_rol'],
        name='fk_rol_procesos_rol_id_roles_responsabilidades', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_rol_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_rol_procesos_proceso_id', 'proceso_id'),
)

rol_elementos = db.Table(
    'rol_elementos',
    db.Column('rol_id', db.Integer, nullable=False),
    db.Column('tipo', db.String(15), nullable=False),
    db.Column('posicion', db.Integer, nullable=False),
    db.Column('texto', db.String(500), nullable=False),
    db.PrimaryKeyConstraint('rol_id', 'tipo', 'posicion', name='pk_rol_elementos'),
    db.ForeignKeyConstraint(
        ['rol_id'], ['roles_responsabilidades.id_rol'],
        name='fk_rol_elementos_rol_id_roles_responsabilidades', ondelete='CASCADE',
    ),
    db.CheckConstraint("tipo IN ('responsabilidad', 'autoridad')", name='ck_rol_elementos_tipo'),
    db.CheckConstraint('posicion >= 1', name='ck_rol_elementos_posicion'),
    db.CheckConstraint('length(trim(texto)) > 0', name='ck_rol_elementos_texto'),
)


class RolResponsabilidad(RecordMetadataMixin, db.Model):
    """A QMS role, its responsibilities and its authorities (ISO 9001 clause 5.3).

    ``reporta_a_id`` is the role it reports to (decision PR3 of
    ``process-role-registers``): never itself (CHECK) nor, as
    ``services.roles_responsibilities`` checks, a role below it in the line.
    A role that others report to cannot be deleted (``ON DELETE RESTRICT``).
    """

    __tablename__ = 'roles_responsabilidades'
    __table_args__ = (
        db.CheckConstraint('reporta_a_id <> id_rol', name='ck_roles_responsabilidades_reporta_a'),
        db.ForeignKeyConstraint(
            ['reporta_a_id'], ['roles_responsabilidades.id_rol'],
            name='fk_roles_responsabilidades_reporta_a_id_roles_responsabilidades',
            ondelete='RESTRICT',
        ),
        db.Index('ix_roles_responsabilidades_reporta_a_id', 'reporta_a_id'),
    )

    id_rol = db.Column(db.Integer, primary_key=True)
    rol = db.Column(db.String(50), nullable=False, unique=True, index=True)
    compromiso_calidad = db.Column(db.Boolean, default=False)
    alta_direccion = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    descripcion_politica_calidad = db.Column(db.Text)
    # The old free text, kept read-only on the screens; the items (``rol_elementos``) replace it.
    responsabilidades = db.Column(db.Text)
    autoridades = db.Column(db.Text)
    reporta_a_id = db.Column(db.Integer, nullable=True)

    # Loaded on demand: most readers of roles (the competence matrix, the pickers) never need it.
    procesos = db.relationship(
        'ProcesoOperacion', secondary=rol_procesos, order_by='ProcesoOperacion.proceso',
    )

    @property
    def proceso_ids(self) -> list[int]:
        """Ids of the processes the role is responsible for, ascending."""
        return sorted(process.id_proceso for process in self.procesos)

class TipoRecursoCapacitacion(enum.Enum):
    """What kind of resource it is (ISO 9001 clause 7.1; decision D15 of ``quality-hardening``)."""

    material = 'Material'
    curso = 'Curso'
    plataforma = 'Plataforma'
    instalacion = 'Instalación'
    otro = 'Otro'


class EstadoRecursoCapacitacion(enum.Enum):
    """Whether a training resource is in use or retired (decision D15)."""

    activo = 'Activo'
    retirado = 'Retirado'


# Modelo para Recursos y Capacitación del personal
class RecursoCapacitacion(RecordMetadataMixin, db.Model):
    """A resource the organization needs and whether it needs training (clause 7.1).

    Decision D15 of ``quality-hardening`` adds its ``tipo`` (NULL on the rows that
    came before), its ``responsable_id`` (a person, ``ON DELETE RESTRICT``) and its
    ``estado``; rows that came before are ``activo``. Nothing cites a resource, so a
    retired one is only a mark.
    """

    __tablename__ = 'recursos_capacitacion'
    id_recurso = db.Column(db.Integer, primary_key=True)
    recurso_necesario = db.Column(db.Text, nullable=False)
    capacitacion_personal = db.Column(db.Boolean, default=False)
    descripcion_documentacion = db.Column(db.Text)
    tipo = db.Column(text_enum(TipoRecursoCapacitacion, 'ck_recursos_capacitacion_tipo'))
    # ``person_link`` is defined further down; this is the same column.
    responsable_id = db.Column(
        db.Integer,
        db.ForeignKey('personas.id', name='fk_recursos_capacitacion_responsable_id_personas',
                      ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    estado = db.Column(
        text_enum(EstadoRecursoCapacitacion, 'ck_recursos_capacitacion_estado'),
        nullable=False,
        default=EstadoRecursoCapacitacion.activo,
        server_default=EstadoRecursoCapacitacion.activo.name,
    )

class TipoProceso(enum.Enum):
    """Kind of process in the process map (ISO 9001 clause 4.4): stored by name, shown by value."""

    estrategico = 'Estratégico'
    operativo = 'Operativo'
    soporte = 'Soporte'


# How processes interact (4.4.1 b, decision PR1 of ``process-role-registers``).
# The relation is mutual: each pair is stored once, lower id first (CHECK), and
# ``services.process_operations`` reads it both ways. A plain table, not audited
# itself: changes are recorded on the process's own rows (``relacionados``). A
# process with relations cannot be deleted (``ON DELETE RESTRICT``).
proceso_relaciones = db.Table(
    'proceso_relaciones',
    db.Column('proceso_id', db.Integer, nullable=False),
    db.Column('relacionado_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('proceso_id', 'relacionado_id', name='pk_proceso_relaciones'),
    db.CheckConstraint('proceso_id < relacionado_id', name='ck_proceso_relaciones_orden'),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_proceso_relaciones_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['relacionado_id'], ['procesos_operacion.id_proceso'],
        name='fk_proceso_relaciones_relacionado_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_proceso_relaciones_relacionado_id', 'relacionado_id'),
)


# The documented information a process cites (decision D11 of ``quality-hardening``) and the
# sequence between processes: ``proceso_id`` delivers its outputs to ``siguiente_id``. Plain
# tables like ``nc_riesgos``, not audited themselves: changes are recorded on the process's own
# rows (``documentos``, ``anteriores``, ``siguientes``). Every key is ``ON DELETE RESTRICT``: a
# cited document and a process in a sequence cannot be deleted, and a process's links go first.
proceso_documentos = db.Table(
    'proceso_documentos',
    db.Column('proceso_id', db.Integer, nullable=False),
    db.Column('documento_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('proceso_id', 'documento_id', name='pk_proceso_documentos'),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_proceso_documentos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['documento_id'], ['documents.id'],
        name='fk_proceso_documentos_documento_id_documents', ondelete='RESTRICT',
    ),
    db.Index('ix_proceso_documentos_documento_id', 'documento_id'),
)

proceso_secuencia = db.Table(
    'proceso_secuencia',
    db.Column('proceso_id', db.Integer, nullable=False),
    db.Column('siguiente_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('proceso_id', 'siguiente_id', name='pk_proceso_secuencia'),
    db.CheckConstraint('proceso_id <> siguiente_id', name='ck_proceso_secuencia_distintos'),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_proceso_secuencia_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['siguiente_id'], ['procesos_operacion.id_proceso'],
        name='fk_proceso_secuencia_siguiente_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_proceso_secuencia_siguiente_id', 'siguiente_id'),
)


class ProcesoOperacion(RecordMetadataMixin, db.Model):
    """A QMS process (ISO 9001 clauses 4.4 and 8.1, decision PR1 of ``process-role-registers``).

    ``criterio_calidad`` holds the operating criteria; ``control_proveedor``
    and ``no_conformidad`` are legacy. The new columns are nullable, so rows
    that predate them stay valid. A person owning a process cannot be deleted.
    """

    __tablename__ = 'procesos_operacion'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_procesos_operacion_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_procesos_operacion_responsable_id', 'responsable_id'),
    )

    id_proceso = db.Column(db.Integer, primary_key=True)
    proceso = db.Column(db.String(100), nullable=False, unique=True, index=True)
    tipo = db.Column(text_enum(TipoProceso, 'ck_procesos_operacion_tipo'))
    responsable_id = db.Column(db.Integer, nullable=True)
    entradas = db.Column(db.Text)
    salidas = db.Column(db.Text)
    recursos = db.Column(db.Text)
    criterio_calidad = db.Column(db.Text)
    criterios_aceptacion = db.Column(db.Text)
    control_proveedor = db.Column(db.Boolean, default=False)
    no_conformidad = db.Column(db.Text)

    documentos = db.relationship(
        'Document', secondary=proceso_documentos, order_by='Document.code', lazy='selectin',
    )

    @property
    def documento_ids(self) -> list[int]:
        """Ids of the documents the process cites, ascending."""
        return sorted(document.id for document in self.documentos)

# Modelo para Auditorías e Indicadores
class AuditoriaIndicador(RecordMetadataMixin, db.Model):
    __tablename__ = 'auditorias_indicadores'
    id_auditoria = db.Column(db.Integer, primary_key=True)
    area_auditoria = db.Column(db.String(50), nullable=False)
    fecha_auditoria = db.Column(db.DateTime, default=datetime.utcnow)
    resultado = db.Column(db.Text)
    accion_correctiva = db.Column(db.Text)
    indicador_desempeno = db.Column(db.Text)

# Modelo para Usuarios (para autenticación y gestión de accesos)
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False, unique=True, index=True)
    email = db.Column(db.String(255), nullable=True, unique=True, index=True)
    password = db.Column(db.String(256), nullable=False)
    role = db.Column(db.Enum(RoleEnum), nullable=False, default=RoleEnum.OPERATIVO)
    # Users are deactivated, never deleted, so their records stay attributable.
    active = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    # Last successful web login (UTC); stamped by the login route only, never audited (D20).
    last_login = db.Column(db.DateTime(timezone=True), nullable=True)

    @property
    def is_active(self) -> bool:
        """Flask-Login hook: an inactive user cannot log in or keep a session.

        Fails closed: an unsaved user whose column default has not been
        applied yet (``None``) is not active.
        """
        return self.active is True

    @staticmethod
    def _password_state_fingerprint(password_hash: str) -> str:
        """Return a secret-keyed fingerprint for the current password state."""
        secret_key = current_app.config['SECRET_KEY']
        key = (
            secret_key.encode('utf-8')
            if isinstance(secret_key, str)
            else bytes(secret_key)
        )
        message = PASSWORD_STATE_DOMAIN + password_hash.encode('utf-8')
        return hmac.new(key, message, hashlib.sha256).hexdigest()

    def get_reset_token(self) -> str:
        """Generate a timed token bound to the current password state."""
        serializer = Serializer(current_app.config['SECRET_KEY'])
        return serializer.dumps(
            {
                'user_id': self.id,
                'password_fingerprint': self._password_state_fingerprint(
                    self.password
                ),
            },
            salt=PASSWORD_RESET_SALT,
        )

    @staticmethod
    def verify_reset_token(
        token: str,
        expires_sec: int = 3600,
    ) -> ResetTokenVerification | None:
        """Verify a timed reset token against the user's password state."""
        serializer = Serializer(current_app.config['SECRET_KEY'])
        try:
            data = serializer.loads(
                token,
                salt=PASSWORD_RESET_SALT,
                max_age=expires_sec,
            )
        except (BadData, TypeError, ValueError):
            return None

        if not isinstance(data, dict) or set(data) != {
            'user_id',
            'password_fingerprint',
        }:
            return None

        user_id = data['user_id']
        fingerprint = data['password_fingerprint']
        if (
            type(user_id) is not int
            or user_id <= 0
            or not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or not fingerprint.isascii()
            or any(
                character not in '0123456789abcdef'
                for character in fingerprint
            )
        ):
            return None

        try:
            user = db.session.get(User, user_id)
        except SQLAlchemyError:
            try:
                db.session.rollback()
            except SQLAlchemyError:
                pass
            return None
        if user is None or not user.is_active:
            return None

        expected_fingerprint = User._password_state_fingerprint(user.password)
        if not hmac.compare_digest(fingerprint, expected_fingerprint):
            return None

        return ResetTokenVerification(
            user=user,
            expected_password_hash=user.password,
        )

    @staticmethod
    def update_password_from_reset(
        user_id: int,
        expected_password_hash: str,
        new_password_hash: str,
    ) -> bool:
        """Atomically replace a password only if its verified state is current.

        The user must still be active, so a deactivation that lands between
        verification and update still wins.
        """
        try:
            result = db.session.execute(
                db.update(User)
                .where(
                    User.id == user_id,
                    User.password == expected_password_hash,
                    User.active.is_(True),
                )
                .values(password=new_password_hash)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount == 1:
                db.session.commit()
                return True
        except SQLAlchemyError:
            pass

        try:
            db.session.rollback()
        except SQLAlchemyError:
            pass
        return False

    def __repr__(self):
        return f'<User {self.username}>'

# Roles (``RolResponsabilidad``) held by each person; a plain table, not audited
# itself: role changes are recorded on the person's audit row.
persona_roles = db.Table(
    'persona_roles',
    db.Column('persona_id', db.Integer, nullable=False),
    db.Column('rol_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('persona_id', 'rol_id', name='pk_persona_roles'),
    db.ForeignKeyConstraint(
        ['persona_id'],
        ['personas.id'],
        name='fk_persona_roles_persona_id_personas',
        ondelete='CASCADE',
    ),
    db.ForeignKeyConstraint(
        ['rol_id'],
        ['roles_responsabilidades.id_rol'],
        name='fk_persona_roles_rol_id_roles_responsabilidades',
        ondelete='CASCADE',
    ),
    db.Index('ix_persona_roles_rol_id', 'rol_id'),
)


class Person(RecordMetadataMixin, db.Model):
    """Someone who does work under the QMS (ISO 9001 clauses 5.3 and 7.2).

    Separate from login accounts: a person may be linked to at most one user
    (``user_id``, unique) and holds any number of QMS roles. People are
    deactivated (``activo``) rather than deleted once other records cite them.
    """

    __tablename__ = 'personas'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name='fk_personas_user_id_users',
            ondelete='SET NULL',
        ),
        db.UniqueConstraint('user_id', name='uq_personas_user_id'),
        db.UniqueConstraint('email', name='uq_personas_email'),
        db.Index('ix_personas_nombre', 'nombre'),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(255), nullable=True)  # stored lower-cased
    user_id = db.Column(db.Integer, nullable=True)
    activo = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    notas = db.Column(db.Text)

    # One-way on purpose: a back-reference would mark roles as changed (and
    # unaudited) whenever a person's roles change.
    roles = db.relationship(
        'RolResponsabilidad',
        secondary=persona_roles,
        order_by='RolResponsabilidad.rol',
        lazy='selectin',
    )

    @property
    def rol_ids(self) -> list[int]:
        """Ids of the roles held, ascending."""
        return sorted(role.id_rol for role in self.roles)

    def __repr__(self):
        return f'<Person {self.id} {self.nombre}>'


def person_link(table: str, column: str):
    """A nullable reference to ``personas`` that keeps a cited person from being deleted.

    Used where a record also keeps its legacy free-text name (decision Q4 of
    ``qms-people``); people are deactivated instead of deleted once cited.
    """
    return db.Column(
        db.Integer,
        db.ForeignKey(
            'personas.id',
            name=f'fk_{table}_{column}_personas',
            ondelete='RESTRICT',
        ),
        nullable=True,
        index=True,
    )


class CompetenceType(enum.Enum):
    """What a role requires (ISO 9001 clause 7.2): stored by name, shown by value."""

    educacion = 'Educación'
    formacion = 'Formación'
    habilidad = 'Habilidad'
    experiencia = 'Experiencia'


class CompetenceEvaluation(enum.Enum):
    """Effectiveness of the action taken to acquire a competence (decision Q5)."""

    pendiente = 'Pendiente'
    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'


class CompetenceRequirement(RecordMetadataMixin, db.Model):
    """Competence a role (``RolResponsabilidad``) requires (ISO 9001 clause 7.2)."""

    __tablename__ = 'competencias_requeridas'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['rol_id'],
            ['roles_responsabilidades.id_rol'],
            name='fk_competencias_requeridas_rol_id_roles_responsabilidades',
            ondelete='RESTRICT',
        ),
        db.Index('ix_competencias_requeridas_rol_id', 'rol_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    rol_id = db.Column(db.Integer, nullable=False)
    tipo = db.Column(
        text_enum(CompetenceType, 'ck_competencias_requeridas_tipo'), nullable=False
    )
    descripcion = db.Column(db.String(500), nullable=False)
    criterio = db.Column(db.Text)  # how the competence is evidenced


class CompetenceRecord(RecordMetadataMixin, db.Model):
    """Competence a person has demonstrated, with its evidence (ISO 9001 clause 7.2).

    It may meet a requirement and cite a training as evidence (decision Q5);
    deleting the training only clears the link. ``evaluacion_eficacia`` other
    than ``pendiente`` needs ``fecha_evaluacion`` and ``evaluador_id`` (a rule
    of ``services.competence``).
    """

    __tablename__ = 'competencias_acreditadas'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['persona_id'],
            ['personas.id'],
            name='fk_competencias_acreditadas_persona_id_personas',
            ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['requisito_id'],
            ['competencias_requeridas.id'],
            name='fk_competencias_acreditadas_requisito_id',  # the long form exceeds 63
            ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['capacitacion_id'],
            ['capacitaciones.id'],
            name='fk_competencias_acreditadas_capacitacion_id_capacitaciones',
            ondelete='SET NULL',
        ),
        db.ForeignKeyConstraint(
            ['evaluador_id'],
            ['personas.id'],
            name='fk_competencias_acreditadas_evaluador_id_personas',
            ondelete='RESTRICT',
        ),
        db.Index('ix_competencias_acreditadas_persona_id', 'persona_id'),
        db.Index('ix_competencias_acreditadas_requisito_id', 'requisito_id'),
        db.Index('ix_competencias_acreditadas_capacitacion_id', 'capacitacion_id'),
        db.Index('ix_competencias_acreditadas_evaluador_id', 'evaluador_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, nullable=False)
    requisito_id = db.Column(db.Integer, nullable=True)
    evidencia = db.Column(db.String(500), nullable=False)  # text or a reference
    capacitacion_id = db.Column(db.Integer, nullable=True)
    fecha_obtencion = db.Column(db.Date, nullable=False)
    fecha_caducidad = db.Column(db.Date)
    evaluacion_eficacia = db.Column(
        text_enum(CompetenceEvaluation, 'ck_competencias_acreditadas_evaluacion_eficacia'),
        nullable=False,
        default=CompetenceEvaluation.pendiente,
        server_default=CompetenceEvaluation.pendiente.name,
    )
    fecha_evaluacion = db.Column(db.Date)
    evaluador_id = db.Column(db.Integer, nullable=True)
    # Loaded with the record: the person's page and the MCP tools list them.
    certificados = db.relationship(
        'CompetenceCertificate', viewonly=True, lazy='selectin',
        order_by='CompetenceCertificate.id',
    )


class CompetenceCertificate(RecordMetadataMixin, db.Model):
    """A certificate file attached to a competence record (clause 7.2, decision D16).

    The file lives in the document storage directory, in its own subdirectory
    (``services.competence.certificate_storage``), under the random name in
    ``attachment_path``; the row keeps the display name, size, SHA-256 and the type
    sniffed from the content (PDF, PNG or JPEG). A record with certificates cannot be
    deleted (``ON DELETE RESTRICT``): each certificate goes first, with its reason.
    """

    __tablename__ = 'competencias_certificados'
    __table_args__ = (
        db.CheckConstraint('attachment_size > 0', name='ck_competencias_certificados_size'),
        db.CheckConstraint(
            "attachment_mime IN ('application/pdf', 'image/png', 'image/jpeg')",
            name='ck_competencias_certificados_mime',
        ),
        db.ForeignKeyConstraint(
            ['competencia_id'], ['competencias_acreditadas.id'],
            name='fk_competencias_certificados_competencia_id', ondelete='RESTRICT',
        ),
        db.UniqueConstraint('attachment_path', name='uq_competencias_certificados_attachment_path'),
        db.Index('ix_competencias_certificados_competencia_id', 'competencia_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    competencia_id = db.Column(db.Integer, nullable=False)
    attachment_path = db.Column(db.String(32), nullable=False)
    attachment_name = db.Column(db.String(255), nullable=False)
    attachment_size = db.Column(db.Integer, nullable=False)
    attachment_sha256 = db.Column(db.String(64), nullable=False)
    attachment_mime = db.Column(db.String(100), nullable=False)


class EstadoNoConformidad(enum.Enum):
    """Where a nonconformity stands (ISO 9001 clause 10.2, decision N2 of ``nc-capa-loop``).

    Only the service changes it (``nonconformities``); ``cerrada`` and
    ``cancelada`` are terminal until an administrator reopens the record.
    """

    abierta = 'Abierta'
    accion_planificada = 'Acción planificada'
    en_verificacion = 'En verificación'
    cerrada = 'Cerrada'
    cancelada = 'Cancelada'


class OrigenNoConformidad(enum.Enum):
    """Where a nonconformity was detected (decision N1)."""

    auditoria = 'Auditoría'
    cliente = 'Cliente'
    proceso = 'Proceso'
    proveedor = 'Proveedor'
    otro = 'Otro'


class GravedadNoConformidad(enum.Enum):
    """How serious a nonconformity is (decision N1)."""

    mayor = 'Mayor'
    menor = 'Menor'
    observacion = 'Observación'


class TratamientoSalidaNoConforme(enum.Enum):
    """Disposition of a nonconforming output (ISO 9001 clause 8.7)."""

    correccion = 'Corrección'
    separacion = 'Separación'
    devolucion = 'Devolución'
    concesion = 'Concesión'
    reproceso = 'Reproceso'
    desecho = 'Desecho'


# A CHECK must reject NULL treatment with concession data, not evaluate UNKNOWN.
_OUTPUT_CONCESSION = (
    "(tratamiento IS NOT NULL AND tratamiento = 'concesion' "
    "AND concesion_autorizada_por_id IS NOT NULL AND fecha_concesion IS NOT NULL) OR "
    "((tratamiento IS NULL OR tratamiento <> 'concesion') "
    "AND concesion_autorizada_por_id IS NULL AND fecha_concesion IS NULL)"
)


# Modelo para registrar No Conformidades dentro del SGC
# What a nonconformity cites for clause 10.2: the risks and the opportunities updated
# because of it and the other nonconformities similar to it. Plain tables like
# ``cambio_roles``: their changes are recorded on the nonconformity's own audit rows
# (``riesgos``, ``oportunidades``, ``similares``). Every key is ``ON DELETE RESTRICT``:
# a cited record cannot be deleted, and a citing nonconformity's links go before it.
nc_riesgos = db.Table(
    'nc_riesgos',
    db.Column('nc_id', db.Integer, nullable=False),
    db.Column('riesgo_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('nc_id', 'riesgo_id', name='pk_nc_riesgos'),
    db.ForeignKeyConstraint(
        ['nc_id'], ['no_conformidades.id'],
        name='fk_nc_riesgos_nc_id_no_conformidades', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['riesgo_id'], ['riesgos.id'],
        name='fk_nc_riesgos_riesgo_id_riesgos', ondelete='RESTRICT',
    ),
    db.Index('ix_nc_riesgos_riesgo_id', 'riesgo_id'),
)

nc_oportunidades = db.Table(
    'nc_oportunidades',
    db.Column('nc_id', db.Integer, nullable=False),
    db.Column('oportunidad_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('nc_id', 'oportunidad_id', name='pk_nc_oportunidades'),
    db.ForeignKeyConstraint(
        ['nc_id'], ['no_conformidades.id'],
        name='fk_nc_oportunidades_nc_id_no_conformidades', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['oportunidad_id'], ['oportunidades.id'],
        name='fk_nc_oportunidades_oportunidad_id_oportunidades', ondelete='RESTRICT',
    ),
    db.Index('ix_nc_oportunidades_oportunidad_id', 'oportunidad_id'),
)

# A directed citation: ``nc_id`` names ``similar_id`` as similar to it. The CHECK
# refuses a nonconformity citing itself.
nc_similares = db.Table(
    'nc_similares',
    db.Column('nc_id', db.Integer, nullable=False),
    db.Column('similar_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('nc_id', 'similar_id', name='pk_nc_similares'),
    db.ForeignKeyConstraint(
        ['nc_id'], ['no_conformidades.id'],
        name='fk_nc_similares_nc_id_no_conformidades', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['similar_id'], ['no_conformidades.id'],
        name='fk_nc_similares_similar_id_no_conformidades', ondelete='RESTRICT',
    ),
    db.CheckConstraint('nc_id <> similar_id', name='ck_nc_similares_distinct'),
    db.Index('ix_nc_similares_similar_id', 'similar_id'),
)


class NoConformidad(RecordMetadataMixin, db.Model):
    """A nonconformity and its output disposition (ISO 9001 clauses 8.7 and 10.2).

    One whose origin is ``proveedor`` may name the external provider that caused
    it (``proveedor_id``, decision EP4 of ``external-providers``); the CHECK refuses
    a provider with any other origin, and a provider named here cannot be deleted.
    """

    __tablename__ = 'no_conformidades'
    __table_args__ = (
        db.CheckConstraint("proveedor_id IS NULL OR origen = 'proveedor'",
                           name='ck_no_conformidades_proveedor'),
        db.CheckConstraint(_OUTPUT_CONCESSION, name='ck_no_conformidades_concesion'),
        db.CheckConstraint('cantidad > 0', name='ck_no_conformidades_cantidad'),
        db.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_no_conformidades_proceso_id_procesos_operacion', ondelete='RESTRICT',
        ),
        db.Index('ix_no_conformidades_proceso_id', 'proceso_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    descripcion = db.Column(db.Text, nullable=False)
    fecha_detectada = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    responsable = db.Column(db.String(50))  # legacy free text, kept as written
    responsable_id = person_link('no_conformidades', 'responsable_id')
    proceso_id = db.Column(db.Integer, nullable=True)
    tratamiento = db.Column(text_enum(TratamientoSalidaNoConforme, 'ck_no_conformidades_tratamiento'))
    concesion_autorizada_por_id = person_link('no_conformidades', 'concesion_autorizada_por_id')
    fecha_concesion = db.Column(db.Date)
    justificacion_concesion = db.Column(db.Text)
    estado = db.Column(
        text_enum(EstadoNoConformidad, 'ck_no_conformidades_estado'),
        nullable=False,
        default=EstadoNoConformidad.abierta,
        server_default=EstadoNoConformidad.abierta.name,
    )
    origen = db.Column(text_enum(OrigenNoConformidad, 'ck_no_conformidades_origen'))
    gravedad = db.Column(text_enum(GravedadNoConformidad, 'ck_no_conformidades_gravedad'))
    contencion = db.Column(db.Text)  # immediate containment of the effects
    causa_raiz = db.Column(db.Text)
    # Legacy free text (decision N6): kept and shown read-only, no longer written (D3).
    accion_correctiva = db.Column(db.Text)
    producto_servicio = db.Column(db.String(200))  # product or service affected (8.7)
    lote = db.Column(db.String(100))  # lot or batch
    cantidad = db.Column(db.Numeric(12, 3))  # quantity affected, positive
    fecha_cierre = db.Column(db.Date)  # set on closing or cancelling, cleared on reopening
    # Who closed it and when (D20): set by ``nonconformities.close``, cleared on reopening;
    # never set by a cancellation, and empty for closings made before these columns existed.
    closed_by_id = db.Column(
        db.Integer,
        db.ForeignKey('users.id', name='fk_no_conformidades_closed_by_id_users',
                      ondelete='SET NULL'),
        nullable=True,
    )
    closed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    motivo_cancelacion = db.Column(db.Text)
    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey('proveedores.id', name='fk_no_conformidades_proveedor_id_proveedores',
                      ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    riesgos = db.relationship('Riesgo', secondary=nc_riesgos, order_by='Riesgo.id',
                              lazy='selectin')
    oportunidades = db.relationship('Oportunidad', secondary=nc_oportunidades,
                                    order_by='Oportunidad.id', lazy='selectin')
    similares = db.relationship(
        'NoConformidad', secondary=nc_similares, lazy='selectin',
        primaryjoin='NoConformidad.id == nc_similares.c.nc_id',
        secondaryjoin='NoConformidad.id == nc_similares.c.similar_id',
        order_by='NoConformidad.id')
    # The nonconformities that cite this one as similar; read-only, written from their side.
    citada_por = db.relationship(
        'NoConformidad', secondary=nc_similares, viewonly=True,
        primaryjoin='NoConformidad.id == nc_similares.c.similar_id',
        secondaryjoin='NoConformidad.id == nc_similares.c.nc_id',
        order_by='NoConformidad.id')

    @property
    def riesgo_ids(self) -> list[int]:
        """Ids of the cited risks, ascending."""
        return sorted(risk.id for risk in self.riesgos)

    @property
    def oportunidad_ids(self) -> list[int]:
        """Ids of the cited opportunities, ascending."""
        return sorted(opportunity.id for opportunity in self.oportunidades)

    @property
    def similar_ids(self) -> list[int]:
        """Ids of the nonconformities cited as similar, ascending."""
        return sorted(similar.id for similar in self.similares)


class ResultadoVerificacion(enum.Enum):
    """Outcome of verifying a corrective action's effectiveness (decision N3)."""

    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'


class EstadoAccionCorrectiva(enum.Enum):
    """Where a corrective action stands; derived from its dates and verification."""

    planificada = 'Planificada'
    realizada = 'Realizada'
    verificada_eficaz = 'Verificada eficaz'
    verificada_no_eficaz = 'Verificada no eficaz'


class AccionCorrectiva(RecordMetadataMixin, db.Model):
    """A corrective action taken on a nonconformity (ISO 9001 clause 10.2, decision N3).

    Its status is derived (``estado``), never stored. The verification columns
    are written only by ``services.corrective_actions.verify``; the service
    also keeps the nonconformity's state in step with its actions (N5).
    """

    __tablename__ = 'acciones_correctivas'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['no_conformidad_id'],
            ['no_conformidades.id'],
            name='fk_acciones_correctivas_no_conformidad_id_no_conformidades',
            ondelete='CASCADE',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'],
            ['personas.id'],
            name='fk_acciones_correctivas_responsable_id_personas',
            ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['verificador_id'],
            ['personas.id'],
            name='fk_acciones_correctivas_verificador_id_personas',
            ondelete='RESTRICT',
        ),
        db.Index('ix_acciones_correctivas_no_conformidad_id', 'no_conformidad_id'),
        db.Index('ix_acciones_correctivas_responsable_id', 'responsable_id'),
        db.Index('ix_acciones_correctivas_verificador_id', 'verificador_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    no_conformidad_id = db.Column(db.Integer, nullable=False)
    descripcion = db.Column(db.String(1000), nullable=False)
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_prevista = db.Column(db.Date, nullable=False)
    fecha_realizada = db.Column(db.Date)
    resultado_verificacion = db.Column(
        text_enum(ResultadoVerificacion, 'ck_acciones_correctivas_resultado_verificacion')
    )
    fecha_verificacion = db.Column(db.Date)
    verificador_id = db.Column(db.Integer, nullable=True)
    evidencia_verificacion = db.Column(db.Text)

    @property
    def estado(self) -> EstadoAccionCorrectiva:
        """Planificada until done, then Realizada until verified, then the result."""
        if self.resultado_verificacion is ResultadoVerificacion.eficaz:
            return EstadoAccionCorrectiva.verificada_eficaz
        if self.resultado_verificacion is ResultadoVerificacion.no_eficaz:
            return EstadoAccionCorrectiva.verificada_no_eficaz
        if self.fecha_realizada is not None:
            return EstadoAccionCorrectiva.realizada
        return EstadoAccionCorrectiva.planificada

class CanalContacto(enum.Enum):
    telefono = 'Teléfono'
    email = 'Correo electrónico'
    presencial = 'Presencial'
    web = 'Web'
    escrito = 'Escrito'
    otro = 'Otro'


class TipoEncuesta(enum.Enum):
    postventa = 'Postventa'
    periodica = 'Periódica'
    puntual = 'Puntual'
    otra = 'Otra'


class EstadoReclamacion(enum.Enum):
    recibida = 'Recibida'
    respondida = 'Respondida'
    cerrada = 'Cerrada'
    cancelada = 'Cancelada'


class Cliente(RecordMetadataMixin, db.Model):
    """Customer master data (ISO 9001 clause 8.2); cited customers cannot be deleted."""

    __tablename__ = 'clientes'
    __table_args__ = (
        db.UniqueConstraint('nombre', name='uq_clientes_nombre'),
        db.UniqueConstraint('nif', name='uq_clientes_nif'),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    nif = db.Column(db.String(20))
    contacto = db.Column(db.String(150))
    email = db.Column(db.String(255))
    telefono = db.Column(db.String(30))
    notas = db.Column(db.Text)


_COMPLAINT_RESPONSE = (
    "(estado IN ('respondida','cerrada') AND respuesta IS NOT NULL "
    "AND fecha_respuesta IS NOT NULL) OR (estado IN ('recibida','cancelada') "
    "AND respuesta IS NULL AND fecha_respuesta IS NULL)"
)
_COMPLAINT_CLOSING = (
    "(estado = 'cerrada' AND fecha_cierre IS NOT NULL) OR "
    "(estado <> 'cerrada' AND fecha_cierre IS NULL)"
)
_COMPLAINT_CANCELLATION = (
    "(estado = 'cancelada' AND motivo_cancelacion IS NOT NULL) OR "
    "(estado <> 'cancelada' AND motivo_cancelacion IS NULL)"
)


class Reclamacion(RecordMetadataMixin, db.Model):
    """A customer's complaint and response (9.1.2); transitions are service-only."""

    __tablename__ = 'reclamaciones'
    __table_args__ = (
        db.CheckConstraint(_COMPLAINT_RESPONSE, name='ck_reclamaciones_respuesta'),
        db.CheckConstraint(_COMPLAINT_CLOSING, name='ck_reclamaciones_cierre'),
        db.CheckConstraint(_COMPLAINT_CANCELLATION, name='ck_reclamaciones_cancelacion'),
    )

    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(
        db.Integer, db.ForeignKey('clientes.id', name='fk_reclamaciones_cliente_id_clientes',
                                  ondelete='RESTRICT'), nullable=False, index=True)
    fecha_recepcion = db.Column(db.Date, nullable=False, default=date.today)
    descripcion = db.Column(db.Text, nullable=False)
    canal = db.Column(text_enum(CanalContacto, 'ck_reclamaciones_canal'))
    estado = db.Column(text_enum(EstadoReclamacion, 'ck_reclamaciones_estado'), nullable=False,
                       default=EstadoReclamacion.recibida, server_default='recibida')
    respuesta = db.Column(db.Text)
    fecha_respuesta = db.Column(db.Date)
    fecha_cierre = db.Column(db.Date)
    motivo_cancelacion = db.Column(db.Text)
    no_conformidad_id = db.Column(
        db.Integer, db.ForeignKey('no_conformidades.id',
                                  name='fk_reclamaciones_no_conformidad_id_no_conformidades',
                                  ondelete='RESTRICT'), nullable=True, index=True)
    customer = db.relationship('Cliente', lazy='selectin')


# Modelo para almacenar resultados de Satisfacción del Cliente
class SatisfaccionCliente(RecordMetadataMixin, db.Model):
    __tablename__ = 'satisfaccion_cliente'
    id = db.Column(db.Integer, primary_key=True)
    fecha_encuesta = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    cliente_id = db.Column(
        db.Integer, db.ForeignKey('clientes.id', name='fk_satisfaccion_cliente_cliente_id_clientes',
                                  ondelete='RESTRICT'), nullable=False, index=True)
    tipo_encuesta = db.Column(
        text_enum(TipoEncuesta, 'ck_satisfaccion_cliente_tipo_encuesta'), nullable=False,
        default=TipoEncuesta.otra, server_default='otra')
    canal = db.Column(text_enum(CanalContacto, 'ck_satisfaccion_cliente_canal'), nullable=False,
                      default=CanalContacto.otro, server_default='otro')
    puntuacion = db.Column(db.Integer, nullable=False)
    comentarios = db.Column(db.Text)
    customer = db.relationship('Cliente', lazy='selectin')

class IndicadorSatisfaccion(enum.Enum):
    media_encuestas = 'Puntuación media de encuestas'
    numero_reclamaciones = 'Número de reclamaciones'
    plazo_respuesta = 'Plazo medio de respuesta a reclamaciones'


class SentidoMetaSatisfaccion(enum.Enum):
    minimo = 'Mínimo'
    maximo = 'Máximo'


class MetaSatisfaccion(RecordMetadataMixin, db.Model):
    """Editable period target (9.1.2); retire instead of deleting."""

    __tablename__ = 'metas_satisfaccion'
    __table_args__ = (
        db.CheckConstraint('periodo_hasta >= periodo_desde', name='ck_metas_satisfaccion_periodo'),
        db.CheckConstraint('valor_objetivo >= 0', name='ck_metas_satisfaccion_valor'),
        db.CheckConstraint("indicador <> 'media_encuestas' OR valor_objetivo BETWEEN 1 AND 10",
                           name='ck_metas_satisfaccion_escala'),
        db.CheckConstraint("indicador <> 'numero_reclamaciones' OR valor_objetivo = floor(valor_objetivo)",
                           name='ck_metas_satisfaccion_entero'),
    )

    id = db.Column(db.Integer, primary_key=True)
    periodo_desde = db.Column(db.Date, nullable=False)
    periodo_hasta = db.Column(db.Date, nullable=False)
    indicador = db.Column(text_enum(IndicadorSatisfaccion, 'ck_metas_satisfaccion_indicador', 25),
                          nullable=False)
    valor_objetivo = db.Column(db.Numeric(12, 4), nullable=False)
    sentido = db.Column(text_enum(SentidoMetaSatisfaccion, 'ck_metas_satisfaccion_sentido'),
                        nullable=False)
    responsable_id = person_link('metas_satisfaccion', 'responsable_id')
    retirada = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    notas = db.Column(db.Text)


class ResultadoEvaluacionCapacitacion(enum.Enum):
    """The result of the final evaluation of a training (decision D16): stored by name."""

    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'
    pendiente = 'Pendiente'


# Modelo para registrar Capacitaciones del Personal
class Capacitacion(RecordMetadataMixin, db.Model):
    __tablename__ = 'capacitaciones'
    id = db.Column(db.Integer, primary_key=True)
    tema = db.Column(db.String(100), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    personal = db.Column(db.String(100), nullable=False)  # legacy free text
    persona_id = person_link('capacitaciones', 'persona_id')
    duracion_horas = db.Column(db.Integer)
    evaluacion_final = db.Column(db.String(20))  # legacy free text: read-only (D16)
    # The final evaluation (clause 7.2, decision D16 of ``quality-hardening``): a result other
    # than ``pendiente`` needs its date and its evaluator (a rule of ``services.training``).
    evaluacion_resultado = db.Column(
        text_enum(ResultadoEvaluacionCapacitacion, 'ck_capacitaciones_evaluacion_resultado'),
        nullable=False,
        default=ResultadoEvaluacionCapacitacion.pendiente,
        server_default=ResultadoEvaluacionCapacitacion.pendiente.name,
    )
    fecha_evaluacion = db.Column(db.Date)
    evaluador_id = person_link('capacitaciones', 'evaluador_id')
    evaluacion_comentario = db.Column(db.Text)

# Enum para definir el estado de las auditorías
class EstadoAuditoriaEnum(enum.Enum):
    PENDIENTE = 'Pendiente'
    EN_PROCESO = 'En Proceso'
    COMPLETADA = 'Completada'
    CANCELADA = 'Cancelada'

class EstadoProgramaAuditoria(enum.Enum):
    """Where a yearly audit programme stands (decision AP1 of ``audit-programme``).

    Only ``services.audit_programmes.approve`` moves it, and only forward.
    """

    borrador = 'Borrador'
    aprobado = 'Aprobado'


# An approved programme records when and by whom; a draft records neither.
_PROGRAMME_APPROVAL = (
    "(estado = 'borrador' AND aprobado_en IS NULL AND aprobado_por_id IS NULL) OR "
    "(estado = 'aprobado' AND aprobado_en IS NOT NULL AND aprobado_por_id IS NOT NULL)"
)


class ProgramaAuditoria(RecordMetadataMixin, db.Model):
    """The internal audit programme of one year (ISO 9001 clause 9.2.2, decision AP1).

    One per year, with objectives and scope. An administrator approves a
    draft, recording the date and the approving person; an approved
    programme's year never changes (``services.audit_programmes``).
    """

    __tablename__ = 'programas_auditoria'
    __table_args__ = (
        db.UniqueConstraint('anio', name='uq_programas_auditoria_anio'),
        db.CheckConstraint('anio BETWEEN 2000 AND 2100', name='ck_programas_auditoria_anio'),
        db.CheckConstraint(_PROGRAMME_APPROVAL, name='ck_programas_auditoria_aprobacion'),
        db.ForeignKeyConstraint(
            ['aprobado_por_id'], ['personas.id'],
            name='fk_programas_auditoria_aprobado_por_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_programas_auditoria_aprobado_por_id', 'aprobado_por_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    anio = db.Column(db.Integer, nullable=False)
    objetivos = db.Column(db.Text, nullable=False)
    alcance = db.Column(db.Text, nullable=False)
    estado = db.Column(
        text_enum(EstadoProgramaAuditoria, 'ck_programas_auditoria_estado'),
        nullable=False,
        default=EstadoProgramaAuditoria.borrador,
        server_default=EstadoProgramaAuditoria.borrador.name,
    )
    aprobado_en = db.Column(db.Date)
    aprobado_por_id = db.Column(db.Integer, nullable=True)

    def __repr__(self):
        return f'<ProgramaAuditoria {self.anio}>'


class FrecuenciaAuditoria(enum.Enum):
    """How often a process is audited (ISO 9001 clause 9.2.2 a; decision D6 of ``quality-hardening``)."""

    mensual = 'Mensual'
    trimestral = 'Trimestral'
    semestral = 'Semestral'
    anual = 'Anual'
    bienal = 'Bienal'


class MetodoAuditoria(enum.Enum):
    """How a process is audited (ISO 9001 clause 9.2.2 a; decision D6 of ``quality-hardening``)."""

    presencial = 'En el lugar'
    remota = 'A distancia'
    documental = 'Revisión documental'
    mixta = 'Mixta'


class ConclusionAuditoria(enum.Enum):
    """The conclusion of an audit report (ISO 9001 clause 9.2.2 e; decision D5 of ``quality-hardening``)."""

    conforme = 'Conforme'
    con_observaciones = 'Conforme con observaciones'
    no_conforme = 'No conforme'


class ProgramaProceso(RecordMetadataMixin, db.Model):
    """A process an audit programme covers, with its frequency, method and importance (9.2.2 a).

    One line per programme and process (``uq_programa_procesos_pair``). ``importancia``
    says why the process matters: the results of earlier audits or its risks. Both keys
    are ``ON DELETE RESTRICT``: a programme's lines go before it
    (``services.audit_programmes``) and a process a line cites cannot be deleted.
    """

    __tablename__ = 'programa_procesos'
    __table_args__ = (
        db.UniqueConstraint('programa_id', 'proceso_id', name='uq_programa_procesos_pair'),
        db.CheckConstraint('length(trim(importancia)) > 0', name='ck_programa_procesos_importancia'),
        db.ForeignKeyConstraint(
            ['programa_id'], ['programas_auditoria.id'],
            name='fk_programa_procesos_programa_id_programas_auditoria', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_programa_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
        ),
        db.Index('ix_programa_procesos_proceso_id', 'proceso_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    programa_id = db.Column(db.Integer, nullable=False)
    proceso_id = db.Column(db.Integer, nullable=False)
    frecuencia = db.Column(text_enum(FrecuenciaAuditoria, 'ck_programa_procesos_frecuencia'),
                           nullable=False)
    metodo = db.Column(text_enum(MetodoAuditoria, 'ck_programa_procesos_metodo'), nullable=False)
    importancia = db.Column(db.String(1000), nullable=False)

    def __repr__(self):
        return f'<ProgramaProceso {self.programa_id} {self.proceso_id}>'


# The audit team (decision AP2); a plain table, not audited itself: team
# changes are recorded on the audit's own rows (``equipo_ids``).
auditoria_equipo = db.Table(
    'auditoria_equipo',
    db.Column('auditoria_id', db.Integer, nullable=False),
    db.Column('persona_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('auditoria_id', 'persona_id', name='pk_auditoria_equipo'),
    db.ForeignKeyConstraint(
        ['auditoria_id'], ['auditorias.id'],
        name='fk_auditoria_equipo_auditoria_id_auditorias', ondelete='CASCADE',
    ),
    db.ForeignKeyConstraint(
        ['persona_id'], ['personas.id'],
        name='fk_auditoria_equipo_persona_id_personas', ondelete='RESTRICT',
    ),
    db.Index('ix_auditoria_equipo_persona_id', 'persona_id'),
)


# The processes an audit cites (decision D6): a plain table like ``nc_riesgos``, its changes
# recorded on the audit's own rows (``proceso_ids``). Both keys are ``ON DELETE RESTRICT``:
# a cited process cannot be deleted, and a deleted audit's citations go before it.
auditoria_procesos = db.Table(
    'auditoria_procesos',
    db.Column('auditoria_id', db.Integer, nullable=False),
    db.Column('proceso_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('auditoria_id', 'proceso_id', name='pk_auditoria_procesos'),
    db.ForeignKeyConstraint(
        ['auditoria_id'], ['auditorias.id'],
        name='fk_auditoria_procesos_auditoria_id_auditorias', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_auditoria_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_auditoria_procesos_proceso_id', 'proceso_id'),
)


# Modelo para Auditorías
class Auditoria(RecordMetadataMixin, db.Model):
    """An internal audit (ISO 9001 clause 9.2).

    The planning columns (decision AP2) are nullable so audits that predate
    them stay valid: the programme it belongs to, its scope and criteria, the
    audited-area owner and the team. ``auditor_id`` is the lead auditor.
    """

    __tablename__ = 'auditorias'
    id = db.Column(db.Integer, primary_key=True)
    area_auditada = db.Column(db.String(50), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    auditor = db.Column(db.String(50), nullable=False)  # legacy free text
    auditor_id = person_link('auditorias', 'auditor_id')
    resultado = db.Column(db.Text, nullable=False)
    accion_correctiva = db.Column(db.Text)  # legacy free text: kept and shown, no longer written
    estado = db.Column(db.Enum(EstadoAuditoriaEnum), nullable=False, default=EstadoAuditoriaEnum.PENDIENTE)
    programa_id = db.Column(
        db.Integer,
        db.ForeignKey('programas_auditoria.id',
                      name='fk_auditorias_programa_id_programas_auditoria', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    objetivos = db.Column(db.Text)  # 9.2.2: what this audit is meant to establish
    alcance = db.Column(db.Text)
    criterios = db.Column(db.Text)  # e.g. "ISO 9001:2026, procedimientos internos"
    responsable_area_id = person_link('auditorias', 'responsable_area_id')
    # The report (9.2.2 e, decision D5): required when the audit is completed, but never
    # backfilled, so an audit completed before it stays valid without them.
    conclusion = db.Column(text_enum(ConclusionAuditoria, 'ck_auditorias_conclusion'))
    fecha_informe = db.Column(db.Date)
    informado_a_id = person_link('auditorias', 'informado_a_id')

    # One-way on purpose, like ``Person.roles``: a back-reference would mark
    # people as changed (and unaudited) whenever a team changes.
    equipo = db.relationship(
        'Person',
        secondary=auditoria_equipo,
        order_by='Person.nombre',
        lazy='selectin',
    )

    @property
    def equipo_ids(self) -> list[int]:
        """Ids of the team members, ascending."""
        return sorted(person.id for person in self.equipo)

    # The processes it audits (D6); one-way like ``equipo``.
    procesos = db.relationship(
        'ProcesoOperacion',
        secondary=auditoria_procesos,
        order_by='ProcesoOperacion.id_proceso',
        lazy='selectin',
    )

    @property
    def proceso_ids(self) -> list[int]:
        """Ids of the processes it cites, ascending."""
        return sorted(process.id_proceso for process in self.procesos)

    def __repr__(self):
        return f'<Auditoria {self.area_auditada}>'


class TipoHallazgo(enum.Enum):
    """How an audit finding is classified (decision AP4 of ``audit-programme``)."""

    nc_mayor = 'No conformidad mayor'
    nc_menor = 'No conformidad menor'
    observacion = 'Observación'
    oportunidad_mejora = 'Oportunidad de mejora'


class HallazgoAuditoria(RecordMetadataMixin, db.Model):
    """A finding of an internal audit (ISO 9001 clause 9.2.2, decisions AP4 and AP5).

    A nonconformity finding gets its own ``NoConformidad`` when it is recorded
    (``services.audit_findings``) and keeps the link, at most one finding per
    nonconformity. An audit with findings cannot be deleted; deleting the
    nonconformity clears the link.
    """

    __tablename__ = 'hallazgos_auditoria'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['auditoria_id'], ['auditorias.id'],
            name='fk_hallazgos_auditoria_auditoria_id_auditorias', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['no_conformidad_id'], ['no_conformidades.id'],
            name='fk_hallazgos_auditoria_no_conformidad_id_no_conformidades',
            ondelete='SET NULL',
        ),
        db.UniqueConstraint('no_conformidad_id', name='uq_hallazgos_auditoria_no_conformidad_id'),
        db.Index('ix_hallazgos_auditoria_auditoria_id', 'auditoria_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    auditoria_id = db.Column(db.Integer, nullable=False)
    tipo = db.Column(text_enum(TipoHallazgo, 'ck_hallazgos_auditoria_tipo'), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    clausula = db.Column(db.String(20))  # ISO 9001 clause, e.g. "8.5.1"
    evidencia = db.Column(db.Text)
    no_conformidad_id = db.Column(db.Integer, nullable=True)

    def __repr__(self):
        return f'<HallazgoAuditoria {self.id} {self.tipo.name if self.tipo else None}>'


class SentidoObjetivo(enum.Enum):
    """How a quality objective's target is met (decision QO1): at or above, or at or below."""

    mayor_igual = '≥'
    menor_igual = '≤'


class FrecuenciaMedicion(enum.Enum):
    """How often a quality objective is measured (decisions QO1 and QO3)."""

    mensual = 'Mensual'
    trimestral = 'Trimestral'
    semestral = 'Semestral'
    anual = 'Anual'


class EstadoObjetivo(enum.Enum):
    """Where a quality objective stands (decision QO1); measurements need ``activo``."""

    activo = 'Activo'
    alcanzado = 'Alcanzado'
    no_alcanzado = 'No alcanzado'
    cancelado = 'Cancelado'


# What a quality objective addresses (6.2.1 and 6.1, decision D13 of ``quality-hardening``): the
# risks and the opportunities it answers. Plain tables like ``nc_riesgos``: the audit rows of an
# objective carry ``riesgos`` and ``oportunidades`` when they change. Every key is ``ON DELETE
# RESTRICT``: a risk or an opportunity an objective cites cannot be deleted.
objetivo_riesgos = db.Table(
    'objetivo_riesgos',
    db.Column('objetivo_id', db.Integer, nullable=False),
    db.Column('riesgo_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('objetivo_id', 'riesgo_id', name='pk_objetivo_riesgos'),
    db.ForeignKeyConstraint(
        ['objetivo_id'], ['objetivos_calidad.id'],
        name='fk_objetivo_riesgos_objetivo_id_objetivos_calidad', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['riesgo_id'], ['riesgos.id'],
        name='fk_objetivo_riesgos_riesgo_id_riesgos', ondelete='RESTRICT',
    ),
    db.Index('ix_objetivo_riesgos_riesgo_id', 'riesgo_id'),
)

objetivo_oportunidades = db.Table(
    'objetivo_oportunidades',
    db.Column('objetivo_id', db.Integer, nullable=False),
    db.Column('oportunidad_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('objetivo_id', 'oportunidad_id', name='pk_objetivo_oportunidades'),
    db.ForeignKeyConstraint(
        ['objetivo_id'], ['objetivos_calidad.id'],
        name='fk_objetivo_oportunidades_objetivo_id_objetivos_calidad', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['oportunidad_id'], ['oportunidades.id'],
        name='fk_objetivo_oportunidades_oportunidad_id_oportunidades', ondelete='RESTRICT',
    ),
    db.Index('ix_objetivo_oportunidades_oportunidad_id', 'oportunidad_id'),
)


class ObjetivoCalidad(RecordMetadataMixin, db.Model):
    """A measurable quality objective (ISO 9001 clause 6.2, decision QO1 of ``quality-objectives``).

    ``meta`` is met when the indicator's value is at or above it (``mayor_igual``)
    or at or below it (``menor_igual``). Its measurements (``MedicionObjetivo``)
    keep it from being deleted, and ``services.quality_objectives`` fixes the
    target and its direction once one exists.
    """

    __tablename__ = 'objetivos_calidad'
    __table_args__ = (
        db.CheckConstraint('anio BETWEEN 2000 AND 2100', name='ck_objetivos_calidad_anio'),
        db.CheckConstraint('fecha_limite >= fecha_inicio', name='ck_objetivos_calidad_fechas'),
        db.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_objetivos_calidad_proceso_id_procesos_operacion', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_objetivos_calidad_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['politica_revision_id'], ['document_revisions.id'],
            name='fk_objetivos_calidad_politica_revision_id_document_revisions',
            ondelete='RESTRICT',
        ),
        db.Index('ix_objetivos_calidad_proceso_id', 'proceso_id'),
        db.Index('ix_objetivos_calidad_responsable_id', 'responsable_id'),
        db.Index('ix_objetivos_calidad_politica_revision_id', 'politica_revision_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text)
    proceso_id = db.Column(db.Integer, nullable=True)
    indicador = db.Column(db.String(200), nullable=False)
    unidad = db.Column(db.String(30))
    meta = db.Column(db.Numeric(12, 4), nullable=False)
    sentido = db.Column(text_enum(SentidoObjetivo, 'ck_objetivos_calidad_sentido'), nullable=False)
    valor_inicial = db.Column(db.Numeric(12, 4))
    responsable_id = db.Column(db.Integer, nullable=False)
    anio = db.Column(db.Integer, nullable=False)
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_limite = db.Column(db.Date, nullable=False)
    frecuencia = db.Column(
        text_enum(FrecuenciaMedicion, 'ck_objetivos_calidad_frecuencia'), nullable=False
    )
    recursos = db.Column(db.Text)
    evaluacion = db.Column(db.Text)  # how the results are evaluated (6.2.2 e)
    estado = db.Column(
        text_enum(EstadoObjetivo, 'ck_objetivos_calidad_estado'),
        nullable=False,
        default=EstadoObjetivo.activo,
        server_default=EstadoObjetivo.activo.name,
    )
    # The published revision of the quality policy (a ``POLITICA_CALIDAD`` document) the
    # objective supports (5.2 and 6.2.1 a); optional.
    politica_revision_id = db.Column(db.Integer, nullable=True)

    politica_revision = db.relationship('DocumentRevision')
    riesgos = db.relationship('Riesgo', secondary=objetivo_riesgos, order_by='Riesgo.id',
                              lazy='selectin')
    oportunidades = db.relationship('Oportunidad', secondary=objetivo_oportunidades,
                                    order_by='Oportunidad.id', lazy='selectin')

    @property
    def riesgo_ids(self) -> list[int]:
        """Ids of the risks the objective addresses, ascending."""
        return sorted(risk.id for risk in self.riesgos)

    @property
    def oportunidad_ids(self) -> list[int]:
        """Ids of the opportunities the objective addresses, ascending."""
        return sorted(opportunity.id for opportunity in self.oportunidades)

    def __repr__(self):
        return f'<ObjetivoCalidad {self.id} {self.titulo}>'


class EstadoAccionObjetivo(enum.Enum):
    """Where a planned action of a quality objective stands (decision D13)."""

    pendiente = 'Pendiente'
    en_curso = 'En curso'
    completada = 'Completada'
    cancelada = 'Cancelada'


_OBJECTIVE_ACTION_DONE = (
    "(estado = 'completada' AND fecha_completada IS NOT NULL AND resultado IS NOT NULL "
    "AND length(trim(resultado)) > 0) OR (estado <> 'completada' AND fecha_completada IS NULL)"
)


class AccionObjetivo(RecordMetadataMixin, db.Model):
    """A planned action of a quality objective: what will be done, who, by when (6.2.2 a-d).

    An owner, a deadline and its follow-up; a completed action records when and its result.
    The objective cannot be deleted while it has actions (``ON DELETE RESTRICT``).
    """

    __tablename__ = 'acciones_objetivo'
    __table_args__ = (
        db.CheckConstraint(_OBJECTIVE_ACTION_DONE, name='ck_acciones_objetivo_completada'),
        db.ForeignKeyConstraint(
            ['objetivo_id'], ['objetivos_calidad.id'],
            name='fk_acciones_objetivo_objetivo_id_objetivos_calidad', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_acciones_objetivo_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_acciones_objetivo_objetivo_id', 'objetivo_id'),
        db.Index('ix_acciones_objetivo_responsable_id', 'responsable_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    objetivo_id = db.Column(db.Integer, nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_limite = db.Column(db.Date, nullable=False)
    estado = db.Column(
        text_enum(EstadoAccionObjetivo, 'ck_acciones_objetivo_estado'),
        nullable=False,
        default=EstadoAccionObjetivo.pendiente,
        server_default=EstadoAccionObjetivo.pendiente.name,
    )
    fecha_completada = db.Column(db.Date)
    resultado = db.Column(db.Text)

    def __repr__(self):
        return f'<AccionObjetivo {self.id} {self.estado.name if self.estado else None}>'


class MedicionObjetivo(RecordMetadataMixin, db.Model):
    """One measurement of a quality objective's indicator (decision QO2), one per date."""

    __tablename__ = 'mediciones_objetivo'
    __table_args__ = (
        db.UniqueConstraint(
            'objetivo_id', 'fecha', name='uq_mediciones_objetivo_objetivo_id_fecha'
        ),
        db.ForeignKeyConstraint(
            ['objetivo_id'], ['objetivos_calidad.id'],
            name='fk_mediciones_objetivo_objetivo_id_objetivos_calidad', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['registrado_por_id'], ['personas.id'],
            name='fk_mediciones_objetivo_registrado_por_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_mediciones_objetivo_objetivo_id', 'objetivo_id'),
        db.Index('ix_mediciones_objetivo_registrado_por_id', 'registrado_por_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    objetivo_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    valor = db.Column(db.Numeric(12, 4), nullable=False)
    comentario = db.Column(db.Text)
    registrado_por_id = db.Column(db.Integer, nullable=True)

    def __repr__(self):
        return f'<MedicionObjetivo {self.objetivo_id} {self.fecha}>'


class EstadoRevisionDireccion(enum.Enum):
    """Where a management review stands (decisions MR1 and MR4 of ``management-review``).

    Only ``services.management_reviews.hold`` and ``close`` move it, forward only.
    """

    borrador = 'Borrador'
    celebrada = 'Celebrada'
    cerrada = 'Cerrada'


class TipoAccionRevision(enum.Enum):
    """What a management review output is about (ISO 9001 clause 9.3.3, decision MR3)."""

    mejora = 'Oportunidad de mejora'
    cambio_sgc = 'Cambio en el SGC'
    recursos = 'Necesidad de recursos'


class EstadoAccionRevision(enum.Enum):
    """Where a management review action stands (decision MR3)."""

    pendiente = 'Pendiente'
    en_curso = 'En curso'
    completada = 'Completada'
    cancelada = 'Cancelada'


# MR1: the period ends on or before the meeting. MR2: a review holds its frozen
# inputs from the moment it is held. MR4: only a closed review has a closing date.
_REVIEW_PERIOD = 'periodo_desde <= periodo_hasta AND periodo_hasta <= fecha'
_REVIEW_INPUTS = (
    "(estado = 'borrador' AND datos_entrada IS NULL) OR "
    "(estado <> 'borrador' AND datos_entrada IS NOT NULL)"
)
_REVIEW_CLOSING = (
    "(estado = 'cerrada' AND fecha_cierre IS NOT NULL) OR "
    "(estado <> 'cerrada' AND fecha_cierre IS NULL)"
)
# MR3: a completed action records when, and only a completed one.
_ACTION_COMPLETION = (
    "(estado = 'completada' AND fecha_completada IS NOT NULL) OR "
    "(estado <> 'completada' AND fecha_completada IS NULL)"
)

# The attendees of a review; a plain table, not audited itself: attendance
# changes are recorded on the review's own rows (``asistente_ids``).
revision_asistentes = db.Table(
    'revision_asistentes',
    db.Column('revision_id', db.Integer, nullable=False),
    db.Column('persona_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('revision_id', 'persona_id', name='pk_revision_asistentes'),
    db.ForeignKeyConstraint(
        ['revision_id'], ['revisiones_direccion.id'],
        name='fk_revision_asistentes_revision_id_revisiones_direccion', ondelete='CASCADE',
    ),
    db.ForeignKeyConstraint(
        ['persona_id'], ['personas.id'],
        name='fk_revision_asistentes_persona_id_personas', ondelete='RESTRICT',
    ),
    db.Index('ix_revision_asistentes_persona_id', 'persona_id'),
)


class RevisionDireccion(RecordMetadataMixin, db.Model):
    """A management review of the QMS (ISO 9001 clause 9.3, decisions MR1 to MR6).

    A meeting date, the period it reviews, its attendees, a comment per input
    of 9.3.2 and the conclusions. ``datos_entrada`` is the input summary frozen
    when the review is held (``services.management_reviews.hold``), so the
    minutes keep what was presented; ``None`` while a draft. ``None`` is
    stored as SQL NULL, never as JSON ``null``, so the CHECK can see it.
    """

    __tablename__ = 'revisiones_direccion'
    __table_args__ = (
        db.CheckConstraint(_REVIEW_PERIOD, name='ck_revisiones_direccion_periodo'),
        db.CheckConstraint(_REVIEW_INPUTS, name='ck_revisiones_direccion_datos_entrada'),
        db.CheckConstraint(_REVIEW_CLOSING, name='ck_revisiones_direccion_cierre'),
        db.ForeignKeyConstraint(
            ['celebrada_por_id'], ['personas.id'],
            name='fk_revisiones_direccion_celebrada_por_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_revisiones_direccion_celebrada_por_id', 'celebrada_por_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False)  # the meeting
    periodo_desde = db.Column(db.Date, nullable=False)
    periodo_hasta = db.Column(db.Date, nullable=False)
    estado = db.Column(
        text_enum(EstadoRevisionDireccion, 'ck_revisiones_direccion_estado'),
        nullable=False,
        default=EstadoRevisionDireccion.borrador,
        server_default=EstadoRevisionDireccion.borrador.name,
    )
    comentario_acciones_previas = db.Column(db.Text)  # 9.3.2 a
    comentario_contexto = db.Column(db.Text)  # 9.3.2 b: issues, stakeholders, risks
    comentario_desempeno = db.Column(db.Text)  # 9.3.2 c, including external providers
    comentario_recursos = db.Column(db.Text)  # 9.3.2 d
    comentario_riesgos = db.Column(db.Text)  # 9.3.2 e: actions on risks and opportunities
    comentario_mejora = db.Column(db.Text)  # 9.3.2 f
    conclusiones = db.Column(db.Text)  # suitability, adequacy and effectiveness of the QMS
    datos_entrada = db.Column(
        db.JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), 'postgresql')
    )
    celebrada_por_id = db.Column(db.Integer, nullable=True)
    fecha_cierre = db.Column(db.Date)

    # One-way on purpose, like ``Auditoria.equipo``: a back-reference would mark
    # people as changed (and unaudited) whenever the attendance changes.
    asistentes = db.relationship(
        'Person',
        secondary=revision_asistentes,
        order_by='Person.nombre',
        lazy='selectin',
    )

    @property
    def asistente_ids(self) -> list[int]:
        """Ids of the attendees, ascending."""
        return sorted(person.id for person in self.asistentes)

    def __repr__(self):
        return f'<RevisionDireccion {self.id} {self.fecha}>'


class AccionRevision(RecordMetadataMixin, db.Model):
    """An output of a management review (ISO 9001 clause 9.3.3, decision MR3).

    An owner, a deadline and its follow-up. Once its review is closed only
    ``estado``, ``fecha_completada`` and ``resultado`` change
    (``services.management_reviews``); a review with actions cannot be deleted.
    """

    __tablename__ = 'acciones_revision'
    __table_args__ = (
        db.CheckConstraint(_ACTION_COMPLETION, name='ck_acciones_revision_completada'),
        db.ForeignKeyConstraint(
            ['revision_id'], ['revisiones_direccion.id'],
            name='fk_acciones_revision_revision_id_revisiones_direccion', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_acciones_revision_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_acciones_revision_revision_id', 'revision_id'),
        db.Index('ix_acciones_revision_responsable_id', 'responsable_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    revision_id = db.Column(db.Integer, nullable=False)
    tipo = db.Column(text_enum(TipoAccionRevision, 'ck_acciones_revision_tipo'), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_limite = db.Column(db.Date, nullable=False)
    estado = db.Column(
        text_enum(EstadoAccionRevision, 'ck_acciones_revision_estado'),
        nullable=False,
        default=EstadoAccionRevision.pendiente,
        server_default=EstadoAccionRevision.pendiente.name,
    )
    fecha_completada = db.Column(db.Date)
    resultado = db.Column(db.Text)

    def __repr__(self):
        return f'<AccionRevision {self.id} {self.estado.name if self.estado else None}>'


class CategoriaCuestion(enum.Enum):
    """The category of a context issue (decision OC1 of ``organization-context``).

    The external ones first (PESTEL), then the internal ones; ``CATEGORIAS_POR_TIPO``
    says which type each belongs to.
    """

    politica = 'Política'
    economica = 'Económica'
    social = 'Social'
    tecnologica = 'Tecnológica'
    legal = 'Legal'
    ambiental = 'Ambiental'
    cultura = 'Cultura'
    recursos = 'Recursos'
    conocimiento = 'Conocimiento'
    desempeno = 'Desempeño'
    estructura = 'Estructura'


CATEGORIAS_POR_TIPO: dict[TipoContexto, tuple[CategoriaCuestion, ...]] = {
    TipoContexto.externa: (
        CategoriaCuestion.politica, CategoriaCuestion.economica, CategoriaCuestion.social,
        CategoriaCuestion.tecnologica, CategoriaCuestion.legal, CategoriaCuestion.ambiental,
    ),
    TipoContexto.interna: (
        CategoriaCuestion.cultura, CategoriaCuestion.recursos, CategoriaCuestion.conocimiento,
        CategoriaCuestion.desempeno, CategoriaCuestion.estructura,
    ),
}


class EfectoCuestion(enum.Enum):
    """How a context issue may affect the QMS's intended results (OC1)."""

    positivo = 'Positivo'
    negativo = 'Negativo'
    neutro = 'Neutro'


class EstadoCuestion(enum.Enum):
    """Whether a context issue still applies (OC1)."""

    vigente = 'Vigente'
    superada = 'Superada'


def _names_in(column: str, members) -> str:
    return f"{column} IN ({', '.join(repr(member.name) for member in members)})"


# OC1: the category matches the type; an issue that is not relevant says why; the next
# review is never before the identification.
_ISSUE_CATEGORY = ' OR '.join(
    f"(tipo = '{tipo.name}' AND {_names_in('categoria', categories)})"
    for tipo, categories in CATEGORIAS_POR_TIPO.items()
)
_ISSUE_RELEVANCE = 'pertinente OR justificacion_pertinencia IS NOT NULL'
_ISSUE_REVIEW = 'fecha_revision IS NULL OR fecha_revision >= fecha_identificacion'
_ISSUE_SUPERSEDED = "superada_en IS NULL OR estado = 'superada'"


class CuestionContexto(RecordMetadataMixin, db.Model):
    """An internal or external issue of the organization's context (ISO 9001 clause 4.1).

    Decision OC1 of ``organization-context``: a type and a matching category, an
    effect, whether it is relevant (with the reason when it is not), whether it
    concerns climate change, an owner, the identification date, the next review
    and whether it still applies. Risks and opportunities may name the issue
    that gives rise to them (``cuestion_id``), which then cannot be deleted;
    neither can its owner.
    """

    __tablename__ = 'cuestiones_contexto'
    __table_args__ = (
        db.CheckConstraint(_ISSUE_CATEGORY, name='ck_cuestiones_contexto_categoria_tipo'),
        db.CheckConstraint(_ISSUE_RELEVANCE, name='ck_cuestiones_contexto_justificacion'),
        db.CheckConstraint(_ISSUE_REVIEW, name='ck_cuestiones_contexto_fecha_revision'),
        db.CheckConstraint(_ISSUE_SUPERSEDED, name='ck_cuestiones_contexto_superada_en'),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_cuestiones_contexto_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_cuestiones_contexto_responsable_id', 'responsable_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(text_enum(TipoContexto, 'ck_cuestiones_contexto_tipo'), nullable=False)
    categoria = db.Column(
        text_enum(CategoriaCuestion, 'ck_cuestiones_contexto_categoria'), nullable=False
    )
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    efecto = db.Column(text_enum(EfectoCuestion, 'ck_cuestiones_contexto_efecto'),
                       nullable=False)
    pertinente = db.Column(db.Boolean, nullable=False)
    justificacion_pertinencia = db.Column(db.Text)
    cambio_climatico = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    responsable_id = db.Column(db.Integer, nullable=True)
    fecha_identificacion = db.Column(db.Date, nullable=False)
    fecha_revision = db.Column(db.Date)  # the next review
    estado = db.Column(
        text_enum(EstadoCuestion, 'ck_cuestiones_contexto_estado'),
        nullable=False,
        default=EstadoCuestion.vigente,
        server_default=EstadoCuestion.vigente.name,
    )
    notas = db.Column(db.Text)
    # The day the issue was superseded: set by ``services.context_issues`` when ``estado``
    # becomes ``superada`` and cleared when it is current again; never typed. NULL on an issue
    # superseded before the column existed (its last change stands in).
    superada_en = db.Column(db.Date)

    def __repr__(self):
        return f'<CuestionContexto {self.id} {self.titulo}>'


class HistorialPertinencia(RecordMetadataMixin, db.Model):
    """One change of the relevance of a context issue (4.1, decision D9 of ``quality-hardening``).

    Written by ``services.context_issues`` whenever ``pertinente`` or its justification changes,
    with the day, the acting person (when the user is linked to one; ``autor`` is the actor's
    label anyway), the previous and the new values. Never changed; it goes only with its issue.
    """

    __tablename__ = 'historial_pertinencia'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['cuestion_id'], ['cuestiones_contexto.id'],
            name='fk_historial_pertinencia_cuestion_id_cuestiones_contexto',
            ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_historial_pertinencia_persona_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_historial_pertinencia_cuestion_id', 'cuestion_id'),
        db.Index('ix_historial_pertinencia_persona_id', 'persona_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    cuestion_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    persona_id = db.Column(db.Integer, nullable=True)
    autor = db.Column(db.String(150), nullable=False)
    pertinente_anterior = db.Column(db.Boolean, nullable=False)
    pertinente_nueva = db.Column(db.Boolean, nullable=False)
    justificacion_anterior = db.Column(db.Text)
    justificacion_nueva = db.Column(db.Text)

    def __repr__(self):
        return f'<HistorialPertinencia {self.cuestion_id} {self.fecha}>'


@event.listens_for(HistorialPertinencia, 'before_update')
@event.listens_for(HistorialPertinencia, 'before_delete')
def _relevance_history_is_immutable(mapper, connection, target):
    raise ValueError('El historial de pertinencia no se modifica ni se elimina.')


class EstadoAlcance(enum.Enum):
    """Where a version of the QMS scope stands (decision OC3 of ``organization-context``).

    Only ``services.qms_scope`` moves it, and only forward; ``vigente`` and
    ``obsoleto`` versions never change again.
    """

    borrador = 'Borrador'
    vigente = 'Vigente'
    obsoleto = 'Obsoleto'


# OC3: at most one draft and one current version; approval data exactly when approved;
# an obsolescence date exactly when obsolete; a requirement that does not apply says why.
_DRAFT_SCOPE = db.text("estado = 'borrador'")
_CURRENT_SCOPE = db.text("estado = 'vigente'")
_SCOPE_APPROVAL = (
    "(estado = 'borrador' AND aprobado_por_id IS NULL AND fecha_aprobacion IS NULL) OR "
    "(estado <> 'borrador' AND aprobado_por_id IS NOT NULL AND fecha_aprobacion IS NOT NULL)"
)
_SCOPE_OBSOLESCENCE = (
    "(estado = 'obsoleto' AND fecha_obsolescencia IS NOT NULL) OR "
    "(estado <> 'obsoleto' AND fecha_obsolescencia IS NULL)"
)
_EXCLUSION_JUSTIFIED = "aplica OR (justificacion IS NOT NULL AND trim(justificacion) <> '')"


# What a scope version covers (decision D10 of ``quality-hardening``): the processes and the
# documents it cites, and its products, services and sites as lines. Plain tables, not audited
# themselves: every audit row of a version carries ``procesos``, ``documentos`` and the lines
# when they change. The links are ``ON DELETE RESTRICT`` like ``nc_riesgos``; the lines go with
# their version, which the service deletes only as a draft.
alcance_procesos = db.Table(
    'alcance_procesos',
    db.Column('alcance_id', db.Integer, nullable=False),
    db.Column('proceso_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('alcance_id', 'proceso_id', name='pk_alcance_procesos'),
    db.ForeignKeyConstraint(
        ['alcance_id'], ['alcances_sgc.id'],
        name='fk_alcance_procesos_alcance_id_alcances_sgc', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_alcance_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_alcance_procesos_proceso_id', 'proceso_id'),
)

alcance_documentos = db.Table(
    'alcance_documentos',
    db.Column('alcance_id', db.Integer, nullable=False),
    db.Column('documento_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('alcance_id', 'documento_id', name='pk_alcance_documentos'),
    db.ForeignKeyConstraint(
        ['alcance_id'], ['alcances_sgc.id'],
        name='fk_alcance_documentos_alcance_id_alcances_sgc', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['documento_id'], ['documents.id'],
        name='fk_alcance_documentos_documento_id_documents', ondelete='RESTRICT',
    ),
    db.Index('ix_alcance_documentos_documento_id', 'documento_id'),
)

# ``tipo`` tells the lists apart: ``producto`` (products and services) and ``centro`` (sites).
alcance_lineas = db.Table(
    'alcance_lineas',
    db.Column('alcance_id', db.Integer, nullable=False),
    db.Column('tipo', db.String(10), nullable=False),
    db.Column('posicion', db.Integer, nullable=False),
    db.Column('nombre', db.String(200), nullable=False),
    db.Column('descripcion', db.Text),
    db.PrimaryKeyConstraint('alcance_id', 'tipo', 'posicion', name='pk_alcance_lineas'),
    db.ForeignKeyConstraint(
        ['alcance_id'], ['alcances_sgc.id'],
        name='fk_alcance_lineas_alcance_id_alcances_sgc', ondelete='CASCADE',
    ),
    db.CheckConstraint("tipo IN ('producto', 'centro')", name='ck_alcance_lineas_tipo'),
    db.CheckConstraint('posicion >= 1', name='ck_alcance_lineas_posicion'),
    db.CheckConstraint('length(trim(nombre)) > 0', name='ck_alcance_lineas_nombre'),
)


class AlcanceSGC(RecordMetadataMixin, db.Model):
    """One numbered version of the scope of the QMS (ISO 9001 clause 4.3, decision OC3).

    The statement, the products and services, the sites and notes; the
    applicability of each requirement lives in ``aplicabilidad_alcance``. A
    version starts ``borrador``; an administrator approves it (the approving
    person and date), which makes the current version ``obsoleto`` that day.
    Two partial unique indexes keep one draft and one current version. A person
    who approved a version cannot be deleted.
    """

    __tablename__ = 'alcances_sgc'
    __table_args__ = (
        db.UniqueConstraint('version', name='uq_alcances_sgc_version'),
        db.CheckConstraint('version >= 1', name='ck_alcances_sgc_version'),
        db.CheckConstraint(_SCOPE_APPROVAL, name='ck_alcances_sgc_aprobacion'),
        db.CheckConstraint(_SCOPE_OBSOLESCENCE, name='ck_alcances_sgc_obsolescencia'),
        db.ForeignKeyConstraint(
            ['aprobado_por_id'], ['personas.id'],
            name='fk_alcances_sgc_aprobado_por_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_alcances_sgc_aprobado_por_id', 'aprobado_por_id'),
        db.Index('uq_alcances_sgc_borrador', 'estado', unique=True,
                 postgresql_where=_DRAFT_SCOPE, sqlite_where=_DRAFT_SCOPE),
        db.Index('uq_alcances_sgc_vigente', 'estado', unique=True,
                 postgresql_where=_CURRENT_SCOPE, sqlite_where=_CURRENT_SCOPE),
    )

    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.Integer, nullable=False)
    estado = db.Column(
        text_enum(EstadoAlcance, 'ck_alcances_sgc_estado'),
        nullable=False,
        default=EstadoAlcance.borrador,
        server_default=EstadoAlcance.borrador.name,
    )
    declaracion = db.Column(db.Text, nullable=False)  # the scope statement
    productos_servicios = db.Column(db.Text)
    centros = db.Column(db.Text)  # the sites
    notas = db.Column(db.Text)
    aprobado_por_id = db.Column(db.Integer, nullable=True)
    fecha_aprobacion = db.Column(db.Date)
    fecha_obsolescencia = db.Column(db.Date)

    procesos = db.relationship(
        'ProcesoOperacion', secondary=alcance_procesos, order_by='ProcesoOperacion.proceso',
        lazy='selectin',
    )
    documentos = db.relationship(
        'Document', secondary=alcance_documentos, order_by='Document.code', lazy='selectin',
    )

    @property
    def proceso_ids(self) -> list[int]:
        """Ids of the processes the version covers, ascending."""
        return sorted(process.id_proceso for process in self.procesos)

    @property
    def documento_ids(self) -> list[int]:
        """Ids of the documents the version cites, ascending."""
        return sorted(document.id for document in self.documentos)

    def __repr__(self):
        return f'<AlcanceSGC {self.version} {self.estado.name if self.estado else None}>'


# The applicability of each requirement of a scope version (OC3), keyed by the
# requirement's code (``services.qms_scope.CATALOGUE``). A plain table, not
# audited itself: every audit row of a version carries its ``aplicabilidad``.
# Its rows go with their version, which the service deletes only as a draft.
aplicabilidad_alcance = db.Table(
    'aplicabilidad_alcance',
    db.Column('alcance_id', db.Integer, nullable=False),
    db.Column('apartado', db.String(10), nullable=False),
    db.Column('aplica', db.Boolean, nullable=False),
    db.Column('justificacion', db.Text),
    db.PrimaryKeyConstraint('alcance_id', 'apartado', name='pk_aplicabilidad_alcance'),
    db.ForeignKeyConstraint(
        ['alcance_id'], ['alcances_sgc.id'],
        name='fk_aplicabilidad_alcance_alcance_id_alcances_sgc', ondelete='CASCADE',
    ),
    db.CheckConstraint(_EXCLUSION_JUSTIFIED, name='ck_aplicabilidad_alcance_justificacion'),
)


class OrigenRiesgo(enum.Enum):
    """Whether a risk or an opportunity arises inside or outside the organization (RO1)."""

    interno = 'Interno'
    externo = 'Externo'


class TratamientoRiesgo(enum.Enum):
    """How a risk is treated (ISO 9001 clause 6.1.2, decision RO1)."""

    aceptar = 'Aceptar'
    mitigar = 'Mitigar'
    transferir = 'Transferir'
    evitar = 'Evitar'


class EstadoRiesgo(enum.Enum):
    """Where a risk stands (decision RO1)."""

    identificado = 'Identificado'
    en_tratamiento = 'En tratamiento'
    controlado = 'Controlado'
    cerrado = 'Cerrado'


class DecisionOportunidad(enum.Enum):
    """What is decided about an opportunity (decision RO2)."""

    aprovechar = 'Aprovechar'
    posponer = 'Posponer'
    descartar = 'Descartar'


class EstadoOportunidad(enum.Enum):
    """Where an opportunity stands (decision RO2)."""

    identificada = 'Identificada'
    en_curso = 'En curso'
    aprovechada = 'Aprovechada'
    descartada = 'Descartada'


class EstadoAccionRiesgo(enum.Enum):
    """Where an action on a risk or an opportunity stands (decision RO3)."""

    pendiente = 'Pendiente'
    en_curso = 'En curso'
    completada = 'Completada'
    cancelada = 'Cancelada'


class EficaciaAccion(enum.Enum):
    """Result of evaluating a completed action's effectiveness (6.1.2 b, decision RO3)."""

    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'


class NivelRiesgo(enum.Enum):
    """A risk's level, from the product of likelihood and impact (decision RO1)."""

    bajo = 'Bajo'
    medio = 'Medio'
    alto = 'Alto'
    critico = 'Crítico'


class PrioridadOportunidad(enum.Enum):
    """An opportunity's priority, from the product of benefit and feasibility (RO2)."""

    baja = 'Baja'
    media = 'Media'
    alta = 'Alta'


ESCALA_MIN, ESCALA_MAX = 1, 5  # every assessment scale of the registers (RO1, RO2)


def _scale_product(first: int | None, second: int | None) -> int | None:
    """Product of a 1-5 pair, ``None`` for a pending assessment (both ``None``, RO4).

    Raises ``ValueError`` for half an assessment or a value off the scale; the
    registers' CHECK constraints refuse the same.
    """
    if first is None and second is None:
        return None
    for value in (first, second):
        if (isinstance(value, bool) or not isinstance(value, int)
                or not ESCALA_MIN <= value <= ESCALA_MAX):
            raise ValueError(f'Assessment values must be integers from {ESCALA_MIN} to '
                             f'{ESCALA_MAX}, both given or both None: {first!r}, {second!r}')
    return first * second


def nivel(probabilidad: int | None, impacto: int | None) -> NivelRiesgo | None:
    """A risk's level: ``bajo`` 1-4, ``medio`` 5-9, ``alto`` 10-16, ``critico`` 20-25.

    ``None`` while the risk is not assessed yet (decision RO4).

    Raises:
        ValueError: half an assessment, or a value that is not an integer from 1 to 5.
    """
    product = _scale_product(probabilidad, impacto)
    if product is None:
        return None
    if product <= 4:
        return NivelRiesgo.bajo
    if product <= 9:
        return NivelRiesgo.medio
    if product <= 16:
        return NivelRiesgo.alto
    return NivelRiesgo.critico


def prioridad(beneficio: int | None, viabilidad: int | None) -> PrioridadOportunidad | None:
    """An opportunity's priority: ``baja`` 1-6, ``media`` 8-12, ``alta`` 15-25.

    ``None`` while the opportunity is not assessed yet (decision RO4).

    Raises:
        ValueError: half an assessment, or a value that is not an integer from 1 to 5.
    """
    product = _scale_product(beneficio, viabilidad)
    if product is None:
        return None
    if product <= 6:
        return PrioridadOportunidad.baja
    if product <= 12:
        return PrioridadOportunidad.media
    return PrioridadOportunidad.alta


def _scale_pair(first: str, second: str) -> str:
    """CHECK: both columns on the 1-5 scale, or both NULL (assessment pending, RO4).

    Spelled out with ``IS NOT NULL``: a CHECK whose expression is NULL passes.
    """
    return (f'({first} IS NULL AND {second} IS NULL) OR '
            f'({first} IS NOT NULL AND {second} IS NOT NULL AND '
            f'{first} BETWEEN {ESCALA_MIN} AND {ESCALA_MAX} AND '
            f'{second} BETWEEN {ESCALA_MIN} AND {ESCALA_MAX})')


# RO3: an action belongs to exactly one risk or one opportunity, and its
# effectiveness (result and date together) is evaluated only once completed.
_ONE_REGISTER = ('(riesgo_id IS NOT NULL AND oportunidad_id IS NULL) OR '
                 '(riesgo_id IS NULL AND oportunidad_id IS NOT NULL)')
_EVALUATION = ("(eficacia IS NULL AND fecha_evaluacion IS NULL) OR "
               "(eficacia IS NOT NULL AND fecha_evaluacion IS NOT NULL "
               "AND estado = 'completada')")


def _register_links(table: str) -> tuple:
    """Interested party, process, owner and context issue of a risk or an opportunity.

    All optional. ``ON DELETE RESTRICT`` keeps a cited party, process, person or
    context issue (OC1 of ``organization-context``); the owner is NULL only on
    rows migrated from ``riesgos_oportunidades`` (the services require it for
    new records).
    """
    return (
        db.ForeignKeyConstraint(
            ['parte_interesada_id'], ['partes_interesadas.id_interesado'],
            name=f'fk_{table}_parte_interesada_id_partes_interesadas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name=f'fk_{table}_proceso_id_procesos_operacion', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name=f'fk_{table}_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['cuestion_id'], ['cuestiones_contexto.id'],
            name=f'fk_{table}_cuestion_id_cuestiones_contexto', ondelete='RESTRICT',
        ),
        db.Index(f'ix_{table}_parte_interesada_id', 'parte_interesada_id'),
        db.Index(f'ix_{table}_proceso_id', 'proceso_id'),
        db.Index(f'ix_{table}_responsable_id', 'responsable_id'),
        db.Index(f'ix_{table}_cuestion_id', 'cuestion_id'),
    )


class Riesgo(RecordMetadataMixin, db.Model):
    """A risk of the QMS (ISO 9001 clause 6.1, decisions RO1 and RO4 of ``risks-opportunities``).

    Assessed by likelihood and impact (1-5) before its actions and again after
    them (``*_residual``); a pair is either complete or still pending. The level
    is computed (``nivel``), never stored. Its actions (``AccionRiesgo``) keep
    it from being deleted.
    """

    __tablename__ = 'riesgos'
    __table_args__ = (
        db.CheckConstraint(_scale_pair('probabilidad', 'impacto'),
                           name='ck_riesgos_valoracion'),
        db.CheckConstraint(_scale_pair('probabilidad_residual', 'impacto_residual'),
                           name='ck_riesgos_valoracion_residual'),
        *_register_links('riesgos'),
    )

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    origen = db.Column(text_enum(OrigenRiesgo, 'ck_riesgos_origen'), nullable=False)
    parte_interesada_id = db.Column(db.Integer, nullable=True)
    proceso_id = db.Column(db.Integer, nullable=True)
    responsable_id = db.Column(db.Integer, nullable=True)
    cuestion_id = db.Column(db.Integer, nullable=True)  # the context issue behind it
    probabilidad = db.Column(db.Integer)
    impacto = db.Column(db.Integer)
    tratamiento = db.Column(text_enum(TratamientoRiesgo, 'ck_riesgos_tratamiento'))
    probabilidad_residual = db.Column(db.Integer)
    impacto_residual = db.Column(db.Integer)
    estado = db.Column(
        text_enum(EstadoRiesgo, 'ck_riesgos_estado'),
        nullable=False,
        default=EstadoRiesgo.identificado,
        server_default=EstadoRiesgo.identificado.name,
    )
    fecha_identificacion = db.Column(db.Date, nullable=False)
    fecha_revision = db.Column(db.Date)  # the next review
    notas = db.Column(db.Text)

    @property
    def nivel(self) -> NivelRiesgo | None:
        """Level before the actions; ``None`` while not assessed."""
        return nivel(self.probabilidad, self.impacto)

    @property
    def nivel_residual(self) -> NivelRiesgo | None:
        """Level after the actions; ``None`` while not assessed."""
        return nivel(self.probabilidad_residual, self.impacto_residual)

    def __repr__(self):
        return f'<Riesgo {self.id} {self.titulo}>'


class Oportunidad(RecordMetadataMixin, db.Model):
    """An opportunity for the QMS (ISO 9001 clause 6.1, decisions RO2 and RO4).

    The frame of ``Riesgo`` with benefit and feasibility (1-5) instead of
    likelihood and impact, a decision instead of a treatment, and no residual
    assessment. The priority is computed (``prioridad``), never stored.
    """

    __tablename__ = 'oportunidades'
    __table_args__ = (
        db.CheckConstraint(_scale_pair('beneficio', 'viabilidad'),
                           name='ck_oportunidades_valoracion'),
        *_register_links('oportunidades'),
    )

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    origen = db.Column(text_enum(OrigenRiesgo, 'ck_oportunidades_origen'), nullable=False)
    parte_interesada_id = db.Column(db.Integer, nullable=True)
    proceso_id = db.Column(db.Integer, nullable=True)
    responsable_id = db.Column(db.Integer, nullable=True)
    cuestion_id = db.Column(db.Integer, nullable=True)  # the context issue behind it
    beneficio = db.Column(db.Integer)
    viabilidad = db.Column(db.Integer)
    decision = db.Column(text_enum(DecisionOportunidad, 'ck_oportunidades_decision'))
    estado = db.Column(
        text_enum(EstadoOportunidad, 'ck_oportunidades_estado'),
        nullable=False,
        default=EstadoOportunidad.identificada,
        server_default=EstadoOportunidad.identificada.name,
    )
    fecha_identificacion = db.Column(db.Date, nullable=False)
    fecha_revision = db.Column(db.Date)  # the next review
    notas = db.Column(db.Text)

    @property
    def prioridad(self) -> PrioridadOportunidad | None:
        """Priority from benefit and feasibility; ``None`` while not assessed."""
        return prioridad(self.beneficio, self.viabilidad)

    def __repr__(self):
        return f'<Oportunidad {self.id} {self.titulo}>'


class AccionRiesgo(RecordMetadataMixin, db.Model):
    """An action on exactly one risk or one opportunity (6.1.2, decision RO3).

    An owner, a deadline and its follow-up; a completed action records when,
    and only then is its effectiveness evaluated (result and date together).
    """

    __tablename__ = 'acciones_riesgo'
    __table_args__ = (
        db.CheckConstraint(_ONE_REGISTER, name='ck_acciones_riesgo_un_registro'),
        db.CheckConstraint(_ACTION_COMPLETION, name='ck_acciones_riesgo_completada'),
        db.CheckConstraint(_EVALUATION, name='ck_acciones_riesgo_evaluacion'),
        db.ForeignKeyConstraint(
            ['riesgo_id'], ['riesgos.id'],
            name='fk_acciones_riesgo_riesgo_id_riesgos', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['oportunidad_id'], ['oportunidades.id'],
            name='fk_acciones_riesgo_oportunidad_id_oportunidades', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_acciones_riesgo_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_acciones_riesgo_riesgo_id', 'riesgo_id'),
        db.Index('ix_acciones_riesgo_oportunidad_id', 'oportunidad_id'),
        db.Index('ix_acciones_riesgo_responsable_id', 'responsable_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    riesgo_id = db.Column(db.Integer, nullable=True)
    oportunidad_id = db.Column(db.Integer, nullable=True)
    descripcion = db.Column(db.Text, nullable=False)
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_limite = db.Column(db.Date, nullable=False)
    estado = db.Column(
        text_enum(EstadoAccionRiesgo, 'ck_acciones_riesgo_estado'),
        nullable=False,
        default=EstadoAccionRiesgo.pendiente,
        server_default=EstadoAccionRiesgo.pendiente.name,
    )
    fecha_completada = db.Column(db.Date)
    eficacia = db.Column(text_enum(EficaciaAccion, 'ck_acciones_riesgo_eficacia'))
    fecha_evaluacion = db.Column(db.Date)
    comentario_eficacia = db.Column(db.Text)

    def __repr__(self):
        return f'<AccionRiesgo {self.id} {self.estado.name if self.estado else None}>'

class TipoSuministro(enum.Enum):
    """What an external provider supplies (ISO 9001 clause 8.4.1).

    Decision EP1 of ``external-providers``; stored by name, shown by value.
    """

    producto = 'Producto'
    servicio = 'Servicio'
    proceso_externalizado = 'Proceso externalizado'


class EstadoProveedor(enum.Enum):
    """Whether an external provider may supply (decisions EP1 and EP2).

    A new provider starts ``pendiente``; only the administrators' decisions in
    ``services.providers`` (``approve``, ``condition``, ``block``) move it.
    """

    pendiente = 'Pendiente'
    aprobado = 'Aprobado'
    condicionado = 'Condicionado'
    bloqueado = 'Bloqueado'


class ResultadoEvaluacion(enum.Enum):
    """The result an evaluation's average score gives (decision EP3); computed, never stored."""

    apto = 'Apto'
    condicionado = 'Condicionado'
    no_apto = 'No apto'


# A pending provider holds no decision; any other state has its date, and a
# conditioned or blocked one its reason. The deciding person may be missing
# when the administrator has no person record.
_PROVIDER_DECISION = (
    "(estado = 'pendiente' AND fecha_estado IS NULL AND decidido_por_id IS NULL "
    "AND motivo_estado IS NULL) OR "
    "(estado = 'aprobado' AND fecha_estado IS NOT NULL) OR "
    "(estado IN ('condicionado', 'bloqueado') AND fecha_estado IS NOT NULL "
    "AND motivo_estado IS NOT NULL)"
)

# The processes an external provider affects (decision EP1); a plain table, not
# audited itself: changes are recorded on the provider's own rows (``procesos``).
# Deleting a provider removes its links (``services.providers``); a process with
# providers cannot be deleted (``ON DELETE RESTRICT``).
proveedor_procesos = db.Table(
    'proveedor_procesos',
    db.Column('proveedor_id', db.Integer, nullable=False),
    db.Column('proceso_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('proveedor_id', 'proceso_id', name='pk_proveedor_procesos'),
    db.ForeignKeyConstraint(
        ['proveedor_id'], ['proveedores.id'],
        name='fk_proveedor_procesos_proveedor_id_proveedores', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_proveedor_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_proveedor_procesos_proceso_id', 'proceso_id'),
)


class Proveedor(RecordMetadataMixin, db.Model):
    """An external provider of products, services or processes (ISO 9001 clause 8.4).

    Decision EP1 of ``external-providers``: a unique name, a tax id (``nif``,
    unique when given), contact details, what it supplies, the processes it
    affects, the selection criteria, the next evaluation date and notes. Its
    state, with the date, the deciding person and the reason, changes only by
    an administrator's decision (EP2, CHECK ``ck_proveedores_decision``). A
    provider with evaluations or nonconformities cannot be deleted, nor can the
    person who decided its state.
    """

    __tablename__ = 'proveedores'
    __table_args__ = (
        db.UniqueConstraint('nombre', name='uq_proveedores_nombre'),
        db.UniqueConstraint('nif', name='uq_proveedores_nif'),
        db.CheckConstraint(_PROVIDER_DECISION, name='ck_proveedores_decision'),
        db.ForeignKeyConstraint(
            ['decidido_por_id'], ['personas.id'],
            name='fk_proveedores_decidido_por_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_proveedores_decidido_por_id', 'decidido_por_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    nif = db.Column(db.String(20))  # upper case, without spaces or hyphens
    contacto = db.Column(db.String(150))
    email = db.Column(db.String(255))  # stored lower-cased
    telefono = db.Column(db.String(30))
    tipo_suministro = db.Column(
        text_enum(TipoSuministro, 'ck_proveedores_tipo_suministro', length=30), nullable=False
    )
    descripcion_suministro = db.Column(db.Text)
    criterios_seleccion = db.Column(db.Text)
    estado = db.Column(
        text_enum(EstadoProveedor, 'ck_proveedores_estado'),
        nullable=False,
        default=EstadoProveedor.pendiente,
        server_default=EstadoProveedor.pendiente.name,
    )
    fecha_estado = db.Column(db.Date)
    decidido_por_id = db.Column(db.Integer, nullable=True)
    motivo_estado = db.Column(db.Text)
    fecha_proxima_evaluacion = db.Column(db.Date)
    notas = db.Column(db.Text)

    # One-way on purpose, like ``Person.roles``: a back-reference would mark
    # processes as changed (and unaudited) whenever a provider's links change.
    procesos = db.relationship(
        'ProcesoOperacion',
        secondary=proveedor_procesos,
        order_by='ProcesoOperacion.proceso',
        lazy='selectin',
    )

    @property
    def proceso_ids(self) -> list[int]:
        """Ids of the linked processes, ascending."""
        return sorted(process.id_proceso for process in self.procesos)

    def __repr__(self):
        return f'<Proveedor {self.id} {self.nombre}>'


EVALUATION_SCORES = ('calidad', 'plazo', 'servicio', 'documentacion')


class EvaluacionProveedor(RecordMetadataMixin, db.Model):
    """A scored evaluation of an external provider (ISO 9001 clause 8.4.1, decision EP3).

    Quality, delivery time, service and documentation are scored from 1 to 5;
    the average and its result are computed (``services.providers``), never
    stored. ``fecha_proxima``, the next evaluation, comes after ``fecha``.
    """

    __tablename__ = 'evaluaciones_proveedor'
    __table_args__ = (
        *(db.CheckConstraint(f'{score} BETWEEN 1 AND 5',
                             name=f'ck_evaluaciones_proveedor_{score}')
          for score in EVALUATION_SCORES),
        db.CheckConstraint('fecha_proxima IS NULL OR fecha_proxima > fecha',
                           name='ck_evaluaciones_proveedor_fecha_proxima'),
        db.ForeignKeyConstraint(
            ['proveedor_id'], ['proveedores.id'],
            name='fk_evaluaciones_proveedor_proveedor_id_proveedores', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['evaluador_id'], ['personas.id'],
            name='fk_evaluaciones_proveedor_evaluador_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_evaluaciones_proveedor_proveedor_id', 'proveedor_id'),
        db.Index('ix_evaluaciones_proveedor_evaluador_id', 'evaluador_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    proveedor_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    evaluador_id = db.Column(db.Integer, nullable=False)
    calidad = db.Column(db.Integer, nullable=False)
    plazo = db.Column(db.Integer, nullable=False)
    servicio = db.Column(db.Integer, nullable=False)
    documentacion = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.Text)
    fecha_proxima = db.Column(db.Date)

    def __repr__(self):
        return f'<EvaluacionProveedor {self.proveedor_id} {self.fecha}>'


class MetodoVerificacionProveedor(enum.Enum):
    """How what a provider supplies was verified (clause 8.4.2 d, decision D17)."""

    inspeccion = 'Inspección'
    certificado = 'Certificado del proveedor'
    ensayo = 'Ensayo'
    revision_documental = 'Revisión documental'
    otro = 'Otro'


class ResultadoVerificacionProveedor(enum.Enum):
    """What a verification of supplied products or services found (decision D17)."""

    conforme = 'Conforme'
    no_conforme = 'No conforme'


class VerificacionProveedor(RecordMetadataMixin, db.Model):
    """A verification of the products or services an external provider supplied (8.4.2 d).

    Decision D17 of ``quality-hardening``: the day (never in the future), what was verified, the
    method, the result, the person who verified it, the nonconformity it raised (optional) and a
    comment. A provider with verifications is never deleted.
    """

    __tablename__ = 'verificaciones_proveedor'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['proveedor_id'], ['proveedores.id'],
            name='fk_verificaciones_proveedor_proveedor_id_proveedores', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['verificador_id'], ['personas.id'],
            name='fk_verificaciones_proveedor_verificador_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['no_conformidad_id'], ['no_conformidades.id'],
            name='fk_verificaciones_proveedor_no_conformidad_id_no_conformidades',
            ondelete='RESTRICT',
        ),
        db.Index('ix_verificaciones_proveedor_proveedor_id', 'proveedor_id'),
        db.Index('ix_verificaciones_proveedor_verificador_id', 'verificador_id'),
        db.Index('ix_verificaciones_proveedor_no_conformidad_id', 'no_conformidad_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    proveedor_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    descripcion = db.Column(db.Text, nullable=False)  # what was verified
    metodo = db.Column(
        text_enum(MetodoVerificacionProveedor, 'ck_verificaciones_proveedor_metodo', length=30),
        nullable=False,
    )
    resultado = db.Column(
        text_enum(ResultadoVerificacionProveedor, 'ck_verificaciones_proveedor_resultado'),
        nullable=False,
    )
    verificador_id = db.Column(db.Integer, nullable=False)
    no_conformidad_id = db.Column(db.Integer, nullable=True)
    comentario = db.Column(db.Text)

    def __repr__(self):
        return f'<VerificacionProveedor {self.proveedor_id} {self.fecha}>'


class HistorialEstadoProveedor(RecordMetadataMixin, db.Model):
    """One decision on the state of an external provider (8.4, decision D17).

    Written by ``services.providers`` with each approval, condition or block: the day, the
    deciding person (when the user is linked to one; ``autor`` is the actor's label anyway), the
    previous and the new state and the reason. Never changed; it goes only with its provider.
    """

    __tablename__ = 'historial_estado_proveedor'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['proveedor_id'], ['proveedores.id'],
            name='fk_historial_estado_proveedor_proveedor_id_proveedores', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_historial_estado_proveedor_persona_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_historial_estado_proveedor_proveedor_id', 'proveedor_id'),
        db.Index('ix_historial_estado_proveedor_persona_id', 'persona_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    proveedor_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    persona_id = db.Column(db.Integer, nullable=True)
    autor = db.Column(db.String(150), nullable=False)
    estado_anterior = db.Column(
        text_enum(EstadoProveedor, 'ck_historial_estado_proveedor_estado_anterior'),
        nullable=False,
    )
    estado_nuevo = db.Column(
        text_enum(EstadoProveedor, 'ck_historial_estado_proveedor_estado_nuevo'),
        nullable=False,
    )
    motivo = db.Column(db.Text)

    def __repr__(self):
        return f'<HistorialEstadoProveedor {self.proveedor_id} {self.fecha}>'


@event.listens_for(HistorialEstadoProveedor, 'before_update')
@event.listens_for(HistorialEstadoProveedor, 'before_delete')
def _provider_state_history_is_immutable(mapper, connection, target):
    raise ValueError('El historial de estados del proveedor no se modifica ni se elimina.')


# Modelo para Control Documental
class KnowledgeType(enum.Enum):
    """Knowledge register classification, stored by member name (7.1.6)."""

    conocimiento = 'Conocimiento de la organización'
    leccion = 'Lección aprendida'


def _knowledge_association(name: str, target: str) -> db.Table:
    """One-way citations, indexed in both directions; parents remove links first."""
    return db.Table(
        name,
        db.Column('knowledge_id', db.Integer, nullable=False),
        db.Column('target_id', db.Integer, nullable=False),
        db.PrimaryKeyConstraint('knowledge_id', 'target_id', name=f'pk_{name}'),
        db.ForeignKeyConstraint(
            ['knowledge_id'], ['knowledge_items.id'],
            name=f'fk_{name}_knowledge_id', ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(
            ['target_id'], [target], name=f'fk_{name}_target_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index(f'ix_{name}_target_id', 'target_id'),
    )


KNOWLEDGE_ASSOCIATIONS = {
    'process_ids': _knowledge_association('knowledge_processes', 'procesos_operacion.id_proceso'),
    'document_ids': _knowledge_association('knowledge_documents', 'documents.id'),
    'expert_ids': _knowledge_association('knowledge_experts', 'personas.id'),
    'training_ids': _knowledge_association('knowledge_trainings', 'capacitaciones.id'),
    'requirement_ids': _knowledge_association('knowledge_requirements', 'competencias_requeridas.id'),
}
# Like MEJORA_LINKS: real, typed foreign keys, never a polymorphic unchecked id.
# The chosen column identifies the origin type; at most one may be set.
KNOWLEDGE_ORIGINS = {
    'no_conformidad_id': 'no_conformidades.id',
    'hallazgo_id': 'hallazgos_auditoria.id',
    'mejora_id': 'mejoras.id_mejora',
    'accion_revision_id': 'acciones_revision.id',
}
_KNOWLEDGE_ONE_ORIGIN = ' + '.join(
    f'(CASE WHEN {column} IS NULL THEN 0 ELSE 1 END)'
    for column in KNOWLEDGE_ORIGINS
) + ' <= 1'


class KnowledgeItem(RecordMetadataMixin, db.Model):
    """Editable organizational knowledge; retirement preserves readable history."""

    __tablename__ = 'knowledge_items'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_knowledge_items'),
        db.CheckConstraint("length(trim(title)) > 0", name='ck_knowledge_items_title'),
        db.CheckConstraint("length(trim(summary)) > 0", name='ck_knowledge_items_summary'),
        db.CheckConstraint(_KNOWLEDGE_ONE_ORIGIN, name='ck_knowledge_items_one_origin'),
        *(db.ForeignKeyConstraint(
            [column], [target], name=f'fk_knowledge_items_{column}',
            ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in KNOWLEDGE_ORIGINS.items()),
        *(db.Index(f'ix_knowledge_items_{column}', column)
          for column in KNOWLEDGE_ORIGINS),
    )
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(text_enum(KnowledgeType, 'ck_knowledge_items_kind'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    source = db.Column(db.Text)
    owner_id = person_link('knowledge_items', 'owner_id')
    owner_id.nullable = False
    next_review_date = db.Column(db.Date)
    retired = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    no_conformidad_id = db.Column(db.Integer)
    hallazgo_id = db.Column(db.Integer)
    mejora_id = db.Column(db.Integer)
    accion_revision_id = db.Column(db.Integer)

    # No backrefs: citations must not dirty or audit the cited records.
    processes = db.relationship('ProcesoOperacion', secondary=KNOWLEDGE_ASSOCIATIONS['process_ids'],
                                order_by='ProcesoOperacion.id_proceso', lazy='selectin')
    documents = db.relationship('Document', secondary=KNOWLEDGE_ASSOCIATIONS['document_ids'],
                               order_by='Document.id', lazy='selectin')
    experts = db.relationship('Person', secondary=KNOWLEDGE_ASSOCIATIONS['expert_ids'],
                             order_by='Person.id', lazy='selectin')
    trainings = db.relationship('Capacitacion', secondary=KNOWLEDGE_ASSOCIATIONS['training_ids'],
                               order_by='Capacitacion.id', lazy='selectin')
    requirements = db.relationship('CompetenceRequirement',
                                   secondary=KNOWLEDGE_ASSOCIATIONS['requirement_ids'],
                                   order_by='CompetenceRequirement.id', lazy='selectin')

    @property
    def process_ids(self) -> list[int]:
        """Affected process ids, ascending."""
        return sorted(row.id_proceso for row in self.processes)

    @property
    def document_ids(self) -> list[int]:
        """Document ids, ascending."""
        return sorted(row.id for row in self.documents)

    @property
    def expert_ids(self) -> list[int]:
        """Expert person ids, ascending."""
        return sorted(row.id for row in self.experts)

    @property
    def training_ids(self) -> list[int]:
        """Training ids, ascending."""
        return sorted(row.id for row in self.trainings)

    @property
    def requirement_ids(self) -> list[int]:
        """Competence requirement ids, ascending."""
        return sorted(row.id for row in self.requirements)


class CommunicationScope(enum.Enum):
    """Internal, external or shared communication audiences (ISO 9001 7.4)."""

    interna = 'Interna'
    externa = 'Externa'
    ambas = 'Ambas'


class CommunicationChannel(enum.Enum):
    """The communication plan vocabulary, distinct from customer contact channels."""

    correo = 'correo'
    reunion = 'reunión'
    telefono = 'teléfono'
    tablon_intranet = 'tablón o intranet'
    web = 'web'
    otro = 'otro'


def _communication_association(name: str, target: str, *,
                               source: str = 'communication_plan.id') -> db.Table:
    """One-way audience citations with indexed, restrictive foreign keys."""
    return db.Table(
        name,
        db.Column('communication_id', db.Integer, nullable=False),
        db.Column('target_id', db.Integer, nullable=False),
        db.PrimaryKeyConstraint('communication_id', 'target_id', name=f'pk_{name}'),
        db.ForeignKeyConstraint(
            ['communication_id'], [source],
            name=f'fk_{name}_communication_id', ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(
            ['target_id'], [target], name=f'fk_{name}_target_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index(f'ix_{name}_target_id', 'target_id'),
    )


COMMUNICATION_ASSOCIATIONS = {
    'stakeholder_ids': _communication_association(
        'communication_stakeholders', 'partes_interesadas.id_interesado'),
    'customer_ids': _communication_association('communication_customers', 'clientes.id'),
    'provider_ids': _communication_association('communication_providers', 'proveedores.id'),
    'person_ids': _communication_association('communication_people', 'personas.id'),
}


class CommunicationPlan(RecordMetadataMixin, db.Model):
    """What, when, to whom, how and who communicates; not evidence of delivery."""

    __tablename__ = 'communication_plan'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_communication_plan'),
        *(db.CheckConstraint(f'length(trim({column})) > 0',
                             name=f'ck_communication_plan_{column}')
          for column in ('title', 'content', 'frequency')),
        db.ForeignKeyConstraint(
            ['owner_id'], ['personas.id'], name='fk_communication_plan_owner_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index('ix_communication_plan_owner_id', 'owner_id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    scope = db.Column(text_enum(CommunicationScope, 'ck_communication_plan_scope'), nullable=False)
    channel = db.Column(text_enum(CommunicationChannel, 'ck_communication_plan_channel'), nullable=False)
    channel_detail = db.Column(db.Text)
    audience_text = db.Column(db.Text)
    owner_id = db.Column(db.Integer, nullable=False)
    frequency = db.Column(db.Text, nullable=False)
    next_date = db.Column(db.Date, nullable=False)
    retired = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Marks plans for what is communicated to customers in a contingency (8.2.1 e).
    contingency = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    # No backrefs: changing the audience must never dirty a cited record.
    stakeholders = db.relationship(
        'ParteInteresada', secondary=COMMUNICATION_ASSOCIATIONS['stakeholder_ids'],
        order_by='ParteInteresada.id_interesado', lazy='selectin')
    customers = db.relationship(
        'Cliente', secondary=COMMUNICATION_ASSOCIATIONS['customer_ids'],
        order_by='Cliente.id', lazy='selectin')
    providers = db.relationship(
        'Proveedor', secondary=COMMUNICATION_ASSOCIATIONS['provider_ids'],
        order_by='Proveedor.id', lazy='selectin')
    people = db.relationship(
        'Person', secondary=COMMUNICATION_ASSOCIATIONS['person_ids'],
        order_by='Person.id', lazy='selectin')

    @property
    def stakeholder_ids(self) -> list[int]:
        """Interested party audience ids, ascending."""
        return sorted(row.id_interesado for row in self.stakeholders)

    @property
    def customer_ids(self) -> list[int]:
        """Customer audience ids, ascending."""
        return sorted(row.id for row in self.customers)

    @property
    def provider_ids(self) -> list[int]:
        """Provider audience ids, ascending."""
        return sorted(row.id for row in self.providers)

    @property
    def person_ids(self) -> list[int]:
        """Person audience ids, ascending."""
        return sorted(row.id for row in self.people)


communication_log_stakeholders = _communication_association(
    'communication_log_stakeholders', 'partes_interesadas.id_interesado',
    source='communication_log.id')


class CommunicationLog(RecordMetadataMixin, db.Model):
    """Immutable evidence of one communication and the next date chosen then."""

    __tablename__ = 'communication_log'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_communication_log'),
        db.CheckConstraint('length(trim(evidence)) > 0',
                           name='ck_communication_log_evidence'),
        db.CheckConstraint('next_date > date', name='ck_communication_log_next_date'),
        db.ForeignKeyConstraint(
            ['plan_id'], ['communication_plan.id'], name='fk_communication_log_plan_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(
            ['communicator_id'], ['personas.id'], name='fk_communication_log_communicator_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(
            ['policy_revision_id'], ['document_revisions.id'],
            name='fk_communication_log_policy_revision_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index('ix_communication_log_policy_revision_id', 'policy_revision_id'),
        db.Index('ix_communication_log_history', 'plan_id', 'date', 'id'),
        db.Index('ix_communication_log_communicator_id', 'communicator_id'),
        db.Index('ix_communication_log_created_by_id', 'created_by_id'),
        db.Index('ix_communication_log_updated_by_id', 'updated_by_id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date, nullable=False)
    communicator_id = db.Column(db.Integer, nullable=False)
    channel = db.Column(text_enum(CommunicationChannel, 'ck_communication_log_channel'),
                        nullable=False)
    channel_detail = db.Column(db.Text)
    audience_text = db.Column(db.Text)
    summary = db.Column(db.Text)
    evidence = db.Column(db.Text, nullable=False)
    next_date = db.Column(db.Date, nullable=False)
    policy_revision_id = db.Column(db.Integer)
    policy_revision = db.relationship('DocumentRevision')
    stakeholders = db.relationship(
        'ParteInteresada', secondary=communication_log_stakeholders,
        order_by='ParteInteresada.id_interesado', lazy='selectin')

    @property
    def stakeholder_ids(self) -> list[int]:
        """Actual interested party recipients, unique and ascending."""
        return sorted(row.id_interesado for row in self.stakeholders)


# The 2026 text adds an item on quality culture and ethical behaviour whose
# final lettering is not known yet, so it is stored under a descriptive code.
LEADERSHIP_CULTURE = '5.1.1 cultura'
LEADERSHIP_SUBCLAUSES = tuple(
    [f'5.1.1 {letter}' for letter in 'abcdefghij'] + [LEADERSHIP_CULTURE] +
    [f'5.1.2 {letter}' for letter in 'abc'])
LEADERSHIP_LABELS = {
    LEADERSHIP_CULTURE: 'Promover la cultura de la calidad y el comportamiento ético',
}

# Reuse the communication citation schema, including its legacy source-column
# name (communication_id); here that source points to leadership evidence.
LEADERSHIP_ASSOCIATIONS = {
    key: _communication_association(name, target, source='leadership_evidence.id')
    for key, name, target in (
        ('review_ids', 'leadership_reviews', 'revisiones_direccion.id'),
        ('communication_ids', 'leadership_communications', 'communication_log.id'),
        ('objective_ids', 'leadership_objectives', 'objetivos_calidad.id'),
    )
}


class LeadershipEvidence(RecordMetadataMixin, db.Model):
    """Append-only leadership evidence, independent of later role/person changes."""

    __tablename__ = 'leadership_evidence'
    __table_args__ = (
        db.CheckConstraint('length(trim(description)) > 0', name='ck_leadership_description'),
        db.CheckConstraint('CAST(subclause AS TEXT) IN (' +
                           ', '.join(repr(code) for code in LEADERSHIP_SUBCLAUSES) + ')',
                           name='ck_leadership_subclause'),
    )
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey('personas.id',
        name='fk_leadership_evidence_person', ondelete='RESTRICT', onupdate='RESTRICT'),
        nullable=False, index=True)
    subclause = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    reference = db.Column(db.Text)
    person = db.relationship('Person')
    reviews = db.relationship('RevisionDireccion', secondary=LEADERSHIP_ASSOCIATIONS['review_ids'],
                              order_by='RevisionDireccion.id', lazy='selectin')
    communications = db.relationship('CommunicationLog',
        secondary=LEADERSHIP_ASSOCIATIONS['communication_ids'],
        order_by='CommunicationLog.id', lazy='selectin')
    objectives = db.relationship('ObjetivoCalidad', secondary=LEADERSHIP_ASSOCIATIONS['objective_ids'],
                                 order_by='ObjetivoCalidad.id', lazy='selectin')
    annulment = db.relationship('LeadershipAnnulment', uselist=False, lazy='selectin')

    @property
    def review_ids(self):
        return sorted(row.id for row in self.reviews)

    @property
    def communication_ids(self):
        return sorted(row.id for row in self.communications)

    @property
    def objective_ids(self):
        return sorted(row.id for row in self.objectives)


class LeadershipAnnulment(RecordMetadataMixin, db.Model):
    """One immutable, reasoned web decision; the original evidence is never edited."""

    __tablename__ = 'leadership_annulments'
    __table_args__ = (
        db.CheckConstraint('length(trim(reason)) > 0', name='ck_leadership_annulment_reason'),
    )
    id = db.Column(db.Integer, primary_key=True)
    evidence_id = db.Column(db.Integer, db.ForeignKey('leadership_evidence.id',
        name='fk_leadership_annulments_evidence', ondelete='RESTRICT', onupdate='RESTRICT'),
        nullable=False, unique=True)
    reason = db.Column(db.Text, nullable=False)


class TipoInfraestructura(enum.Enum):
    edificio = 'Edificio'
    equipo_proceso = 'Equipo de proceso'
    hardware_software = 'Hardware/software'
    transporte = 'Transporte'
    tic = 'TIC'


class TipoMantenimiento(enum.Enum):
    preventivo = 'Preventivo'
    correctivo = 'Correctivo'


class ResultadoMantenimiento(enum.Enum):
    conforme = 'Conforme'
    no_conforme = 'No conforme'


infraestructura_procesos = db.Table(
    'infraestructura_procesos',
    db.Column('elemento_id', db.Integer, db.ForeignKey(
        'infraestructura.id', name='fk_infraestructura_procesos_elemento_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), primary_key=True),
    db.Column('proceso_id', db.Integer, db.ForeignKey(
        'procesos_operacion.id_proceso', name='fk_infraestructura_procesos_proceso_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), primary_key=True),
    db.Index('ix_infraestructura_procesos_proceso_id', 'proceso_id'),
)


class ElementoInfraestructura(RecordMetadataMixin, db.Model):
    """Infrastructure identity and the explicit next maintenance date (7.1.3)."""

    __tablename__ = 'infraestructura'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), nullable=False, unique=True)
    nombre = db.Column(db.String(200), nullable=False)
    tipo = db.Column(text_enum(TipoInfraestructura, 'ck_infraestructura_tipo'), nullable=False)
    responsable_id = person_link('infraestructura', 'responsable_id')
    ubicacion = db.Column(db.String(200))
    frecuencia = db.Column(db.Text, nullable=False)
    fecha_proxima = db.Column(db.Date, nullable=False)
    retirado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    procesos = db.relationship('ProcesoOperacion', secondary=infraestructura_procesos,
                               order_by='ProcesoOperacion.id_proceso', lazy='selectin')

    @property
    def proceso_ids(self) -> list[int]:
        """Supported process ids, unique and ascending, shared by audit and MCP."""
        return sorted(row.id_proceso for row in self.procesos)


class MantenimientoInfraestructura(RecordMetadataMixin, db.Model):
    """Immutable intervention evidence, optionally citing an existing NC."""

    __tablename__ = 'mantenimientos_infraestructura'
    __table_args__ = (
        db.CheckConstraint('length(trim(evidencia)) > 0', name='ck_mant_infra_evidencia'),
        db.CheckConstraint('fecha_proxima > fecha', name='ck_mant_infra_proxima'),
        db.CheckConstraint("resultado = 'conforme' OR (acciones IS NOT NULL AND "
                           "length(trim(acciones)) > 0)", name='ck_mant_infra_acciones'),
        db.Index('ix_mant_infra_historial', 'elemento_id', 'fecha', 'id'),
        db.Index('ix_mant_infra_no_conformidad_id', 'no_conformidad_id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    elemento_id = db.Column(db.Integer, db.ForeignKey(
        'infraestructura.id', name='fk_mant_infra_elemento_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    tipo = db.Column(text_enum(TipoMantenimiento, 'ck_mant_infra_tipo'), nullable=False)
    resultado = db.Column(text_enum(ResultadoMantenimiento, 'ck_mant_infra_resultado'), nullable=False)
    realizado_por = db.Column(db.String(200), nullable=False)
    evidencia = db.Column(db.Text, nullable=False)
    acciones = db.Column(db.Text)
    no_conformidad_id = db.Column(db.Integer, db.ForeignKey(
        'no_conformidades.id', name='fk_mant_infra_no_conformidad_id',
        ondelete='RESTRICT', onupdate='RESTRICT'))
    fecha_proxima = db.Column(db.Date, nullable=False)


class FactorAmbiente(enum.Enum):
    fisico = 'Físico'
    social = 'Social'
    psicologico = 'Psicológico'


class CondicionAmbiente(RecordMetadataMixin, db.Model):
    """Required environment for exactly one process (ISO 9001 7.1.4)."""

    __tablename__ = 'condiciones_ambiente'
    id = db.Column(db.Integer, primary_key=True)
    proceso_id = db.Column(db.Integer, db.ForeignKey(
        'procesos_operacion.id_proceso', name='fk_condiciones_ambiente_proceso_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False, index=True)
    factor = db.Column(text_enum(FactorAmbiente, 'ck_condiciones_ambiente_factor'), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    criterio = db.Column(db.Text, nullable=False)
    frecuencia = db.Column(db.Text, nullable=False)
    responsable_id = person_link('condiciones_ambiente', 'responsable_id')
    fecha_proxima = db.Column(db.Date, nullable=False)
    retirado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    process = db.relationship('ProcesoOperacion', lazy='selectin')


class ComprobacionAmbiente(RecordMetadataMixin, db.Model):
    """Immutable check evidence and the next date explicitly chosen then."""

    __tablename__ = 'comprobaciones_ambiente'
    __table_args__ = (
        db.CheckConstraint('length(trim(evidencia)) > 0', name='ck_comp_ambiente_evidencia'),
        db.CheckConstraint('fecha_proxima > fecha', name='ck_comp_ambiente_proxima'),
        db.CheckConstraint("resultado = 'conforme' OR (acciones IS NOT NULL AND "
                           "length(trim(acciones)) > 0)", name='ck_comp_ambiente_acciones'),
        db.Index('ix_comp_ambiente_historial', 'condicion_id', 'fecha', 'id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    condicion_id = db.Column(db.Integer, db.ForeignKey(
        'condiciones_ambiente.id', name='fk_comp_ambiente_condicion_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    resultado = db.Column(text_enum(ResultadoMantenimiento, 'ck_comp_ambiente_resultado'), nullable=False)
    realizado_por = db.Column(db.String(200), nullable=False)
    evidencia = db.Column(db.Text, nullable=False)
    acciones = db.Column(db.Text)
    fecha_proxima = db.Column(db.Date, nullable=False)


class ControlOperacional(RecordMetadataMixin, db.Model):
    """Control plan for exactly one process (ISO 9001 8.1)."""

    __tablename__ = 'controles_operacionales'
    id = db.Column(db.Integer, primary_key=True)
    proceso_id = db.Column(db.Integer, db.ForeignKey(
        'procesos_operacion.id_proceso', name='fk_controles_operacionales_proceso_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False, index=True)
    descripcion = db.Column(db.Text, nullable=False)
    criterio = db.Column(db.Text, nullable=False)
    frecuencia = db.Column(db.Text, nullable=False)
    responsable_id = person_link('controles_operacionales', 'responsable_id')
    registro_esperado = db.Column(db.Text, nullable=False)
    fecha_proxima = db.Column(db.Date, nullable=False)
    retirado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    process = db.relationship('ProcesoOperacion', lazy='selectin')


class EjecucionControl(RecordMetadataMixin, db.Model):
    """Immutable execution evidence, optionally citing an existing NC."""

    __tablename__ = 'ejecuciones_control'
    __table_args__ = (
        db.CheckConstraint('length(trim(evidencia)) > 0', name='ck_ejec_control_evidencia'),
        db.CheckConstraint('fecha_proxima > fecha', name='ck_ejec_control_proxima'),
        db.CheckConstraint("resultado = 'conforme' OR (acciones IS NOT NULL AND "
                           "length(trim(acciones)) > 0)", name='ck_ejec_control_acciones'),
        db.Index('ix_ejec_control_historial', 'control_id', 'fecha', 'id'),
        db.Index('ix_ejec_control_no_conformidad_id', 'no_conformidad_id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    control_id = db.Column(db.Integer, db.ForeignKey(
        'controles_operacionales.id', name='fk_ejec_control_control_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    resultado = db.Column(text_enum(ResultadoMantenimiento, 'ck_ejec_control_resultado'), nullable=False)
    realizado_por = db.Column(db.String(200), nullable=False)
    evidencia = db.Column(db.Text, nullable=False)
    acciones = db.Column(db.Text)
    no_conformidad_id = db.Column(db.Integer, db.ForeignKey(
        'no_conformidades.id', name='fk_ejec_control_no_conformidad_id',
        ondelete='RESTRICT', onupdate='RESTRICT'))
    fecha_proxima = db.Column(db.Date, nullable=False)


class TipoComprobacionEquipo(enum.Enum):
    calibracion = 'Calibración'
    verificacion = 'Verificación'


class ResultadoComprobacionEquipo(enum.Enum):
    apto = 'Apto'
    no_apto = 'No apto'


class EquipoMedicion(RecordMetadataMixin, db.Model):
    """Equipment identity; suitability is derived from immutable checks."""

    __tablename__ = 'equipos_medicion'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), nullable=False, unique=True)
    nombre = db.Column(db.String(200), nullable=False)
    numero_serie = db.Column(db.String(100))
    ubicacion = db.Column(db.String(200))
    uso_previsto = db.Column(db.Text)
    identificacion_estado = db.Column(db.Text)
    medidas_proteccion = db.Column(db.Text)
    responsable_id = person_link('equipos_medicion', 'responsable_id')
    retirado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())


class ComprobacionEquipo(RecordMetadataMixin, db.Model):
    """An immutable calibration or verification and its traceable evidence."""

    __tablename__ = 'comprobaciones_equipo'
    __table_args__ = (
        db.CheckConstraint(
            "(resultado = 'no_apto' AND evaluacion_impacto IS NOT NULL "
            "AND length(trim(evaluacion_impacto)) > 0 AND acciones IS NOT NULL "
            "AND length(trim(acciones)) > 0) OR resultado = 'apto'",
            name='ck_comprobaciones_equipo_impacto'),
        db.CheckConstraint(
            "(resultado = 'apto' AND fecha_proxima IS NOT NULL AND fecha_proxima > fecha) "
            "OR (resultado = 'no_apto' AND fecha_proxima IS NULL)",
            name='ck_comprobaciones_equipo_proxima'),
        db.CheckConstraint('patron_id <> equipo_id', name='ck_comprobaciones_equipo_patron'),
        # Rows recorded before the answers existed keep all three empty; a new row
        # carries both answers, and a "no" needs a non-blank observation.
        db.CheckConstraint(
            "(etiqueta_actualizada IS NULL AND proteccion_intacta IS NULL "
            "AND observacion_proteccion IS NULL) "
            "OR (etiqueta_actualizada IS NOT NULL AND proteccion_intacta IS NOT NULL "
            "AND ((etiqueta_actualizada AND proteccion_intacta) "
            "OR (observacion_proteccion IS NOT NULL AND length(trim(observacion_proteccion)) > 0)))",
            name='ck_comprobaciones_equipo_proteccion'),
        db.Index('ix_comprobaciones_equipo_patron_id', 'patron_id'),
        db.Index('ix_comprobaciones_equipo_historial', 'equipo_id', 'fecha', 'id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    equipo_id = db.Column(db.Integer, db.ForeignKey(
        'equipos_medicion.id', name='fk_comprobaciones_equipo_equipo_id', ondelete='RESTRICT'),
        nullable=False)
    patron_id = db.Column(db.Integer, db.ForeignKey(
        'equipos_medicion.id', name='fk_comprobaciones_equipo_patron_id', ondelete='RESTRICT'))
    patron = db.relationship('EquipoMedicion', foreign_keys=[patron_id], viewonly=True, lazy='selectin')
    equipo = db.relationship('EquipoMedicion', foreign_keys=[equipo_id], viewonly=True, lazy='selectin')
    fecha = db.Column(db.Date, nullable=False)
    tipo = db.Column(text_enum(TipoComprobacionEquipo, 'ck_comprobaciones_equipo_tipo'),
                     nullable=False)
    resultado = db.Column(text_enum(ResultadoComprobacionEquipo, 'ck_comprobaciones_equipo_resultado'),
                          nullable=False)
    realizado_por = db.Column(db.String(200), nullable=False)
    referencia = db.Column(db.Text, nullable=False)
    certificado = db.Column(db.String(200))
    fecha_proxima = db.Column(db.Date)
    evaluacion_impacto = db.Column(db.Text)
    acciones = db.Column(db.Text)
    etiqueta_actualizada = db.Column(db.Boolean)
    proteccion_intacta = db.Column(db.Boolean)
    observacion_proteccion = db.Column(db.Text)
    certificate = db.relationship('EquipmentCheckCertificate', uselist=False,
                                  lazy='selectin', viewonly=True)


class EquipmentCheckCertificate(RecordMetadataMixin, db.Model):
    """Insertion-only certificate, created together with its immutable check."""

    __tablename__ = 'equipment_check_certificates'
    __table_args__ = (
        db.CheckConstraint('attachment_size > 0', name='ck_equipment_certificate_size'),
        db.CheckConstraint("attachment_mime = 'application/pdf'", name='ck_equipment_certificate_pdf'),
    )
    id = db.Column(db.Integer, primary_key=True)
    check_id = db.Column(db.Integer, db.ForeignKey('comprobaciones_equipo.id',
        name='fk_equipment_certificate_check', ondelete='RESTRICT', onupdate='RESTRICT'),
        nullable=False, unique=True)
    attachment_path = db.Column(db.String(32), nullable=False, unique=True)
    attachment_name = db.Column(db.String(255), nullable=False)
    attachment_size = db.Column(db.Integer, nullable=False)
    attachment_sha256 = db.Column(db.String(64), nullable=False)
    attachment_mime = db.Column(db.String(100), nullable=False)


class DocumentCategory(enum.Enum):
    MANUAL_CALIDAD = 'Manual de Calidad'
    PROCEDIMIENTO_OPERATIVO = 'Procedimiento Operativo'
    INSTRUCCION_TRABAJO = 'Instrucción de Trabajo'
    PLAN_ACCION_CORRECTIVA = 'Plan de Acción Correctiva'
    PLAN_ACCION_PREVENTIVA = 'Plan de Acción Preventiva'
    REGISTRO_CALIDAD = 'Registro de Calidad'
    INFORME_REVISION = 'Informe de Revisión por la Dirección'
    POLITICA_SEGURIDAD = 'Política de Seguridad y Salud Ocupacional'
    INDICADOR_DESEMPENO = 'Indicador de Desempeño'
    PLAN_CAPACITACION = 'Plan de Capacitación'
    POLITICA_CALIDAD = 'Política de Calidad'
    OTRO = 'Otro'

class Document(RecordMetadataMixin, db.Model):
    """A controlled document (ISO 9001 clause 7.5, ``document-control``).

    It keeps its identity, owner and next review date (decision DC5); its text
    lives in numbered revisions (``DocumentRevision``). Documents are withdrawn
    (``withdrawn_*``, DC6), never deleted, and a withdrawn one is read-only.
    ``owner_id`` is required by the service; documents older than it keep none.
    """

    __tablename__ = 'documents'
    __table_args__ = (
        db.CheckConstraint("NOT public_policy OR CAST(category AS TEXT) = 'POLITICA_CALIDAD'",
                           name='ck_documents_public_policy_category'),
        # 7.5.3: an external document names its issuer; an internal one has none.
        db.CheckConstraint(
            '(origen_externo AND emisor_externo IS NOT NULL AND length(trim(emisor_externo)) > 0) '
            'OR (NOT origen_externo AND emisor_externo IS NULL)',
            name='ck_documents_origen_externo'),
        db.CheckConstraint('conservacion_meses IS NULL OR conservacion_meses > 0',
                           name='ck_documents_conservacion_meses'),
    )
    origen_externo = db.Column(db.Boolean, nullable=False, default=False,
                               server_default=db.false())
    emisor_externo = db.Column(db.String(200))
    # Months an obsolete revision is kept after it became obsolete; NULL keeps it for ever.
    conservacion_meses = db.Column(db.Integer)
    public_policy = db.Column(db.Boolean, nullable=False, default=False,
                              server_default=db.false())
    requires_read_confirmation = db.Column(db.Boolean, nullable=False, default=False,
                                           server_default=db.false())
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(50), nullable=False, unique=True, index=True)
    category = db.Column(db.Enum(DocumentCategory), nullable=False)
    owner_id = person_link('documents', 'owner_id')
    next_review_date = db.Column(db.Date)
    withdrawn_at = db.Column(db.Date)
    withdrawn_reason = db.Column(db.Text)
    withdrawn_by_id = person_link('documents', 'withdrawn_by_id')

    def __repr__(self):
        return f'<Document {self.code}>'


class MetodoDisposicion(enum.Enum):
    """How an obsolete revision was disposed of once its retention ended (7.5.3 d)."""

    destruida = 'Destruida'
    archivada = 'Archivada fuera del sistema'


class EstadoRevision(enum.Enum):
    """Where a document revision stands (decision DC2 of ``document-control``).

    Only ``services.document_revisions`` changes it; ``vigente`` and
    ``obsoleto`` revisions never change again (DC3).
    """

    borrador = 'Borrador'
    en_revision = 'En revisión'
    aprobado = 'Aprobado'
    vigente = 'Vigente'
    obsoleto = 'Obsoleto'


# DC1: at most one revision in preparation and one in force per document.
_PENDING_REVISION = db.text("estado IN ('borrador', 'en_revision', 'aprobado')")
_EFFECTIVE_REVISION = db.text("estado = 'vigente'")
# An attachment is recorded whole (all five columns) or not at all (DC7). The
# services read this tuple too, so the columns are named in one place only.
ATTACHMENT_COLUMNS = ('attachment_name', 'attachment_path', 'attachment_size',
                      'attachment_sha256', 'attachment_mime')
_ATTACHMENT_COMPLETE = (
    '(' + ' AND '.join(f'{c} IS NULL' for c in ATTACHMENT_COLUMNS) + ') OR ('
    + ' AND '.join(f'{c} IS NOT NULL' for c in ATTACHMENT_COLUMNS) + ' AND attachment_size > 0)'
)


class DocumentRevision(RecordMetadataMixin, db.Model):
    """One numbered revision of a document's text (decisions DC1-DC3, DC7, DC8).

    ``author_id`` is required by the service; revisions converted from the
    documents that predate revisions have none and keep the old version text,
    approver and signature in the ``legacy_*`` columns. The optional attachment
    is a file in the document storage directory (``services.document_files``):
    ``attachment_path`` is its random stored name, unique so that no two
    revisions share a file, and the other ``attachment_*`` columns describe it.
    """

    __tablename__ = 'document_revisions'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['document_id'], ['documents.id'],
            name='fk_document_revisions_document_id_documents', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['author_id'], ['personas.id'],
            name='fk_document_revisions_author_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['approver_id'], ['personas.id'],
            name='fk_document_revisions_approver_id_personas', ondelete='RESTRICT',
        ),
        db.UniqueConstraint('document_id', 'numero', name='uq_document_revisions_document_id_numero'),
        db.Index('ix_document_revisions_author_id', 'author_id'),
        db.Index('ix_document_revisions_approver_id', 'approver_id'),
        db.Index('uq_document_revisions_pending', 'document_id', unique=True,
                 postgresql_where=_PENDING_REVISION, sqlite_where=_PENDING_REVISION),
        db.Index('uq_document_revisions_effective', 'document_id', unique=True,
                 postgresql_where=_EFFECTIVE_REVISION, sqlite_where=_EFFECTIVE_REVISION),
        db.UniqueConstraint('attachment_path', name='uq_document_revisions_attachment_path'),
        db.CheckConstraint(_ATTACHMENT_COMPLETE, name='ck_document_revisions_attachment'),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, nullable=False)
    numero = db.Column(db.Integer, nullable=False)
    estado = db.Column(
        text_enum(EstadoRevision, 'ck_document_revisions_estado'),
        nullable=False,
        default=EstadoRevision.borrador,
        server_default=EstadoRevision.borrador.name,
    )
    content = db.Column(db.Text, nullable=False)
    change_summary = db.Column(db.Text)  # required to submit the revision for review
    author_id = db.Column(db.Integer, nullable=True)
    approver_id = db.Column(db.Integer, nullable=True)
    approved_at = db.Column(db.Date)
    effective_from = db.Column(db.Date)
    obsolete_from = db.Column(db.Date)
    review_comment = db.Column(db.Text)  # the latest rejection's reason
    legacy_version = db.Column(db.String(10))
    legacy_approved_by = db.Column(db.String(100))
    legacy_signature = db.Column(db.String(255))
    attachment_name = db.Column(db.String(255))  # sanitized display name
    attachment_path = db.Column(db.String(32))  # stored name: uuid4().hex, never a path
    attachment_size = db.Column(db.Integer)  # bytes
    attachment_sha256 = db.Column(db.String(64))  # hex digest
    attachment_mime = db.Column(db.String(100))  # detected from the content

    document = db.relationship('Document')

    def __repr__(self):
        return f'<DocumentRevision {self.document_id}#{self.numero}>'


class DisposicionRevision(RecordMetadataMixin, db.Model):
    """The disposition of an obsolete revision: one immutable record per revision.

    Written by ``document_revisions.dispose`` after the retention period of the
    document has ended; never changed or deleted. A ``destruida`` revision keeps
    its attachment row and checksum as evidence, but its file is no longer served.
    """

    __tablename__ = 'disposiciones_revision'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['revision_id'], ['document_revisions.id'],
            name='fk_disposiciones_revision_revision_id_document_revisions',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_disposiciones_revision_persona_id_personas', ondelete='RESTRICT'),
        db.UniqueConstraint('revision_id', name='uq_disposiciones_revision_revision_id'),
        db.Index('ix_disposiciones_revision_persona_id', 'persona_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    revision_id = db.Column(db.Integer, nullable=False)
    metodo = db.Column(text_enum(MetodoDisposicion, 'ck_disposiciones_revision_metodo'),
                       nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    persona_id = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.Text)

    def __repr__(self):
        return f'<DisposicionRevision {self.revision_id}>'


@event.listens_for(DisposicionRevision, 'before_update')
@event.listens_for(DisposicionRevision, 'before_delete')
def _disposition_is_immutable(mapper, connection, target):
    raise ValueError('Las disposiciones de revisión no se modifican ni se eliminan.')


class AwarenessState(enum.Enum):
    borrador = 'Borrador'
    cerrada = 'Cerrada'


class AwarenessResult(enum.Enum):
    comprende = 'Comprende'
    requiere_refuerzo = 'Requiere refuerzo'


class AwarenessMethod(enum.Enum):
    pregunta = 'Pregunta'
    cuestionario = 'Cuestionario'
    observacion = 'Observación'


awareness_revisions = db.Table(
    'awareness_revisions',
    db.Column('session_id', db.Integer, db.ForeignKey(
        'awareness_sessions.id', name='fk_awareness_revisions_session', ondelete='RESTRICT'),
        primary_key=True),
    db.Column('revision_id', db.Integer, db.ForeignKey(
        'document_revisions.id', name='fk_awareness_revisions_revision', ondelete='RESTRICT'),
        primary_key=True, index=True),
)


# The roles whose responsibilities and authorities a session communicated (5.3); a
# plain table like ``awareness_revisions``: its changes are recorded on the
# session's own audit rows (``role_ids``). Both keys are ``ON DELETE RESTRICT``: a
# role a session cites cannot be deleted, and the links go before the session.
awareness_roles = db.Table(
    'awareness_roles',
    db.Column('session_id', db.Integer, nullable=False),
    db.Column('rol_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('session_id', 'rol_id', name='pk_awareness_roles'),
    db.ForeignKeyConstraint(
        ['session_id'], ['awareness_sessions.id'],
        name='fk_awareness_roles_session_id_awareness_sessions', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['rol_id'], ['roles_responsabilidades.id_rol'],
        name='fk_awareness_roles_rol_id_roles_responsabilidades', ondelete='RESTRICT',
    ),
    db.Index('ix_awareness_roles_rol_id', 'rol_id'),
)


class AwarenessSession(RecordMetadataMixin, db.Model):
    """Draft awareness session; closing freezes every part of the aggregate."""

    __tablename__ = 'awareness_sessions'
    __table_args__ = (
        db.CheckConstraint('topic_a OR topic_b OR topic_c OR topic_d OR topic_culture',
                           name='ck_awareness_sessions_topics'),
        db.CheckConstraint("state = 'borrador' OR (evidence IS NOT NULL AND trim(evidence) <> '')",
                           name='ck_awareness_sessions_evidence'),
        db.CheckConstraint("(state = 'borrador' AND objectives_snapshot IS NULL) OR "
                           "(state = 'cerrada' AND objectives_snapshot IS NOT NULL)",
                           name='ck_awareness_sessions_snapshot'),
    )
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False)
    presenter_id = db.Column(db.Integer, db.ForeignKey(
        'personas.id', name='fk_awareness_sessions_presenter', ondelete='RESTRICT'),
        nullable=False, index=True)
    topic_a = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    topic_b = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    topic_c = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    topic_d = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Added by the 2026 text, whose lettering is unknown, so the name has no letter.
    topic_culture = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    evidence = db.Column(db.Text)
    state = db.Column(text_enum(AwarenessState, 'ck_awareness_sessions_state'),
                      nullable=False, default=AwarenessState.borrador, server_default='borrador')
    objectives_snapshot = db.Column(
        db.JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), 'postgresql'))
    attendees = db.relationship('AwarenessAttendee', order_by='AwarenessAttendee.persona_id',
                                passive_deletes='all')
    revisions = db.relationship('DocumentRevision', secondary=awareness_revisions,
                                order_by='DocumentRevision.id')
    roles = db.relationship('RolResponsabilidad', secondary=awareness_roles,
                            order_by='RolResponsabilidad.id_rol')

    @property
    def attendee_ids(self):
        return sorted(row.persona_id for row in self.attendees)

    @property
    def revision_ids(self):
        return sorted(row.id for row in self.revisions)

    @property
    def role_ids(self):
        return sorted(row.id_rol for row in self.roles)


class AwarenessAttendee(RecordMetadataMixin, db.Model):
    __tablename__ = 'awareness_attendees'
    __table_args__ = (
        db.UniqueConstraint('session_id', 'persona_id', name='uq_awareness_attendees_person'),
        db.CheckConstraint('(result IS NULL AND method IS NULL AND reinforcement_action IS NULL) OR '
                           '(result IS NOT NULL AND method IS NOT NULL)',
                           name='ck_awareness_attendees_result'),
        db.CheckConstraint("result <> 'requiere_refuerzo' OR (reinforcement_action IS NOT NULL "
                           "AND trim(reinforcement_action) <> '')",
                           name='ck_awareness_attendees_reinforcement'),
    )
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey(
        'awareness_sessions.id', name='fk_awareness_attendees_session', ondelete='RESTRICT'),
        nullable=False, index=True)
    persona_id = db.Column(db.Integer, db.ForeignKey(
        'personas.id', name='fk_awareness_attendees_person', ondelete='RESTRICT'),
        nullable=False, index=True)
    result = db.Column(text_enum(AwarenessResult, 'ck_awareness_attendees_result_enum'))
    method = db.Column(text_enum(AwarenessMethod, 'ck_awareness_attendees_method'))
    reinforcement_action = db.Column(db.Text)


class TipoConfirmacion(enum.Enum):
    """What a person confirms having read (ISO 9001 clauses 5.2 and 7.3)."""

    documento = 'Documento'
    objetivos = 'Objetivos de calidad'


class ConfirmacionLectura(RecordMetadataMixin, db.Model):
    """Dated evidence of reading a specific revision or the quality objectives."""

    __tablename__ = 'confirmaciones_lectura'
    __table_args__ = (
        db.CheckConstraint(
            "(tipo = 'documento' AND document_revision_id IS NOT NULL) OR "
            "(tipo = 'objetivos' AND document_revision_id IS NULL)",
            name='ck_confirmaciones_lectura_objeto',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey('personas.id', name='fk_confirmaciones_lectura_persona_id_personas',
                      ondelete='RESTRICT'),
        nullable=False, index=True,
    )
    fecha_confirmacion = db.Column(db.Date, nullable=False)
    tipo = db.Column(text_enum(TipoConfirmacion, 'ck_confirmaciones_lectura_tipo'), nullable=False)
    document_revision_id = db.Column(
        db.Integer,
        db.ForeignKey('document_revisions.id',
                      name='fk_confirmaciones_lectura_document_revision_id', ondelete='RESTRICT'),
        nullable=True, index=True,
    )
    notas = db.Column(db.Text)
    annulment = db.relationship('ReadConfirmationAnnulment', uselist=False, lazy='selectin')


class ReadConfirmationAnnulment(RecordMetadataMixin, db.Model):
    """Immutable administrator decision; the original reading stays unchanged."""

    __tablename__ = 'read_confirmation_annulments'
    __table_args__ = (
        db.CheckConstraint('length(trim(reason)) > 0', name='ck_read_confirmation_annulment_reason'),
    )
    id = db.Column(db.Integer, primary_key=True)
    confirmation_id = db.Column(db.Integer, db.ForeignKey('confirmaciones_lectura.id',
        name='fk_read_confirmation_annulments_confirmation', ondelete='RESTRICT', onupdate='RESTRICT'),
        nullable=False, unique=True)
    reason = db.Column(db.Text, nullable=False)


class OrigenCambio(enum.Enum):
    """What gives rise to a change to the QMS (ISO 9001 clause 6.3, decision CP1).

    Every origin but ``otro`` may name the record behind the change
    (``CHANGE_LINKS``).
    """

    revision_direccion = 'Revisión por la dirección'
    no_conformidad = 'No conformidad'
    auditoria = 'Auditoría'
    riesgo = 'Riesgo'
    oportunidad = 'Oportunidad'
    cuestion_contexto = 'Cuestión del contexto'
    otro = 'Otro'


class EstadoCambio(enum.Enum):
    """Where a change to the QMS stands (decision CP2 of ``change-planning``).

    Only the service moves it: ``propuesto`` -> ``aprobado`` -> ``implantado``
    -> ``eficacia_revisada``, and ``cancelado`` from ``propuesto`` or ``aprobado``.
    """

    propuesto = 'Propuesto'
    aprobado = 'Aprobado'
    implantado = 'Implantado'
    eficacia_revisada = 'Eficacia revisada'
    cancelado = 'Cancelado'


class EficaciaCambio(enum.Enum):
    """Result of reviewing an implemented change's effectiveness (decision CP2)."""

    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'


class EstadoTareaCambio(enum.Enum):
    """Where a task that carries out a change stands (decision CP4)."""

    pendiente = 'Pendiente'
    en_curso = 'En curso'
    completada = 'Completada'
    cancelada = 'Cancelada'


# CP1: the record behind a change, by column: the origin that allows it and its
# target. Each link is optional, ``ON DELETE RESTRICT`` and refused with any
# other origin (CHECK ``ck_cambios_sgc_<column without _id>``).
CHANGE_LINKS: dict[str, tuple[OrigenCambio, str]] = {
    'accion_revision_id': (OrigenCambio.revision_direccion, 'acciones_revision.id'),
    'no_conformidad_id': (OrigenCambio.no_conformidad, 'no_conformidades.id'),
    'auditoria_id': (OrigenCambio.auditoria, 'auditorias.id'),
    'riesgo_id': (OrigenCambio.riesgo, 'riesgos.id'),
    'oportunidad_id': (OrigenCambio.oportunidad, 'oportunidades.id'),
    'cuestion_id': (OrigenCambio.cuestion_contexto, 'cuestiones_contexto.id'),
}

# The CHECKs of a change's lifecycle (CP2). Every branch says IS NULL or IS NOT
# NULL: a CHECK whose expression is NULL passes. An approval (person and date
# together) is absent while proposed and present once approved, implemented or
# reviewed; a cancelled change may have been cancelled before or after it.
_CHANGE_APPROVAL = (
    "(aprobado_por_id IS NULL AND fecha_aprobacion IS NULL "
    "AND estado IN ('propuesto', 'cancelado')) OR "
    "(aprobado_por_id IS NOT NULL AND fecha_aprobacion IS NOT NULL AND estado <> 'propuesto')"
)
_CHANGE_IMPLEMENTATION = (
    "(fecha_implantacion IS NOT NULL AND estado IN ('implantado', 'eficacia_revisada')) OR "
    "(fecha_implantacion IS NULL AND estado NOT IN ('implantado', 'eficacia_revisada'))"
)
_CHANGE_EFFECTIVENESS = (
    "(eficacia IS NOT NULL AND fecha_eficacia IS NOT NULL AND revisor_eficacia_id IS NOT NULL "
    "AND estado = 'eficacia_revisada') OR "
    "(eficacia IS NULL AND fecha_eficacia IS NULL AND revisor_eficacia_id IS NULL "
    "AND estado <> 'eficacia_revisada')"
)
_INEFFECTIVE_EXPLAINED = (
    "eficacia IS NULL OR eficacia = 'eficaz' OR comentario_eficacia IS NOT NULL"
)
_INDEPENDENT_REVIEWER = (
    "revisor_eficacia_id IS NULL OR revisor_eficacia_id <> responsable_id"
)
_CHANGE_CANCELLATION = (
    "(motivo_cancelacion IS NOT NULL AND fecha_cancelacion IS NOT NULL "
    "AND estado = 'cancelado') OR "
    "(motivo_cancelacion IS NULL AND fecha_cancelacion IS NULL AND estado <> 'cancelado')"
)


def _change_links() -> tuple:
    """Foreign key, index and origin CHECK of each link in ``CHANGE_LINKS``."""
    table = 'cambios_sgc'
    constraints: list = []
    for column, (origin, target) in CHANGE_LINKS.items():
        constraints += [
            db.ForeignKeyConstraint(
                [column], [target],
                name=f"fk_{table}_{column}_{target.split('.')[0]}", ondelete='RESTRICT',
            ),
            db.Index(f'ix_{table}_{column}', column),
            db.CheckConstraint(f"{column} IS NULL OR origen = '{origin.name}'",
                               name=f'ck_{table}_{column.removesuffix("_id")}'),
        ]
    return tuple(constraints)


class OrigenMejora(enum.Enum):
    """Origin of an improvement (ISO 9001:2026 clause 10.1)."""

    no_conformidad = 'No conformidad'
    auditoria = 'Auditoría'
    revision_direccion = 'Revisión por la dirección'
    oportunidad = 'Oportunidad'
    objetivo = 'Objetivo de calidad'
    otro = 'Otro'


class EstadoMejora(enum.Enum):
    """Lifecycle controlled exclusively by the improvements service."""

    propuesta = 'Propuesta'
    aprobada = 'Aprobada'
    implantada = 'Implantada'
    eficacia_revisada = 'Eficacia revisada'
    cancelada = 'Cancelada'


class EficaciaMejora(enum.Enum):
    eficaz = 'Eficaz'
    no_eficaz = 'No eficaz'


MEJORA_LINKS: dict[str, tuple[OrigenMejora, str]] = {
    'no_conformidad_id': (OrigenMejora.no_conformidad, 'no_conformidades.id'),
    'hallazgo_id': (OrigenMejora.auditoria, 'hallazgos_auditoria.id'),
    'accion_revision_id': (OrigenMejora.revision_direccion, 'acciones_revision.id'),
    'oportunidad_id': (OrigenMejora.oportunidad, 'oportunidades.id'),
    'objetivo_id': (OrigenMejora.objetivo, 'objetivos_calidad.id'),
}

_MEJORA_APPROVAL = (
    "(aprobado_por_id IS NULL AND fecha_aprobacion IS NULL "
    "AND estado IN ('propuesta', 'cancelada')) OR "
    "(aprobado_por_id IS NOT NULL AND fecha_aprobacion IS NOT NULL AND estado <> 'propuesta')"
)
_MEJORA_IMPLEMENTATION = (
    "(fecha_implementacion IS NOT NULL AND estado IN ('implantada', 'eficacia_revisada')) OR "
    "(fecha_implementacion IS NULL AND estado NOT IN ('implantada', 'eficacia_revisada'))"
)
_MEJORA_EFFECTIVENESS = (
    "(eficacia IS NOT NULL AND fecha_eficacia IS NOT NULL AND revisor_eficacia_id IS NOT NULL "
    "AND estado = 'eficacia_revisada') OR "
    "(eficacia IS NULL AND fecha_eficacia IS NULL AND revisor_eficacia_id IS NULL "
    "AND estado <> 'eficacia_revisada')"
)
_MEJORA_INEFFECTIVE_EXPLAINED = (
    "eficacia IS NULL OR eficacia = 'eficaz' OR comentario_eficacia IS NOT NULL"
)
_MEJORA_INDEPENDENT_REVIEWER = (
    "revisor_eficacia_id IS NULL OR revisor_eficacia_id <> responsable_id"
)
_MEJORA_CANCELLATION = (
    "(motivo_cancelacion IS NOT NULL AND fecha_cancelacion IS NOT NULL "
    "AND estado = 'cancelada') OR "
    "(motivo_cancelacion IS NULL AND fecha_cancelacion IS NULL AND estado <> 'cancelada')"
)


def _mejora_links() -> tuple:
    """Foreign key, index and origin CHECK of every optional origin link."""
    table = 'mejoras'
    constraints: list = []
    for column, (origin, target) in MEJORA_LINKS.items():
        constraints += [
            db.ForeignKeyConstraint(
                [column], [target],
                name=f"fk_{table}_{column}_{target.split('.')[0]}", ondelete='RESTRICT',
            ),
            db.Index(f'ix_{table}_{column}', column),
            db.CheckConstraint(f"{column} IS NULL OR origen = '{origin.name}'",
                               name=f'ck_{table}_{column.removesuffix("_id")}'),
        ]
    return tuple(constraints)


class Mejora(RecordMetadataMixin, db.Model):
    """An improvement, its origin and evidence of treatment (ISO 9001:2026 10.1)."""

    __tablename__ = 'mejoras'
    __table_args__ = (
        *_mejora_links(),
        db.CheckConstraint(_MEJORA_APPROVAL, name='ck_mejoras_aprobacion'),
        db.CheckConstraint(_MEJORA_IMPLEMENTATION, name='ck_mejoras_implantacion'),
        db.CheckConstraint(_MEJORA_EFFECTIVENESS, name='ck_mejoras_revision_eficacia'),
        db.CheckConstraint(_MEJORA_INEFFECTIVE_EXPLAINED, name='ck_mejoras_comentario_eficacia'),
        db.CheckConstraint(_MEJORA_INDEPENDENT_REVIEWER, name='ck_mejoras_revisor_eficacia'),
        db.CheckConstraint(_MEJORA_CANCELLATION, name='ck_mejoras_cancelacion'),
    )

    id_mejora = db.Column(db.Integer, primary_key=True)
    descripcion = db.Column(db.Text, nullable=False)
    responsable_id = person_link('mejoras', 'responsable_id')
    origen = db.Column(text_enum(OrigenMejora, 'ck_mejoras_origen'), nullable=False,
                       default=OrigenMejora.otro, server_default='otro')
    no_conformidad_id = db.Column(db.Integer)
    hallazgo_id = db.Column(db.Integer)
    accion_revision_id = db.Column(db.Integer)
    oportunidad_id = db.Column(db.Integer)
    objetivo_id = db.Column(db.Integer)
    fecha_identificacion = db.Column(db.Date, nullable=False)
    beneficio = db.Column(db.Text)
    estado = db.Column(text_enum(EstadoMejora, 'ck_mejoras_estado'), nullable=False,
                       default=EstadoMejora.propuesta, server_default='propuesta')
    fecha_implementacion = db.Column(db.Date)
    aprobado_por_id = person_link('mejoras', 'aprobado_por_id')
    fecha_aprobacion = db.Column(db.Date)
    eficacia = db.Column(text_enum(EficaciaMejora, 'ck_mejoras_eficacia'))
    fecha_eficacia = db.Column(db.Date)
    revisor_eficacia_id = person_link('mejoras', 'revisor_eficacia_id')
    comentario_eficacia = db.Column(db.Text)
    motivo_cancelacion = db.Column(db.Text)
    fecha_cancelacion = db.Column(db.Date)


# The processes and documents a change affects (decision CP1); plain tables,
# not audited themselves: their changes are recorded on the change's own rows
# (``proceso_ids``, ``documento_ids``). Both keys are ``ON DELETE RESTRICT``: a
# change keeps the processes and documents it cites (documents are never
# deleted anyway), and its links go before it does.
cambio_procesos = db.Table(
    'cambio_procesos',
    db.Column('cambio_id', db.Integer, nullable=False),
    db.Column('proceso_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('cambio_id', 'proceso_id', name='pk_cambio_procesos'),
    db.ForeignKeyConstraint(
        ['cambio_id'], ['cambios_sgc.id'],
        name='fk_cambio_procesos_cambio_id_cambios_sgc', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['proceso_id'], ['procesos_operacion.id_proceso'],
        name='fk_cambio_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT',
    ),
    db.Index('ix_cambio_procesos_proceso_id', 'proceso_id'),
)

# ``revision_id`` is the revision of the document that implements the change (decision D14 of
# ``quality-hardening``): optional, set once the change is implemented, and a revision of that
# document (the service checks it). ``ON DELETE RESTRICT`` like the other keys.
cambio_documentos = db.Table(
    'cambio_documentos',
    db.Column('cambio_id', db.Integer, nullable=False),
    db.Column('documento_id', db.Integer, nullable=False),
    db.Column('revision_id', db.Integer, nullable=True),
    db.PrimaryKeyConstraint('cambio_id', 'documento_id', name='pk_cambio_documentos'),
    db.ForeignKeyConstraint(
        ['cambio_id'], ['cambios_sgc.id'],
        name='fk_cambio_documentos_cambio_id_cambios_sgc', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['documento_id'], ['documents.id'],
        name='fk_cambio_documentos_documento_id_documents', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['revision_id'], ['document_revisions.id'],
        name='fk_cambio_documentos_revision_id_document_revisions', ondelete='RESTRICT',
    ),
    db.Index('ix_cambio_documentos_documento_id', 'documento_id'),
    db.Index('ix_cambio_documentos_revision_id', 'revision_id'),
)


# The roles a change affects (5.3); like the two tables above, ``ON DELETE
# RESTRICT`` on both keys, so a role a change cites cannot be deleted.
cambio_roles = db.Table(
    'cambio_roles',
    db.Column('cambio_id', db.Integer, nullable=False),
    db.Column('rol_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('cambio_id', 'rol_id', name='pk_cambio_roles'),
    db.ForeignKeyConstraint(
        ['cambio_id'], ['cambios_sgc.id'],
        name='fk_cambio_roles_cambio_id_cambios_sgc', ondelete='RESTRICT',
    ),
    db.ForeignKeyConstraint(
        ['rol_id'], ['roles_responsabilidades.id_rol'],
        name='fk_cambio_roles_rol_id_roles_responsabilidades', ondelete='RESTRICT',
    ),
    db.Index('ix_cambio_roles_rol_id', 'rol_id'),
)


class CambioSGC(RecordMetadataMixin, db.Model):
    """A planned change to the QMS (ISO 9001 clause 6.3, decisions CP1-CP4 of ``change-planning``).

    Its origin, and optionally the record behind it (``CHANGE_LINKS``); the
    purpose (``proposito``) and the considerations of 6.3: potential
    consequences (a), integrity of the QMS (b), resources (c) and
    responsibilities and authorities (d), which the service requires to approve
    it; how it is communicated; an owner, the proposal and planned dates, the
    processes, documents and roles it affects and the tasks that carry it out. Each
    stage of its lifecycle (approval, implementation, effectiveness review,
    cancellation) has columns that only the states carrying them hold (CHECK
    constraints); the effectiveness reviewer is never the owner. People and
    records it cites cannot be deleted.
    """

    __tablename__ = 'cambios_sgc'
    __table_args__ = (
        *_change_links(),
        db.CheckConstraint(_CHANGE_APPROVAL, name='ck_cambios_sgc_aprobacion'),
        db.CheckConstraint(_CHANGE_IMPLEMENTATION, name='ck_cambios_sgc_implantacion'),
        db.CheckConstraint(_CHANGE_EFFECTIVENESS, name='ck_cambios_sgc_revision_eficacia'),
        db.CheckConstraint(_INEFFECTIVE_EXPLAINED, name='ck_cambios_sgc_comentario_eficacia'),
        db.CheckConstraint(_INDEPENDENT_REVIEWER, name='ck_cambios_sgc_revisor_eficacia'),
        db.CheckConstraint(_CHANGE_CANCELLATION, name='ck_cambios_sgc_cancelacion'),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_cambios_sgc_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['aprobado_por_id'], ['personas.id'],
            name='fk_cambios_sgc_aprobado_por_id_personas', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['revisor_eficacia_id'], ['personas.id'],
            name='fk_cambios_sgc_revisor_eficacia_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_cambios_sgc_responsable_id', 'responsable_id'),
        db.Index('ix_cambios_sgc_aprobado_por_id', 'aprobado_por_id'),
        db.Index('ix_cambios_sgc_revisor_eficacia_id', 'revisor_eficacia_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    origen = db.Column(text_enum(OrigenCambio, 'ck_cambios_sgc_origen'), nullable=False)
    accion_revision_id = db.Column(db.Integer, nullable=True)
    no_conformidad_id = db.Column(db.Integer, nullable=True)
    auditoria_id = db.Column(db.Integer, nullable=True)
    riesgo_id = db.Column(db.Integer, nullable=True)
    oportunidad_id = db.Column(db.Integer, nullable=True)
    cuestion_id = db.Column(db.Integer, nullable=True)
    proposito = db.Column(db.Text, nullable=False)  # 6.3 a: the purpose
    consecuencias = db.Column(db.Text)  # 6.3 a: its potential consequences
    integridad = db.Column(db.Text)  # 6.3 b: the integrity of the QMS
    recursos = db.Column(db.Text)  # 6.3 c: the resources available
    responsabilidades = db.Column(db.Text)  # 6.3 d: responsibilities and authorities
    comunicacion = db.Column(db.Text)  # to whom and how it is communicated
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_propuesta = db.Column(db.Date, nullable=False)
    fecha_prevista = db.Column(db.Date)  # the planned implementation
    estado = db.Column(
        text_enum(EstadoCambio, 'ck_cambios_sgc_estado'),
        nullable=False,
        default=EstadoCambio.propuesto,
        server_default=EstadoCambio.propuesto.name,
    )
    aprobado_por_id = db.Column(db.Integer, nullable=True)
    fecha_aprobacion = db.Column(db.Date)
    fecha_implantacion = db.Column(db.Date)
    eficacia = db.Column(text_enum(EficaciaCambio, 'ck_cambios_sgc_eficacia'))
    fecha_eficacia = db.Column(db.Date)
    revisor_eficacia_id = db.Column(db.Integer, nullable=True)
    comentario_eficacia = db.Column(db.Text)  # required when ``no_eficaz``
    motivo_cancelacion = db.Column(db.Text)
    fecha_cancelacion = db.Column(db.Date)

    # One-way on purpose, like ``Proveedor.procesos``: a back-reference would mark
    # the cited records as changed (and unaudited) whenever a change's links change.
    accion_revision = db.relationship('AccionRevision')
    no_conformidad = db.relationship('NoConformidad')
    auditoria = db.relationship('Auditoria')
    riesgo = db.relationship('Riesgo')
    oportunidad = db.relationship('Oportunidad')
    cuestion = db.relationship('CuestionContexto')
    responsable = db.relationship('Person', foreign_keys='CambioSGC.responsable_id')
    aprobado_por = db.relationship('Person', foreign_keys='CambioSGC.aprobado_por_id')
    revisor_eficacia = db.relationship('Person', foreign_keys='CambioSGC.revisor_eficacia_id')
    procesos = db.relationship(
        'ProcesoOperacion',
        secondary=cambio_procesos,
        order_by='ProcesoOperacion.proceso',
        lazy='selectin',
    )
    documentos = db.relationship(
        'Document',
        secondary=cambio_documentos,
        order_by='Document.code',
        lazy='selectin',
    )
    roles = db.relationship(
        'RolResponsabilidad',
        secondary=cambio_roles,
        order_by='RolResponsabilidad.rol',
        lazy='selectin',
    )
    # Read-only in practice: tasks are written on their own rows (``cambio_id``),
    # so the change is not marked as changed. ``passive_deletes='all'`` leaves the
    # foreign key to refuse deleting a change that still has tasks.
    tareas = db.relationship(
        'TareaCambio',
        order_by=lambda: (TareaCambio.fecha_limite, TareaCambio.id),
        lazy='selectin',
        passive_deletes='all',
    )

    @property
    def proceso_ids(self) -> list[int]:
        """Ids of the affected processes, ascending."""
        return sorted(process.id_proceso for process in self.procesos)

    @property
    def documento_ids(self) -> list[int]:
        """Ids of the affected documents, ascending."""
        return sorted(document.id for document in self.documentos)

    @property
    def rol_ids(self) -> list[int]:
        """Ids of the affected roles, ascending."""
        return sorted(role.id_rol for role in self.roles)

    def __repr__(self):
        return f'<CambioSGC {self.id} {self.titulo}>'


class HistorialFechaPrevista(RecordMetadataMixin, db.Model):
    """One change of the planned implementation date of a QMS change (6.3, decision D14).

    Written by ``services.qms_changes`` whenever ``fecha_prevista`` changes after the change was
    proposed, with the day, the acting person (when the user is linked to one; ``autor`` is the
    actor's label anyway), the previous and the new value and the reason (required once the
    change is approved). Never changed; it goes only with its change, which is deleted only
    while proposed.
    """

    __tablename__ = 'historial_fecha_prevista'
    __table_args__ = (
        db.ForeignKeyConstraint(
            ['cambio_id'], ['cambios_sgc.id'],
            name='fk_historial_fecha_prevista_cambio_id_cambios_sgc', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_historial_fecha_prevista_persona_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_historial_fecha_prevista_cambio_id', 'cambio_id'),
        db.Index('ix_historial_fecha_prevista_persona_id', 'persona_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    cambio_id = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    persona_id = db.Column(db.Integer, nullable=True)
    autor = db.Column(db.String(150), nullable=False)
    fecha_anterior = db.Column(db.Date)
    fecha_nueva = db.Column(db.Date)
    motivo = db.Column(db.Text)

    def __repr__(self):
        return f'<HistorialFechaPrevista {self.cambio_id} {self.fecha}>'


@event.listens_for(HistorialFechaPrevista, 'before_update')
@event.listens_for(HistorialFechaPrevista, 'before_delete')
def _planned_date_history_is_immutable(mapper, connection, target):
    raise ValueError('El historial de la fecha prevista no se modifica ni se elimina.')


class TareaCambio(RecordMetadataMixin, db.Model):
    """A task that carries out a change to the QMS (decision CP4 of ``change-planning``).

    An owner, a deadline and its follow-up; a completed task records when, and
    only a completed one (CHECK). It never moves to another change, and a change
    with tasks cannot be deleted before them.
    """

    __tablename__ = 'tareas_cambio'
    __table_args__ = (
        db.CheckConstraint(_ACTION_COMPLETION, name='ck_tareas_cambio_completada'),
        db.ForeignKeyConstraint(
            ['cambio_id'], ['cambios_sgc.id'],
            name='fk_tareas_cambio_cambio_id_cambios_sgc', ondelete='RESTRICT',
        ),
        db.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name='fk_tareas_cambio_responsable_id_personas', ondelete='RESTRICT',
        ),
        db.Index('ix_tareas_cambio_cambio_id', 'cambio_id'),
        db.Index('ix_tareas_cambio_responsable_id', 'responsable_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    cambio_id = db.Column(db.Integer, nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    responsable_id = db.Column(db.Integer, nullable=False)
    fecha_limite = db.Column(db.Date, nullable=False)
    estado = db.Column(
        text_enum(EstadoTareaCambio, 'ck_tareas_cambio_estado'),
        nullable=False,
        default=EstadoTareaCambio.pendiente,
        server_default=EstadoTareaCambio.pendiente.name,
    )
    fecha_completada = db.Column(db.Date)
    resultado = db.Column(db.Text)

    def __repr__(self):
        return f'<TareaCambio {self.id} {self.estado.name if self.estado else None}>'


class DesignState(enum.Enum):
    """Design lifecycle; completion requires an independent administrator."""

    borrador = 'borrador'
    planificado = 'planificado'
    en_curso = 'en curso'
    completado = 'completado'
    cancelado = 'cancelado'


design_processes = db.Table(
    'design_processes',
    db.Column('project_id', db.Integer, nullable=False),
    db.Column('process_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('project_id', 'process_id', name='pk_design_processes'),
    db.ForeignKeyConstraint(
        ['project_id'], ['design_projects.id'], name='fk_design_processes_project_id',
        ondelete='RESTRICT', onupdate='RESTRICT'),
    db.ForeignKeyConstraint(
        ['process_id'], ['procesos_operacion.id_proceso'],
        name='fk_design_processes_process_id', ondelete='RESTRICT', onupdate='RESTRICT'),
    db.Index('ix_design_processes_process_id', 'process_id'),
)

# The interested parties (4.2) that take part in a design project (8.3.2). ``ON DELETE
# RESTRICT`` on the party key: a party that a project cites cannot be deleted.
design_stakeholders = db.Table(
    'design_stakeholders',
    db.Column('project_id', db.Integer, nullable=False),
    db.Column('stakeholder_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('project_id', 'stakeholder_id', name='pk_design_stakeholders'),
    db.ForeignKeyConstraint(
        ['project_id'], ['design_projects.id'], name='fk_design_stakeholders_project_id',
        ondelete='RESTRICT', onupdate='RESTRICT'),
    db.ForeignKeyConstraint(
        ['stakeholder_id'], ['partes_interesadas.id_interesado'],
        name='fk_design_stakeholders_stakeholder_id', ondelete='RESTRICT', onupdate='RESTRICT'),
    db.Index('ix_design_stakeholders_stakeholder_id', 'stakeholder_id'),
)


class DesignProject(RecordMetadataMixin, db.Model):
    """A product/service design project (8.3), separate from QMS changes."""

    __tablename__ = 'design_projects'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_design_projects'),
        db.CheckConstraint('length(trim(title)) > 0', name='ck_design_projects_title'),
        db.CheckConstraint('length(trim(description)) > 0',
                           name='ck_design_projects_description'),
        db.CheckConstraint('planned_end >= planned_start', name='ck_design_projects_dates'),
        db.CheckConstraint(
            "state != 'cancelado' OR (cancellation_reason IS NOT NULL AND "
            "length(trim(cancellation_reason)) > 0)", name='ck_design_projects_cancelled'),
        db.ForeignKeyConstraint(['owner_id'], ['personas.id'],
                                name='fk_design_projects_owner_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(['customer_id'], ['clientes.id'],
                                name='fk_design_projects_customer_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        *(db.Index(f'ix_design_projects_{column}', column) for column in (
            'owner_id', 'customer_id', 'state', 'created_by_id', 'updated_by_id')),
    )

    id = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    owner_id = db.Column(db.Integer, nullable=False)
    customer_id = db.Column(db.Integer)
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    state = db.Column(text_enum(DesignState, 'ck_design_projects_state'), nullable=False,
                      default=DesignState.borrador, server_default='borrador')
    cancellation_reason = db.Column(db.Text)
    stakeholder_participation = db.Column(db.Text)  # how the cited parties take part (8.3.2)
    completed_at = db.Column(db.Date)
    completed_by_id = db.Column(db.Integer, db.ForeignKey(
        'personas.id', name='fk_design_projects_completed_by_id',
        ondelete='RESTRICT', onupdate='RESTRICT'), index=True)
    completed_by = db.relationship('Person', foreign_keys=[completed_by_id])
    owner = db.relationship('Person', foreign_keys=[owner_id])
    customer = db.relationship('Cliente')
    processes = db.relationship('ProcesoOperacion', secondary=design_processes,
                                order_by='ProcesoOperacion.id_proceso', lazy='selectin')
    stakeholders = db.relationship('ParteInteresada', secondary=design_stakeholders,
                                   order_by='ParteInteresada.id_interesado', lazy='selectin')
    stages = db.relationship('DesignStage', order_by='DesignStage.position',
                             passive_deletes='all')

    @property
    def process_ids(self) -> list[int]:
        """Stable, ascending process ids for forms, MCP and audit snapshots."""
        return sorted(process.id_proceso for process in self.processes)

    @property
    def stakeholder_ids(self) -> list[int]:
        """Stable, ascending ids of the cited interested parties."""
        return sorted(party.id_interesado for party in self.stakeholders)


class DesignStage(RecordMetadataMixin, db.Model):
    """One freely named, ordered stage; done stages are retained as evidence."""

    __tablename__ = 'design_stages'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_design_stages'),
        db.UniqueConstraint('project_id', 'position', name='uq_design_stages_position'),
        db.CheckConstraint('position > 0', name='ck_design_stages_position'),
        db.CheckConstraint('length(trim(name)) > 0', name='ck_design_stages_name'),
        db.CheckConstraint(
            '(done AND done_date IS NOT NULL) OR (NOT done AND done_date IS NULL)',
            name='ck_design_stages_done'),
        db.ForeignKeyConstraint(['project_id'], ['design_projects.id'],
                                name='fk_design_stages_project_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(['owner_id'], ['personas.id'],
                                name='fk_design_stages_owner_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        *(db.Index(f'ix_design_stages_{column}', column) for column in (
            'project_id', 'owner_id', 'created_by_id', 'updated_by_id')),
    )

    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    position = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    owner_id = db.Column(db.Integer, nullable=False)
    planned_date = db.Column(db.Date)
    done = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    done_date = db.Column(db.Date)
    owner = db.relationship('Person')


class DesignInputType(enum.Enum):
    """Closed classifications of design inputs (8.3.3)."""

    functional_performance = 'funcional o de desempeño'
    legal_regulatory = 'legal o reglamentario'
    prior_knowledge = 'conocimiento previo'
    failure_consequences = 'consecuencias de fallo'
    other = 'otro'


class DesignOutputType(enum.Enum):
    """Closed classifications of design outputs (8.3.5)."""

    specification = 'especificación'
    drawing = 'plano o dibujo'
    procedure_instruction = 'procedimiento o instrucción'
    prototype_sample = 'prototipo o muestra'
    software = 'software'
    intended_use_information = 'información para el uso previsto'
    other = 'otro'


def _design_io_constraints(table: str) -> tuple:
    """Named keys, nonblank text and indexed restrictive citations for DD2."""
    return (
        db.PrimaryKeyConstraint('id', name=f'pk_{table}'),
        db.CheckConstraint('length(trim(text)) > 0', name=f'ck_{table}_text'),
        db.ForeignKeyConstraint(['project_id'], ['design_projects.id'],
                                name=f'fk_{table}_project_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(['revision_id'], ['document_revisions.id'],
                                name=f'fk_{table}_revision_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        *(db.Index(f'ix_{table}_{column}', column) for column in (
            'project_id', 'revision_id', 'created_by_id', 'updated_by_id')),
    )


class DesignInput(RecordMetadataMixin, db.Model):
    """One typed input, optionally citing an exact controlled revision."""

    __tablename__ = 'design_inputs'
    __table_args__ = _design_io_constraints('design_inputs')

    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(text_enum(DesignInputType, 'ck_design_inputs_kind', length=30),
                     nullable=False)
    text = db.Column(db.Text, nullable=False)
    revision_id = db.Column(db.Integer)


class DesignOutput(RecordMetadataMixin, db.Model):
    """One output version's content; DD4 metadata is stored separately, one-to-one."""

    __tablename__ = 'design_outputs'
    __table_args__ = (
        *_design_io_constraints('design_outputs'),
        db.CheckConstraint('length(trim(acceptance_criteria)) > 0',
                           name='ck_design_outputs_acceptance_criteria'),
    )

    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(text_enum(DesignOutputType, 'ck_design_outputs_kind', length=30),
                     nullable=False)
    text = db.Column(db.Text, nullable=False)
    acceptance_criteria = db.Column(db.Text, nullable=False)
    revision_id = db.Column(db.Integer)
    version_record = db.relationship(
        'DesignOutputVersion', foreign_keys='DesignOutputVersion.output_id',
        uselist=False, passive_deletes='all')

    @property
    def version(self) -> int:
        """Version number within the original output's lineage."""
        return self.version_record.version

    @property
    def lineage_id(self) -> int:
        """Original output id, shared by all versions."""
        return self.version_record.lineage_id

    @property
    def approval_state(self) -> 'DesignApprovalState':
        """Draft or approved; historical approved versions stay approved."""
        return self.version_record.state

    @property
    def approved_at(self) -> date | None:
        """Approval date, supplied by the web adapter."""
        return self.version_record.approved_at

    @property
    def approved_by_id(self) -> int | None:
        """Person who approved this exact version."""
        return self.version_record.approved_by_id


class DesignApprovalState(enum.Enum):
    """Output version approval states, stored by English name."""

    draft = 'borrador'
    approved = 'aprobada'


class DesignChangeState(enum.Enum):
    """Proposed changes acquire an immutable authorization or rejection."""

    proposed = 'propuesto'
    authorized = 'autorizado'
    rejected = 'rechazado'


design_change_outputs = db.Table(
    'design_change_outputs',
    db.Column('change_id', db.Integer, nullable=False),
    db.Column('output_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('change_id', 'output_id', name='pk_design_change_outputs'),
    db.ForeignKeyConstraint(['change_id'], ['design_changes.id'],
                            name='fk_design_change_outputs_change_id',
                            ondelete='RESTRICT', onupdate='RESTRICT'),
    db.ForeignKeyConstraint(['output_id'], ['design_outputs.id'],
                            name='fk_design_change_outputs_output_id',
                            ondelete='RESTRICT', onupdate='RESTRICT'),
    db.Index('ix_design_change_outputs_output_id', 'output_id'),
)


class DesignChange(RecordMetadataMixin, db.Model):
    """An auditable design change; decided records and their links are immutable."""

    __tablename__ = 'design_changes'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_design_changes'),
        *(db.CheckConstraint(f'length(trim({column})) > 0',
                             name=f'ck_design_changes_{column}')
          for column in ('reason', 'impact', 'actions')),
        db.CheckConstraint(
            "(state = 'authorized' AND authorized_by_id IS NOT NULL AND "
            "authorized_at IS NOT NULL AND review IS NOT NULL AND "
            "length(trim(review)) > 0) OR (state != 'authorized' AND "
            "authorized_by_id IS NULL AND authorized_at IS NULL)",
            name='ck_design_changes_authorization'),
        db.CheckConstraint(
            "(state = 'rejected' AND rejection_reason IS NOT NULL AND "
            "length(trim(rejection_reason)) > 0) OR "
            "(state != 'rejected' AND rejection_reason IS NULL)",
            name='ck_design_changes_rejection'),
        *(db.ForeignKeyConstraint([column], [target],
                                  name=f'fk_design_changes_{column}',
                                  ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in (('project_id', 'design_projects.id'),
                                 ('authorized_by_id', 'personas.id'))),
        *(db.Index(f'ix_design_changes_{column}', column) for column in (
            'project_id', 'authorized_by_id', 'created_by_id', 'updated_by_id')),
    )
    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    impact = db.Column(db.Text, nullable=False)
    review = db.Column(db.Text)
    actions = db.Column(db.Text, nullable=False)
    state = db.Column(text_enum(DesignChangeState, 'ck_design_changes_state'),
                      nullable=False, default=DesignChangeState.proposed,
                      server_default='proposed')
    rejection_reason = db.Column(db.Text)
    authorized_by_id = db.Column(db.Integer)
    authorized_at = db.Column(db.Date)
    authorized_by = db.relationship('Person', foreign_keys=[authorized_by_id])
    outputs = db.relationship('DesignOutput', secondary=design_change_outputs,
                              order_by='DesignOutput.id', lazy='selectin')

    @property
    def output_ids(self) -> list[int]:
        """Stable affected-version identifiers for forms, MCP and audit."""
        return sorted(row.id for row in self.outputs)


class DesignOutputVersion(RecordMetadataMixin, db.Model):
    """Approval/lineage metadata; content stays in DD2 rows, including on downgrade."""

    __tablename__ = 'design_output_versions'
    __table_args__ = (
        db.PrimaryKeyConstraint('output_id', name='pk_design_output_versions'),
        db.UniqueConstraint('lineage_id', 'version',
                            name='uq_design_output_versions_lineage_version'),
        db.UniqueConstraint('change_id', 'lineage_id',
                            name='uq_design_output_versions_change_lineage'),
        db.CheckConstraint('version >= 1', name='ck_design_output_versions_version'),
        db.CheckConstraint(
            '(version = 1 AND output_id = lineage_id AND change_id IS NULL) OR '
            '(version > 1 AND output_id != lineage_id AND change_id IS NOT NULL)',
            name='ck_design_output_versions_origin'),
        db.CheckConstraint(
            "(state = 'approved' AND approved_by_id IS NOT NULL AND "
            "approved_at IS NOT NULL) OR (state = 'draft' AND "
            "approved_by_id IS NULL AND approved_at IS NULL)",
            name='ck_design_output_versions_approval'),
        *(db.ForeignKeyConstraint([column], [target],
                                  name=f'fk_design_output_versions_{column}',
                                  ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in (('output_id', 'design_outputs.id'),
                                 ('lineage_id', 'design_outputs.id'),
                                 ('change_id', 'design_changes.id'),
                                 ('approved_by_id', 'personas.id'))),
        *(db.Index(f'ix_design_output_versions_{column}', column) for column in (
            'lineage_id', 'change_id', 'approved_by_id', 'created_by_id', 'updated_by_id')),
    )
    output_id = db.Column(db.Integer, nullable=False)
    lineage_id = db.Column(db.Integer, nullable=False)
    version = db.Column(db.Integer, nullable=False)
    state = db.Column(text_enum(DesignApprovalState, 'ck_design_output_versions_state'),
                      nullable=False, default=DesignApprovalState.draft,
                      server_default='draft')
    approved_by_id = db.Column(db.Integer)
    approved_at = db.Column(db.Date)
    change_id = db.Column(db.Integer)


class DesignControlKind(enum.Enum):
    """Independent, repeatable design controls (8.3.4), stored by English name."""

    review = 'revisión'
    verification = 'verificación'
    validation = 'validación'


class DesignControlResult(enum.Enum):
    """Both conforming outcomes resolve a plan; nonconforming never does."""

    conforming = 'conforme'
    conforming_with_observations = 'conforme con observaciones'
    nonconforming = 'no conforme'


def _design_control_constraints(table: str) -> tuple:
    """Named restrictive citations and B-tree reverse/attribution indexes."""
    return (
        db.PrimaryKeyConstraint('id', name=f'pk_{table}'),
        *(db.ForeignKeyConstraint([column], [target], name=f'fk_{table}_{column}',
                                  ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in (('project_id', 'design_projects.id'),
                                 ('stage_id', 'design_stages.id'),
                                 ('responsible_id', 'personas.id'))),
        *(db.Index(f'ix_{table}_{column}', column) for column in (
            'project_id', 'stage_id', 'responsible_id', 'created_by_id', 'updated_by_id')),
    )


class DesignPlannedControl(RecordMetadataMixin, db.Model):
    """A planned control; resolution is derived from withdrawal or linked evidence."""

    __tablename__ = 'design_planned_controls'
    __table_args__ = (
        *_design_control_constraints('design_planned_controls'),
        db.CheckConstraint('length(trim(description)) > 0',
                           name='ck_design_planned_controls_description'),
        db.CheckConstraint(
            '(withdrawn AND withdrawal_reason IS NOT NULL AND '
            'length(trim(withdrawal_reason)) > 0) OR '
            '(NOT withdrawn AND withdrawal_reason IS NULL)',
            name='ck_design_planned_controls_withdrawal'),
    )
    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(text_enum(DesignControlKind, 'ck_design_planned_controls_kind'),
                     nullable=False)
    description = db.Column(db.Text, nullable=False)
    stage_id = db.Column(db.Integer)
    responsible_id = db.Column(db.Integer, nullable=False)
    planned_date = db.Column(db.Date)
    withdrawn = db.Column(db.Boolean, nullable=False, default=False,
                          server_default=db.false())
    withdrawal_reason = db.Column(db.Text)
    responsible = db.relationship('Person')
    stage = db.relationship('DesignStage')


class DesignControlRecord(RecordMetadataMixin, db.Model):
    """Append-only evidence, independent of stage completion or output approval."""

    __tablename__ = 'design_control_records'
    __table_args__ = (
        *_design_control_constraints('design_control_records'),
        db.CheckConstraint('length(trim(evidence)) > 0',
                           name='ck_design_control_records_evidence'),
        db.CheckConstraint(
            "result = 'conforming' OR (actions IS NOT NULL AND length(trim(actions)) > 0)",
            name='ck_design_control_records_actions'),
        db.ForeignKeyConstraint(['planned_control_id'], ['design_planned_controls.id'],
                                name='fk_design_control_records_planned_control_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index('ix_design_control_records_planned_control_id', 'planned_control_id'),
        db.Index('ix_design_control_records_history', 'project_id', 'date', 'id'),
    )
    id = db.Column(db.Integer, nullable=False)
    project_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(text_enum(DesignControlKind, 'ck_design_control_records_kind'),
                     nullable=False)
    date = db.Column(db.Date, nullable=False)
    responsible_id = db.Column(db.Integer, nullable=False)
    result = db.Column(text_enum(DesignControlResult, 'ck_design_control_records_result',
                                 length=30), nullable=False)
    evidence = db.Column(db.Text, nullable=False)
    actions = db.Column(db.Text)
    stage_id = db.Column(db.Integer)
    planned_control_id = db.Column(db.Integer)
    responsible = db.relationship('Person')
    stage = db.relationship('DesignStage')
    planned_control = db.relationship('DesignPlannedControl')


class ProductionKind(enum.Enum):
    """Orders cover manufacturing and services without requiring serial numbers."""

    production = 'producción'
    service = 'servicio'


class ProductionState(enum.Enum):
    """Work lifecycle only; finished never grants release authority (8.6)."""

    planned = 'planificada'
    in_progress = 'en curso'
    finished = 'terminada (trabajo terminado, NO es una autorización de entrega)'
    cancelled = 'cancelada'


def _production_association(name: str, target: str) -> db.Table:
    """Restrictive exact citations; association changes belong to the parent audit."""
    return db.Table(
        name, db.Column('order_id', db.Integer, nullable=False),
        db.Column('target_id', db.Integer, nullable=False),
        db.PrimaryKeyConstraint('order_id', 'target_id', name=f'pk_{name}'),
        db.ForeignKeyConstraint(['order_id'], ['production_orders.id'],
                                name=f'fk_{name}_order_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.ForeignKeyConstraint(['target_id'], [target], name=f'fk_{name}_target_id',
                                ondelete='RESTRICT', onupdate='RESTRICT'),
        db.Index(f'ix_{name}_target_id', 'target_id'),
    )


PRODUCTION_ASSOCIATIONS = {
    'revision_ids': _production_association('production_revisions', 'document_revisions.id'),
    'equipment_ids': _production_association('production_equipment', 'equipos_medicion.id'),
    'person_ids': _production_association('production_people', 'personas.id'),
}


class ProductionOrder(RecordMetadataMixin, db.Model):
    """Production/service identification and controlled conditions (8.5.1/8.5.2)."""

    __tablename__ = 'production_orders'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_production_orders'),
        db.UniqueConstraint('code', name='uq_production_orders_code'),
        *(db.CheckConstraint(f'length(trim({column})) > 0',
                             name=f'ck_production_orders_{column}')
          for column in ('code', 'title')),
        db.CheckConstraint('planned_end >= planned_start', name='ck_production_orders_dates'),
        db.CheckConstraint(
            "(state = 'cancelled' AND cancellation_reason IS NOT NULL AND "
            "length(trim(cancellation_reason)) > 0) OR "
            "(state != 'cancelled' AND cancellation_reason IS NULL)",
            name='ck_production_orders_cancellation'),
        *(db.ForeignKeyConstraint([column], [target],
                                  name=f'fk_production_orders_{column}',
                                  ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in (('process_id', 'procesos_operacion.id_proceso'),
                                 ('customer_id', 'clientes.id'), ('owner_id', 'personas.id'),
                                 ('design_output_id', 'design_outputs.id'),
                                 ('customer_order_id', 'customer_orders.id'))),
        *(db.Index(f'ix_production_orders_{column}', column) for column in (
            'process_id', 'customer_id', 'owner_id', 'design_output_id', 'customer_order_id', 'state', 'kind',
            'created_by_id', 'updated_by_id')),
    )
    id = db.Column(db.Integer, nullable=False)
    code = db.Column(db.String(50), nullable=False)
    kind = db.Column(text_enum(ProductionKind, 'ck_production_orders_kind'), nullable=False)
    title = db.Column(db.Text, nullable=False)
    process_id = db.Column(db.Integer, nullable=False)
    customer_id = db.Column(db.Integer)
    design_output_id = db.Column(db.Integer)
    customer_order_id = db.Column(db.Integer, nullable=True)
    customer_order = db.relationship('CustomerOrder')
    lot = db.Column(db.Text)
    owner_id = db.Column(db.Integer)
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    state = db.Column(text_enum(ProductionState, 'ck_production_orders_state'),
                      nullable=False, default=ProductionState.planned, server_default='planned')
    cancellation_reason = db.Column(db.Text)
    process = db.relationship('ProcesoOperacion')
    customer = db.relationship('Cliente')
    owner = db.relationship('Person', foreign_keys=[owner_id])
    design_output = db.relationship('DesignOutput')
    revisions = db.relationship('DocumentRevision', secondary=PRODUCTION_ASSOCIATIONS['revision_ids'],
                               order_by='DocumentRevision.id', lazy='selectin')
    equipment = db.relationship('EquipoMedicion', secondary=PRODUCTION_ASSOCIATIONS['equipment_ids'],
                               order_by='EquipoMedicion.id', lazy='selectin')
    people = db.relationship('Person', secondary=PRODUCTION_ASSOCIATIONS['person_ids'],
                            order_by='Person.id', lazy='selectin')

    @property
    def revision_ids(self) -> list[int]:
        """Exact revision ids in stable order for audit, forms and MCP."""
        return sorted(row.id for row in self.revisions)

    @property
    def equipment_ids(self) -> list[int]:
        """Equipment citations, including equipment no longer suitable."""
        return sorted(row.id for row in self.equipment)

    @property
    def person_ids(self) -> list[int]:
        """Assigned people, retaining historical inactive citations."""
        return sorted(row.id for row in self.people)


class ProductionControlKind(enum.Enum):
    """Monitoring at the stages chosen by the organization (8.5.1)."""

    inspection = 'inspección/control'
    measurement = 'medición'
    conditions = 'verificación de condiciones'
    other = 'otra'


class PreservationAspect(enum.Enum):
    """Preservation includes contamination control within handling/protection."""

    identification = 'identificación'
    handling = 'manipulación'
    packaging = 'embalaje'
    storage = 'almacenamiento'
    transport = 'transporte'
    protection = 'protección'
    other = 'otro'


class ProductionResult(enum.Enum):
    """Evidence outcomes, not release decisions."""

    conforming = 'conforme'
    nonconforming = 'no conforme'


def _production_record_constraints(table: str, *, control: bool = False) -> tuple:
    """Restrictive citations and B-tree FK/history indexes for both registers."""
    references = (('order_id', 'production_orders.id'), ('responsible_id', 'personas.id'),
                  ('nonconformity_id', 'no_conformidades.id'))
    if control:
        references += (('equipment_id', 'equipos_medicion.id'),)
    return (
        db.PrimaryKeyConstraint('id', name=f'pk_{table}'),
        db.CheckConstraint('length(trim(description)) > 0', name=f'ck_{table}_description'),
        *(db.ForeignKeyConstraint([column], [target], name=f'fk_{table}_{column}',
                                  ondelete='RESTRICT', onupdate='RESTRICT')
          for column, target in references),
        *(db.Index(f'ix_{table}_{column}', column) for column in (
            *(column for column, _ in references), 'created_by_id', 'updated_by_id')),
        db.Index(f'ix_{table}_history', 'order_id', 'date', 'id'),
    )


class ProductionControlRecord(RecordMetadataMixin, db.Model):
    """Immutable execution/control evidence, independent of finishing or release."""

    __tablename__ = 'production_control_records'
    __table_args__ = (
        *_production_record_constraints(__tablename__, control=True),
        db.CheckConstraint('length(trim(evidence)) > 0',
                           name='ck_production_control_records_evidence'),
        db.CheckConstraint("result = 'conforming' OR nonconformity_id IS NOT NULL OR "
                           '(actions IS NOT NULL AND length(trim(actions)) > 0)',
                           name='ck_production_control_records_actions'),
    )
    id = db.Column(db.Integer, nullable=False)
    order_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(text_enum(ProductionControlKind, 'ck_production_control_records_kind'),
                     nullable=False)
    date = db.Column(db.Date, nullable=False)
    responsible_id = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=False)
    result = db.Column(text_enum(ProductionResult, 'ck_production_control_records_result'),
                       nullable=False)
    evidence = db.Column(db.Text, nullable=False)
    equipment_id = db.Column(db.Integer)
    nonconformity_id = db.Column(db.Integer)
    actions = db.Column(db.Text)
    responsible = db.relationship('Person')
    equipment = db.relationship('EquipoMedicion')
    nonconformity = db.relationship('NoConformidad')


class ProductionPreservationRecord(RecordMetadataMixin, db.Model):
    """Immutable preservation evidence, also allowed after work has finished."""

    __tablename__ = 'production_preservation_records'
    __table_args__ = _production_record_constraints(__tablename__)
    id = db.Column(db.Integer, nullable=False)
    order_id = db.Column(db.Integer, nullable=False)
    aspect = db.Column(text_enum(PreservationAspect, 'ck_production_preservation_records_aspect'),
                       nullable=False)
    date = db.Column(db.Date, nullable=False)
    responsible_id = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=False)
    result = db.Column(text_enum(ProductionResult, 'ck_production_preservation_records_result'),
                       nullable=False)
    nonconformity_id = db.Column(db.Integer)
    responsible = db.relationship('Person')
    nonconformity = db.relationship('NoConformidad')


production_change_orders = db.Table(
    'production_change_orders',
    db.Column('change_id', db.Integer, nullable=False),
    db.Column('order_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('change_id', 'order_id', name='pk_production_change_orders'),
    *(db.ForeignKeyConstraint([column], [target],
        name=f'fk_production_change_orders_{column}', ondelete='RESTRICT', onupdate='RESTRICT')
      for column, target in (('change_id', 'production_changes.id'),
                             ('order_id', 'production_orders.id'))),
    db.Index('ix_production_change_orders_order_id', 'order_id'),
)


class ProductionChange(RecordMetadataMixin, db.Model):
    """Reviewed production changes (8.5.6), never order gates or release decisions."""

    __tablename__ = 'production_changes'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_production_changes'),
        *(db.CheckConstraint(f'length(trim({column})) > 0',
            name=f'ck_production_changes_{column}')
          for column in ('reason', 'description', 'actions')),
        db.CheckConstraint(
            "(state = 'authorized' AND authorized_by_id IS NOT NULL AND "
            "authorized_at IS NOT NULL AND review IS NOT NULL AND length(trim(review)) > 0) "
            "OR (state != 'authorized' AND authorized_by_id IS NULL AND authorized_at IS NULL)",
            name='ck_production_changes_authorization'),
        db.CheckConstraint(
            "(state = 'rejected' AND rejection_reason IS NOT NULL AND "
            "length(trim(rejection_reason)) > 0) OR "
            "(state != 'rejected' AND rejection_reason IS NULL)",
            name='ck_production_changes_rejection'),
        *(db.ForeignKeyConstraint([column], [target], name=f'fk_production_changes_{column}',
            ondelete='RESTRICT', onupdate='RESTRICT') for column, target in (
                ('design_change_id', 'design_changes.id'), ('qms_change_id', 'cambios_sgc.id'),
                ('authorized_by_id', 'personas.id'))),
        *(db.Index(f'ix_production_changes_{column}', column) for column in (
            'design_change_id', 'qms_change_id', 'authorized_by_id', 'state',
            'created_by_id', 'updated_by_id')),
    )
    id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=False)
    actions = db.Column(db.Text, nullable=False)
    review = db.Column(db.Text)
    design_change_id = db.Column(db.Integer)
    qms_change_id = db.Column(db.Integer)
    state = db.Column(text_enum(DesignChangeState, 'ck_production_changes_state'),
        nullable=False, default=DesignChangeState.proposed, server_default='proposed')
    authorized_by_id = db.Column(db.Integer)
    authorized_at = db.Column(db.Date)
    rejection_reason = db.Column(db.Text)
    authorized_by = db.relationship('Person', foreign_keys=[authorized_by_id])
    orders = db.relationship('ProductionOrder', secondary=production_change_orders,
                             order_by='ProductionOrder.id', lazy='selectin')

    @property
    def order_ids(self) -> list[int]:
        """Stable affected-order set for forms, MCP and parent audit snapshots."""
        return sorted(row.id for row in self.orders)


class PropertyStatus(enum.Enum):
    """Custody lifecycle, independent of product release."""

    custody = 'en custodia'
    returned = 'devuelta'
    disposed = 'dada de baja'


class PropertyIncidentKind(enum.Enum):
    """ISO 9001 8.5.3 events reported to the owner."""

    loss = 'pérdida'
    damage = 'daño'
    unsuitable = 'no apta para su uso'
    other = 'otra'


def _property_constraints(table: str, references: tuple) -> tuple:
    """Named restrictive citations and B-tree reverse lookup indexes."""
    return (db.PrimaryKeyConstraint('id', name=f'pk_{table}'),
        *(db.ForeignKeyConstraint([key], [target], name=f'fk_{table}_{key}',
            ondelete='RESTRICT', onupdate='RESTRICT') for key, target in references),
        *(db.Index(f'ix_{table}_{key}', key) for key in (
            *(key for key, _ in references), 'created_by_id', 'updated_by_id')))


property_orders = db.Table('property_orders',
    db.Column('item_id', db.Integer, nullable=False),
    db.Column('order_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('item_id', 'order_id', name='pk_property_orders'),
    *(db.ForeignKeyConstraint([key], [target], name=f'fk_property_orders_{key}',
        ondelete='RESTRICT', onupdate='RESTRICT') for key, target in (
            ('item_id', 'customer_property.id'), ('order_id', 'production_orders.id'))),
    db.Index('ix_property_orders_order_id', 'order_id'))


class CustomerProperty(RecordMetadataMixin, db.Model):
    """Customer or external provider property and its current custody."""

    __tablename__ = 'customer_property'
    __table_args__ = (
        *_property_constraints(__tablename__, (('customer_id', 'clientes.id'),
            ('provider_id', 'proveedores.id'), ('responsible_id', 'personas.id'))),
        db.CheckConstraint('(customer_id IS NOT NULL) != (provider_id IS NOT NULL)',
                           name='ck_customer_property_owner'),
        *(db.CheckConstraint(f'length(trim({key})) > 0', name=f'ck_customer_property_{key}')
          for key in ('identification', 'description', 'location', 'condition')),
        db.CheckConstraint("(status = 'custody' AND terminal_date IS NULL AND terminal_note IS NULL) OR "
            "(status != 'custody' AND terminal_date IS NOT NULL AND terminal_note IS NOT NULL "
            "AND length(trim(terminal_note)) > 0)", name='ck_customer_property_terminal'),
        db.Index('ix_customer_property_status', 'status'))
    id = db.Column(db.Integer, nullable=False)
    customer_id = db.Column(db.Integer)
    provider_id = db.Column(db.Integer)
    identification = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=False)
    reference = db.Column(db.Text)
    received_date = db.Column(db.Date, nullable=False)
    responsible_id = db.Column(db.Integer, nullable=False)
    location = db.Column(db.Text, nullable=False)
    condition = db.Column(db.Text, nullable=False)
    status = db.Column(text_enum(PropertyStatus, 'ck_customer_property_status'),
                       nullable=False, default=PropertyStatus.custody, server_default='custody')
    terminal_date = db.Column(db.Date)
    terminal_note = db.Column(db.Text)
    customer = db.relationship('Cliente')
    provider = db.relationship('Proveedor')
    responsible = db.relationship('Person')
    orders = db.relationship('ProductionOrder', secondary=property_orders,
                             order_by='ProductionOrder.id', lazy='selectin')

    @property
    def order_ids(self) -> list[int]:
        """Stable citation set for forms, audit and MCP."""
        return sorted(row.id for row in self.orders)


class PropertyIncident(RecordMetadataMixin, db.Model):
    """Immutable incident with mandatory evidence of notification to the owner."""

    __tablename__ = 'property_incidents'
    __table_args__ = (
        *_property_constraints(__tablename__, (('item_id', 'customer_property.id'),
            ('complaint_id', 'reclamaciones.id'), ('nonconformity_id', 'no_conformidades.id'))),
        db.CheckConstraint('length(trim(description)) > 0', name='ck_property_incidents_description'),
        db.CheckConstraint('owner_notified AND notification_date >= date AND '
            'length(trim(notification_means)) > 0', name='ck_property_incidents_notification'))
    id = db.Column(db.Integer, nullable=False)
    item_id = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date, nullable=False)
    kind = db.Column(text_enum(PropertyIncidentKind, 'ck_property_incidents_kind'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    owner_notified = db.Column(db.Boolean, nullable=False)
    notification_date = db.Column(db.Date, nullable=False)
    notification_means = db.Column(db.Text, nullable=False)
    complaint_id = db.Column(db.Integer)
    nonconformity_id = db.Column(db.Integer)


class PostDeliveryKind(enum.Enum):
    """Post-delivery obligations (8.5.5), not release decisions."""

    warranty = 'garantía'
    maintenance = 'mantenimiento'
    technical_support = 'asistencia técnica'
    recovery = 'retirada/reciclaje'
    complementary = 'servicio complementario'
    other = 'otra'


class PostDeliveryStatus(enum.Enum):
    """Terminal activities retain immutable dated evidence."""

    pending = 'pendiente'
    completed = 'realizada'
    cancelled = 'anulada'


post_delivery_orders = db.Table('post_delivery_orders',
    db.Column('activity_id', db.Integer, nullable=False),
    db.Column('order_id', db.Integer, nullable=False),
    db.PrimaryKeyConstraint('activity_id', 'order_id', name='pk_post_delivery_orders'),
    *(db.ForeignKeyConstraint([key], [target], name=f'fk_post_delivery_orders_{key}',
        ondelete='RESTRICT', onupdate='RESTRICT') for key, target in (
            ('activity_id', 'post_delivery_activities.id'), ('order_id', 'production_orders.id'))),
    db.Index('ix_post_delivery_orders_order_id', 'order_id'))


class PostDeliveryActivity(RecordMetadataMixin, db.Model):
    """Obligation, planned responsibility and dated outcome; no order mutation."""

    __tablename__ = 'post_delivery_activities'
    __table_args__ = (
        *_property_constraints(__tablename__, (('customer_id', 'clientes.id'),
            ('responsible_id', 'personas.id'), ('complaint_id', 'reclamaciones.id'),
            ('nonconformity_id', 'no_conformidades.id'))),
        db.CheckConstraint('length(trim(description)) > 0', name='ck_post_delivery_description'),
        db.CheckConstraint(
            "(status = 'pending' AND result_date IS NULL AND result IS NULL AND evidence IS NULL AND reason IS NULL) OR "
            "(status = 'completed' AND result_date IS NOT NULL AND result IS NOT NULL AND length(trim(result)) > 0 "
            "AND evidence IS NOT NULL AND length(trim(evidence)) > 0 AND reason IS NULL) OR "
            "(status = 'cancelled' AND result_date IS NOT NULL AND reason IS NOT NULL AND length(trim(reason)) > 0 "
            "AND result IS NULL AND evidence IS NULL)", name='ck_post_delivery_terminal'),
        db.Index('ix_post_delivery_activities_status_due', 'status', 'due_date'),
        db.Index('ix_post_delivery_activities_kind', 'kind'))
    id = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=False)
    kind = db.Column(text_enum(PostDeliveryKind, 'ck_post_delivery_kind'), nullable=False)
    source = db.Column(db.Text)
    responsible_id = db.Column(db.Integer, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    customer_id = db.Column(db.Integer)
    complaint_id = db.Column(db.Integer)
    nonconformity_id = db.Column(db.Integer)
    status = db.Column(text_enum(PostDeliveryStatus, 'ck_post_delivery_status'), nullable=False,
                       default=PostDeliveryStatus.pending, server_default='pending')
    result_date = db.Column(db.Date)
    result = db.Column(db.Text)
    evidence = db.Column(db.Text)
    reason = db.Column(db.Text)
    customer = db.relationship('Cliente')
    responsible = db.relationship('Person')
    orders = db.relationship('ProductionOrder', secondary=post_delivery_orders,
                             order_by='ProductionOrder.id', lazy='selectin')

    @property
    def order_ids(self) -> list[int]:
        """Stable citations shared by audit, forms and MCP."""
        return sorted(row.id for row in self.orders)


class ReleaseStatus(enum.Enum):
    """Release decision is independent of the order's work lifecycle."""

    draft = 'borrador'
    released = 'liberada'
    rejected = 'rechazada'


class ProductRelease(RecordMetadataMixin, db.Model):
    """Finished-order release register with immutable, independent decisions."""

    __tablename__ = 'product_releases'
    __table_args__ = (
        *_property_constraints(__tablename__, (('order_id', 'production_orders.id'),
            ('decided_by_id', 'personas.id'), ('decided_by_user_id', 'users.id'),
            ('concession_approver_id', 'personas.id'))),
        db.CheckConstraint(
            "(status = 'draft' AND decision_date IS NULL AND decided_by_id IS NULL "
            "AND decided_by_user_id IS NULL AND decision_note IS NULL AND concession IS NULL "
            "AND concession_reason IS NULL AND concession_approver_id IS NULL "
            "AND customer_approval_date IS NULL AND customer_approval_means IS NULL) OR "
            "(status != 'draft' AND decision_date IS NOT NULL AND decided_by_id IS NOT NULL "
            "AND decided_by_user_id IS NOT NULL AND concession IS NOT NULL)",
            name='ck_product_releases_decision'),
        db.CheckConstraint(
            "(concession IS NULL OR NOT concession) AND concession_reason IS NULL "
            "AND concession_approver_id IS NULL AND customer_approval_date IS NULL "
            "AND customer_approval_means IS NULL OR (concession AND status = 'released' "
            "AND concession_reason IS NOT NULL AND length(trim(concession_reason)) > 0 "
            "AND concession_approver_id IS NOT NULL)", name='ck_product_releases_concession'),
        db.CheckConstraint("status != 'rejected' OR (decision_note IS NOT NULL "
            "AND length(trim(decision_note)) > 0)", name='ck_product_releases_rejection'),
        db.CheckConstraint('(customer_approval_date IS NULL AND customer_approval_means IS NULL) OR '
            '(customer_approval_date IS NOT NULL AND customer_approval_means IS NOT NULL '
            'AND length(trim(customer_approval_means)) > 0)', name='ck_product_releases_customer'),
        db.Index('uq_product_releases_open_order', 'order_id', unique=True,
            sqlite_where=db.text("status != 'rejected'"),
            postgresql_where=db.text("status != 'rejected'")),
        db.Index('ix_product_releases_status', 'status'))
    id = db.Column(db.Integer, nullable=False)
    order_id = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text)
    status = db.Column(text_enum(ReleaseStatus, 'ck_product_releases_status'), nullable=False,
                       default=ReleaseStatus.draft, server_default='draft')
    decision_date = db.Column(db.Date)
    decided_by_id = db.Column(db.Integer)
    decided_by_user_id = db.Column(db.Integer)
    decision_note = db.Column(db.Text)
    concession = db.Column(db.Boolean)
    concession_reason = db.Column(db.Text)
    concession_approver_id = db.Column(db.Integer)
    customer_approval_date = db.Column(db.Date)
    customer_approval_means = db.Column(db.Text)
    order = db.relationship('ProductionOrder', backref=db.backref(
        'releases', order_by='ProductRelease.id', passive_deletes='all'))
    decided_by = db.relationship('Person', foreign_keys=[decided_by_id])
    concession_approver = db.relationship('Person', foreign_keys=[concession_approver_id])
    decided_by_user = db.relationship('User', foreign_keys=[decided_by_user_id])


class ReleaseVerification(RecordMetadataMixin, db.Model):
    """Conformity evidence editable only under the draft release's row lock."""

    __tablename__ = 'release_verifications'
    __table_args__ = (
        *_property_constraints(__tablename__, (('release_id', 'product_releases.id'),
                                              ('person_id', 'personas.id'))),
        *(db.CheckConstraint(f'length(trim({key})) > 0', name=f'ck_release_verifications_{key}')
          for key in ('criterion', 'evidence')))
    id = db.Column(db.Integer, nullable=False)
    release_id = db.Column(db.Integer, nullable=False)
    criterion = db.Column(db.Text, nullable=False)
    result = db.Column(text_enum(ProductionResult, 'ck_release_verifications_result'), nullable=False)
    evidence = db.Column(db.Text, nullable=False)
    person_id = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date, nullable=False)
    person = db.relationship('Person')


class CustomerOrderKind(enum.Enum):
    """Commercial records, distinct from production orders."""

    order = 'pedido'
    contract = 'contrato'
    accepted_offer = 'oferta aceptada'


class CustomerOrderStatus(enum.Enum):
    """Derived from cancellation and the latest revision's review, never writable."""

    pending = 'pendiente de revisión'
    accepted = 'aceptado (comprometido)'
    rejected = 'rechazado'
    cancelled = 'cancelado'


class RequirementCheck(enum.Enum):
    """Fixed checklist outcomes for ISO 9001 8.2.3."""

    conforming = 'cumple'
    nonconforming = 'no cumple'
    not_applicable = 'no aplica'


class OrderReviewResult(enum.Enum):
    """One immutable review per requirements revision."""

    accepted = 'aceptado'
    rejected = 'rechazado'


def _customer_order_association(name: str, target: str) -> db.Table:
    """Evidence citations; composite PK indexes the parent, B-tree the target."""
    return db.Table(name,
        db.Column('order_id', db.Integer, nullable=False),
        db.Column('target_id', db.Integer, nullable=False),
        db.PrimaryKeyConstraint('order_id', 'target_id', name=f'pk_{name}'),
        *(db.ForeignKeyConstraint([key], [reference], name=f'fk_{name}_{key}',
            ondelete='RESTRICT', onupdate='RESTRICT') for key, reference in (
                ('order_id', 'customer_orders.id'), ('target_id', target))),
        db.Index(f'ix_{name}_target_id', 'target_id'))


CUSTOMER_ORDER_ASSOCIATIONS = {
    'communication_ids': _customer_order_association(
        'customer_order_communications', 'communication_log.id'),
    'complaint_ids': _customer_order_association(
        'customer_order_complaints', 'reclamaciones.id'),
}


class CustomerOrder(RecordMetadataMixin, db.Model):
    """Commercial identity; commitment always follows the latest requirements."""

    __tablename__ = 'customer_orders'
    __table_args__ = (
        *_property_constraints(__tablename__, (('customer_id', 'clientes.id'),)),
        db.UniqueConstraint('code', name='uq_customer_orders_code'),
        db.CheckConstraint('length(trim(code)) > 0', name='ck_customer_orders_code'),
        db.CheckConstraint('(cancelled AND cancellation_reason IS NOT NULL AND '
            'length(trim(cancellation_reason)) > 0) OR '
            '(NOT cancelled AND cancellation_reason IS NULL)', name='ck_customer_orders_cancelled'),
    )
    id = db.Column(db.Integer, nullable=False)
    customer_id = db.Column(db.Integer, nullable=False)
    code = db.Column(db.String(50), nullable=False)
    kind = db.Column(text_enum(CustomerOrderKind, 'ck_customer_orders_kind'), nullable=False)
    customer_reference = db.Column(db.Text)
    received_date = db.Column(db.Date, nullable=False)
    cancelled = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    cancellation_reason = db.Column(db.Text)
    customer = db.relationship('Cliente')
    communications = db.relationship('CommunicationLog',
        secondary=CUSTOMER_ORDER_ASSOCIATIONS['communication_ids'],
        order_by='CommunicationLog.id', lazy='selectin')
    complaints = db.relationship('Reclamacion',
        secondary=CUSTOMER_ORDER_ASSOCIATIONS['complaint_ids'],
        order_by='Reclamacion.id', lazy='selectin')
    production_orders = db.relationship('ProductionOrder', viewonly=True,
        order_by='ProductionOrder.id')

    @property
    def communication_ids(self) -> list[int]:
        """Stable evidence identifiers for forms, audit and MCP."""
        return sorted(row.id for row in self.communications)

    @property
    def complaint_ids(self) -> list[int]:
        """Stable complaint identifiers for forms, audit and MCP."""
        return sorted(row.id for row in self.complaints)

    @property
    def status(self) -> CustomerOrderStatus:
        """An older accepted review never commits a new draft revision."""
        if self.cancelled:
            return CustomerOrderStatus.cancelled
        result = object_session(self).scalar(db.select(CustomerOrderRevision.result).where(
            CustomerOrderRevision.order_id == self.id).order_by(
                CustomerOrderRevision.number.desc()).limit(1))
        return CustomerOrderStatus[result.name] if result else CustomerOrderStatus.pending


_ORDER_REVIEW_KEYS = ('reviewer_id', 'review_date', 'differences_resolved', 'undocumented',
    *(f'check_{c}' for c in 'abcde'))
_ORDER_REVIEW_OPTIONAL = ('confirmation_date', 'confirmation_means', *(f'note_{c}' for c in 'abcde'))
_ORDER_REVIEW_COMPLETE = (
    '(result IS NULL AND ' + ' AND '.join(f'{k} IS NULL' for k in
        (*_ORDER_REVIEW_KEYS, *_ORDER_REVIEW_OPTIONAL)) + ') OR (result IS NOT NULL AND '
    + ' AND '.join(f'{k} IS NOT NULL' for k in _ORDER_REVIEW_KEYS) + ')')
_ORDER_REVIEW_ACCEPTANCE = "result IS NULL OR result != 'accepted' OR (differences_resolved AND " + (
    ' AND '.join(f"check_{c} IN ('conforming', 'not_applicable')" for c in 'abcde')) + ')'
_ORDER_CONFIRMATION = (
    '(undocumented IS NULL AND confirmation_date IS NULL AND confirmation_means IS NULL) OR '
    '(undocumented IS NOT NULL AND ((NOT undocumented AND confirmation_date IS NULL '
    'AND confirmation_means IS NULL) OR (undocumented AND confirmation_date IS NOT NULL '
    'AND confirmation_date <= review_date AND confirmation_means IS NOT NULL '
    'AND length(trim(confirmation_means)) > 0)))')
_ORDER_CHANGE = ('number = 1 OR (change_reason IS NOT NULL AND length(trim(change_reason)) > 0 '
                 'AND communicated_to IS NOT NULL AND length(trim(communicated_to)) > 0)')


class CustomerOrderRevision(RecordMetadataMixin, db.Model):
    """Numbered requirements with inline one-to-one immutable review evidence."""

    __tablename__ = 'customer_order_revisions'
    __table_args__ = (
        *_property_constraints(__tablename__, (('order_id', 'customer_orders.id'),
                                               ('reviewer_id', 'personas.id'))),
        db.UniqueConstraint('order_id', 'number', name='uq_customer_order_revisions_number'),
        *(db.CheckConstraint(sql, name=f'ck_customer_order_revisions_{name}') for name, sql in (
            ('number', 'number >= 1'), ('requirements', 'length(trim(requirements)) > 0'),
            ('change', _ORDER_CHANGE), ('review', _ORDER_REVIEW_COMPLETE),
            ('acceptance', _ORDER_REVIEW_ACCEPTANCE), ('confirmation', _ORDER_CONFIRMATION))),
    )
    id = db.Column(db.Integer, nullable=False)
    order_id = db.Column(db.Integer, nullable=False)
    number = db.Column(db.Integer, nullable=False)
    requirements = db.Column(db.Text, nullable=False)
    delivery_requirements = db.Column(db.Text)
    post_delivery_requirements = db.Column(db.Text)
    change_reason = db.Column(db.Text)
    communicated_to = db.Column(db.Text)
    result = db.Column(text_enum(OrderReviewResult, 'ck_customer_order_revisions_result'))
    reviewer_id = db.Column(db.Integer)
    review_date = db.Column(db.Date)
    differences_resolved = db.Column(db.Boolean)
    undocumented = db.Column(db.Boolean)
    confirmation_date = db.Column(db.Date)
    confirmation_means = db.Column(db.Text)
    check_a = db.Column(text_enum(RequirementCheck, 'ck_order_check_a'))
    check_b = db.Column(text_enum(RequirementCheck, 'ck_order_check_b'))
    check_c = db.Column(text_enum(RequirementCheck, 'ck_order_check_c'))
    check_d = db.Column(text_enum(RequirementCheck, 'ck_order_check_d'))
    check_e = db.Column(text_enum(RequirementCheck, 'ck_order_check_e'))
    note_a = db.Column(db.Text)
    note_b = db.Column(db.Text)
    note_c = db.Column(db.Text)
    note_d = db.Column(db.Text)
    note_e = db.Column(db.Text)
    reviewer = db.relationship('Person', foreign_keys=[reviewer_id])


class SeguridadCorreo(enum.Enum):
    """How the connection to the outgoing mail server is protected."""

    starttls = 'STARTTLS'
    ssl = 'SSL/TLS'
    ninguna = 'Sin cifrado'


class OrganizationSettings(RecordMetadataMixin, db.Model):
    """The company that runs this installation and its outgoing mail server.

    One row per installation (``id`` is always 1), created by the first save in
    «Administración › Configuración» and changed only by administrators. Every
    column is optional: with no row, or a blank value, the application keeps
    its generic look and the mail settings of the code and the environment.

    ``logo_archivo`` is the stored name of the logo under the document storage
    directory and ``logo_tipo`` its media type. ``smtp_password_cifrada`` holds
    the mail password encrypted with a key derived from ``SECRET_KEY``; audit
    snapshots leave it out (its name holds ``password``), so
    ``smtp_clave_cambiada_en`` records when it was last set or removed.
    """

    __tablename__ = 'configuracion_organizacion'
    __table_args__ = (
        db.CheckConstraint('id = 1', name='ck_configuracion_organizacion_unica'),
        db.CheckConstraint('smtp_puerto IS NULL OR (smtp_puerto >= 1 AND smtp_puerto <= 65535)',
                           name='ck_configuracion_organizacion_puerto'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=False)
    razon_social = db.Column(db.String(200))
    nombre_comercial = db.Column(db.String(200))
    nif = db.Column(db.String(20))
    direccion = db.Column(db.String(300))
    codigo_postal = db.Column(db.String(10))
    localidad = db.Column(db.String(120))
    provincia = db.Column(db.String(120))
    pais = db.Column(db.String(120))
    telefono = db.Column(db.String(40))
    email = db.Column(db.String(255))
    web = db.Column(db.String(255))
    logo_archivo = db.Column(db.String(64))
    logo_tipo = db.Column(db.String(20))
    smtp_servidor = db.Column(db.String(253))
    smtp_puerto = db.Column(db.Integer)
    smtp_seguridad = db.Column(text_enum(SeguridadCorreo, 'ck_configuracion_organizacion_seguridad'))
    smtp_usuario = db.Column(db.String(255))
    smtp_password_cifrada = db.Column(db.Text)
    smtp_clave_cambiada_en = db.Column(db.DateTime(timezone=True))
    remitente_email = db.Column(db.String(255))
    remitente_nombre = db.Column(db.String(120))

    def __repr__(self):
        return f'<OrganizationSettings {self.razon_social or "(sin nombre)"}>'


# Registro de auditoría append-only: quién cambió qué y cuándo (ISO 9001 7.5.3)
class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_audit_logs'),
        db.ForeignKeyConstraint(
            ['actor_user_id'],
            ['users.id'],
            name='fk_audit_logs_actor_user_id_users',
            ondelete='SET NULL',
        ),
        db.CheckConstraint(
            "action IN ('create', 'update', 'delete')",
            name='ck_audit_logs_action',
        ),
        db.CheckConstraint(
            "channel IN ('web', 'mcp', 'cli', 'system')",
            name='ck_audit_logs_channel',
        ),
        db.CheckConstraint(
            "motivo IS NULL OR (action = 'delete' AND length(trim(motivo)) > 0 "
            "AND length(motivo) <= 500)",
            name='ck_audit_logs_motivo',
        ),
        db.Index('ix_audit_logs_entity', 'entity_type', 'entity_id', 'id'),
        db.Index('ix_audit_logs_occurred_at', 'occurred_at'),
        db.Index('ix_audit_logs_actor_user_id', 'actor_user_id'),
    )

    id = db.Column(BigInteger().with_variant(Integer, 'sqlite'), autoincrement=True)
    occurred_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=db.func.now()
    )
    entity_type = db.Column(db.String(64), nullable=False)
    entity_id = db.Column(db.BigInteger)
    action = db.Column(db.String(10), nullable=False)
    actor_user_id = db.Column(db.Integer)
    actor_label = db.Column(db.String(150), nullable=False)
    channel = db.Column(db.String(10), nullable=False)
    before = db.Column(db.JSON().with_variant(JSONB, 'postgresql'))
    after = db.Column(db.JSON().with_variant(JSONB, 'postgresql'))
    request_id = db.Column(db.String(64))
    # Why a record was deleted; only delete rows carry one (older rows have none).
    motivo = db.Column(db.Text)

    def __repr__(self):
        return f'<AuditLog {self.action} {self.entity_type}#{self.entity_id}>'


class ApiToken(db.Model):
    """Revocable, expiring bearer token that lets an adapter act as a user.

    Only ``HMAC-SHA256(key, token)`` is stored (``token_hash``); the plaintext
    exists once, at issue time. The table is deliberately not in the audited
    registry: ``last_used_at`` changes on authentication without an audit row,
    so ``services.api_tokens`` audits issue and revoke explicitly.
    """

    __tablename__ = 'api_tokens'
    __table_args__ = (
        db.PrimaryKeyConstraint('id', name='pk_api_tokens'),
        db.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name='fk_api_tokens_user_id_users',
            ondelete='CASCADE',
        ),
        db.UniqueConstraint('prefix', name='uq_api_tokens_prefix'),
        db.Index('ix_api_tokens_user_id', 'user_id'),
    )

    id = db.Column(db.Integer)
    user_id = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    prefix = db.Column(db.String(8), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False)
    scopes = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False)
    created_by_label = db.Column(db.String(150), nullable=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    revoked_by_label = db.Column(db.String(150), nullable=True)
    last_used_at = db.Column(db.DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f'<ApiToken {self.prefix} user={self.user_id}>'
