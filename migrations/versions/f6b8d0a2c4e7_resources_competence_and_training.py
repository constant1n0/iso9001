"""Training resources, competence certificates and the final evaluation of a training (7.1, 7.2).

7.1 (D15): ``recursos_capacitacion`` gains ``tipo`` (a member name of ``TipoRecursoCapacitacion``
in a VARCHAR(20) with the CHECK ``ck_recursos_capacitacion_tipo``; nullable), ``responsable_id`` (a
person, ``ON DELETE RESTRICT``, indexed; nullable) and ``estado`` (``activo`` or ``retirado``, CHECK
``ck_recursos_capacitacion_estado``; NOT NULL with the server default ``activo``).

7.2 (D16): ``competencias_certificados`` (the files attached to a competence record: stored name,
display name, size, SHA-256 and the type sniffed from the content, PDF, PNG or JPEG; it carries the
record metadata columns; the record key is ``ON DELETE RESTRICT``), and ``capacitaciones`` gains
the structured final evaluation: ``evaluacion_resultado`` (``eficaz``, ``no_eficaz`` or
``pendiente``, CHECK ``ck_capacitaciones_evaluacion_resultado``; NOT NULL with the server default
``pendiente``), ``fecha_evaluacion``, ``evaluador_id`` (a person, ``ON DELETE RESTRICT``, indexed)
and ``evaluacion_comentario``.

No row is converted: existing resources keep no type and no owner and are ``activo``, existing
trainings are ``pendiente`` and keep their free-text ``evaluacion_final`` (now read-only).

The downgrade drops the table and the columns, so the certificates and the types, owners, states
and evaluations recorded after this revision are lost. The certificate files stay on disk under
``competence-certificates/``: the code of the previous revision does not know that directory, so
remove it by hand after a downgrade (after copying it, if the certificates may be needed).

Revision ID: f6b8d0a2c4e7
Revises: e2a4c6b8d0f3
"""
from alembic import op
import sqlalchemy as sa

revision = 'f6b8d0a2c4e7'
down_revision = 'e2a4c6b8d0f3'
branch_labels = None
depends_on = None

RESOURCES = 'recursos_capacitacion'
TRAININGS = 'capacitaciones'
CERTIFICATES = 'competencias_certificados'
TYPES = ('material', 'curso', 'plataforma', 'instalacion', 'otro')
STATES = ('activo', 'retirado')
RESULTS = ('eficaz', 'no_eficaz', 'pendiente')


def _names(members: tuple[str, ...]) -> str:
    return ', '.join(f"'{name}'" for name in members)


def upgrade() -> None:
    # 7.1: type, owner and status of a training resource.
    op.add_column(RESOURCES, sa.Column('tipo', sa.String(length=20), nullable=True))
    op.add_column(RESOURCES, sa.Column('responsable_id', sa.Integer(), nullable=True))
    op.add_column(RESOURCES, sa.Column('estado', sa.String(length=20), nullable=False,
                                       server_default='activo'))
    with op.batch_alter_table(RESOURCES) as batch:
        batch.create_check_constraint('ck_recursos_capacitacion_tipo',
                                      f'tipo IN ({_names(TYPES)})')
        batch.create_check_constraint('ck_recursos_capacitacion_estado',
                                      f'estado IN ({_names(STATES)})')
        batch.create_foreign_key('fk_recursos_capacitacion_responsable_id_personas', 'personas',
                                 ['responsable_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_recursos_capacitacion_responsable_id', RESOURCES, ['responsable_id'])

    # 7.2: the final evaluation of a training.
    op.add_column(TRAININGS, sa.Column('evaluacion_resultado', sa.String(length=20),
                                       nullable=False, server_default='pendiente'))
    op.add_column(TRAININGS, sa.Column('fecha_evaluacion', sa.Date(), nullable=True))
    op.add_column(TRAININGS, sa.Column('evaluador_id', sa.Integer(), nullable=True))
    op.add_column(TRAININGS, sa.Column('evaluacion_comentario', sa.Text(), nullable=True))
    with op.batch_alter_table(TRAININGS) as batch:
        batch.create_check_constraint('ck_capacitaciones_evaluacion_resultado',
                                      f'evaluacion_resultado IN ({_names(RESULTS)})')
        batch.create_foreign_key('fk_capacitaciones_evaluador_id_personas', 'personas',
                                 ['evaluador_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_capacitaciones_evaluador_id', TRAININGS, ['evaluador_id'])

    # 7.2: the certificate files of a competence record.
    op.create_table(
        CERTIFICATES,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('competencia_id', sa.Integer(), nullable=False),
        sa.Column('attachment_path', sa.String(length=32), nullable=False),
        sa.Column('attachment_name', sa.String(length=255), nullable=False),
        sa.Column('attachment_size', sa.Integer(), nullable=False),
        sa.Column('attachment_sha256', sa.String(length=64), nullable=False),
        sa.Column('attachment_mime', sa.String(length=100), nullable=False),
        # ``RecordMetadataMixin``
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('attachment_path',
                            name='uq_competencias_certificados_attachment_path'),
        sa.CheckConstraint('attachment_size > 0', name='ck_competencias_certificados_size'),
        sa.CheckConstraint(
            "attachment_mime IN ('application/pdf', 'image/png', 'image/jpeg')",
            name='ck_competencias_certificados_mime'),
        sa.ForeignKeyConstraint(
            ['competencia_id'], ['competencias_acreditadas.id'],
            name='fk_competencias_certificados_competencia_id', ondelete='RESTRICT'),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
                                  name=f'fk_{CERTIFICATES}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    )
    op.create_index('ix_competencias_certificados_competencia_id', CERTIFICATES,
                    ['competencia_id'])


def downgrade() -> None:
    op.drop_index('ix_competencias_certificados_competencia_id', table_name=CERTIFICATES)
    op.drop_table(CERTIFICATES)

    op.drop_index('ix_capacitaciones_evaluador_id', table_name=TRAININGS)
    with op.batch_alter_table(TRAININGS) as batch:
        batch.drop_constraint('fk_capacitaciones_evaluador_id_personas', type_='foreignkey')
        batch.drop_constraint('ck_capacitaciones_evaluacion_resultado', type_='check')
    op.drop_column(TRAININGS, 'evaluacion_comentario')
    op.drop_column(TRAININGS, 'evaluador_id')
    op.drop_column(TRAININGS, 'fecha_evaluacion')
    op.drop_column(TRAININGS, 'evaluacion_resultado')

    op.drop_index('ix_recursos_capacitacion_responsable_id', table_name=RESOURCES)
    with op.batch_alter_table(RESOURCES) as batch:
        batch.drop_constraint('fk_recursos_capacitacion_responsable_id_personas',
                              type_='foreignkey')
        batch.drop_constraint('ck_recursos_capacitacion_estado', type_='check')
        batch.drop_constraint('ck_recursos_capacitacion_tipo', type_='check')
    op.drop_column(RESOURCES, 'estado')
    op.drop_column(RESOURCES, 'responsable_id')
    op.drop_column(RESOURCES, 'tipo')
