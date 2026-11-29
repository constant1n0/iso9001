"""Add operational control plans and immutable executions (8.1).

Revision ID: e6a8b0c2d4f7
Revises: d5f7a9b1c3e6

Additive only. Back up evidence before downgrade removes these two tables;
existing process criteria, environment, people, NCs and audit rows are unchanged.
"""
from alembic import op
import sqlalchemy as sa

revision = 'e6a8b0c2d4f7'
down_revision = 'd5f7a9b1c3e6'
branch_labels = None
depends_on = None


def _metadata(table):
    return [
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        sa.Column('created_by_id', sa.Integer()),
        sa.Column('updated_by_id', sa.Integer()),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
            name=f'fk_{table}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    ]


def upgrade():
    op.create_table(
        'controles_operacionales',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=False),
        sa.Column('criterio', sa.Text(), nullable=False),
        sa.Column('frecuencia', sa.Text(), nullable=False),
        sa.Column('responsable_id', sa.Integer()),
        sa.Column('registro_esperado', sa.Text(), nullable=False),
        sa.Column('fecha_proxima', sa.Date(), nullable=False),
        sa.Column('retirado', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_controles_operacionales_proceso_id', ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.ForeignKeyConstraint(['responsable_id'], ['personas.id'],
            name='fk_controles_operacionales_responsable_id_personas', ondelete='RESTRICT'),
        *_metadata('controles_operacionales'),
    )
    op.create_index('ix_controles_operacionales_proceso_id', 'controles_operacionales', ['proceso_id'])
    op.create_index('ix_controles_operacionales_responsable_id', 'controles_operacionales', ['responsable_id'])
    op.create_table(
        'ejecuciones_control',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('control_id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('resultado', sa.Enum('conforme', 'no_conforme', native_enum=False,
            length=20, create_constraint=True, name='ck_ejec_control_resultado'), nullable=False),
        sa.Column('realizado_por', sa.String(200), nullable=False),
        sa.Column('evidencia', sa.Text(), nullable=False),
        sa.Column('acciones', sa.Text()),
        sa.Column('no_conformidad_id', sa.Integer()),
        sa.Column('fecha_proxima', sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(['control_id'], ['controles_operacionales.id'],
            name='fk_ejec_control_control_id', ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.ForeignKeyConstraint(['no_conformidad_id'], ['no_conformidades.id'],
            name='fk_ejec_control_no_conformidad_id', ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.CheckConstraint('length(trim(evidencia)) > 0', name='ck_ejec_control_evidencia'),
        sa.CheckConstraint('fecha_proxima > fecha', name='ck_ejec_control_proxima'),
        sa.CheckConstraint("resultado = 'conforme' OR (acciones IS NOT NULL AND "
                           "length(trim(acciones)) > 0)", name='ck_ejec_control_acciones'),
        *_metadata('ejecuciones_control'),
    )
    op.create_index('ix_ejec_control_historial', 'ejecuciones_control', ['control_id', 'fecha', 'id'])
    op.create_index('ix_ejec_control_no_conformidad_id', 'ejecuciones_control', ['no_conformidad_id'])


def downgrade():
    op.drop_table('ejecuciones_control')
    op.drop_table('controles_operacionales')
