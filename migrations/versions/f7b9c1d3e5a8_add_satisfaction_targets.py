"""Add satisfaction period targets (9.1.2); analysis is computed, never stored.

Revision ID: f7b9c1d3e5a8
Revises: e6a8b0c2d4f7

Additive only. Export targets before downgrade removes their table.
"""
from alembic import op
import sqlalchemy as sa

revision = 'f7b9c1d3e5a8'
down_revision = 'e6a8b0c2d4f7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'metas_satisfaccion',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('periodo_desde', sa.Date(), nullable=False),
        sa.Column('periodo_hasta', sa.Date(), nullable=False),
        sa.Column('indicador', sa.Enum('media_encuestas', 'numero_reclamaciones', 'plazo_respuesta',
            native_enum=False, length=25, create_constraint=True,
            name='ck_metas_satisfaccion_indicador'), nullable=False),
        sa.Column('valor_objetivo', sa.Numeric(12, 4), nullable=False),
        sa.Column('sentido', sa.Enum('minimo', 'maximo', native_enum=False, length=20,
            create_constraint=True, name='ck_metas_satisfaccion_sentido'), nullable=False),
        sa.Column('responsable_id', sa.Integer()),
        sa.Column('retirada', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('notas', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        sa.Column('created_by_id', sa.Integer()),
        sa.Column('updated_by_id', sa.Integer()),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
            name=f'fk_metas_satisfaccion_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
        sa.ForeignKeyConstraint(['responsable_id'], ['personas.id'],
            name='fk_metas_satisfaccion_responsable_id_personas', ondelete='RESTRICT'),
        sa.CheckConstraint('periodo_hasta >= periodo_desde', name='ck_metas_satisfaccion_periodo'),
        sa.CheckConstraint('valor_objetivo >= 0', name='ck_metas_satisfaccion_valor'),
        sa.CheckConstraint("indicador <> 'media_encuestas' OR valor_objetivo BETWEEN 1 AND 10",
                           name='ck_metas_satisfaccion_escala'),
        sa.CheckConstraint("indicador <> 'numero_reclamaciones' OR valor_objetivo = floor(valor_objetivo)",
                           name='ck_metas_satisfaccion_entero'),
    )
    op.create_index('ix_metas_satisfaccion_responsable_id', 'metas_satisfaccion', ['responsable_id'])


def downgrade():
    op.drop_table('metas_satisfaccion')
