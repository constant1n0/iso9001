"""Add optional exact policy revision and actual interested party recipients to 7.4.

No new register and no backfill from planned recipients: existing evidence keeps
its original meaning. Downgrade loses the new citation/recipient links only.

Revision ID: c0e2f4a6b8d1
Revises: b9d1f3a5c7e0
"""
from alembic import op
import sqlalchemy as sa

revision = 'c0e2f4a6b8d1'
down_revision = 'b9d1f3a5c7e0'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('communication_log') as batch:
        batch.add_column(sa.Column('policy_revision_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_communication_log_policy_revision_id',
            'document_revisions', ['policy_revision_id'], ['id'],
            ondelete='RESTRICT', onupdate='RESTRICT')
        batch.create_index('ix_communication_log_policy_revision_id', ['policy_revision_id'])
    op.create_table('communication_log_stakeholders',
        sa.Column('communication_id', sa.Integer(), nullable=False),
        sa.Column('target_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('communication_id', 'target_id',
                                name='pk_communication_log_stakeholders'),
        sa.ForeignKeyConstraint(['communication_id'], ['communication_log.id'],
            name='fk_communication_log_stakeholders_communication_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.ForeignKeyConstraint(['target_id'], ['partes_interesadas.id_interesado'],
            name='fk_communication_log_stakeholders_target_id',
            ondelete='RESTRICT', onupdate='RESTRICT'))
    op.create_index('ix_communication_log_stakeholders_target_id',
                    'communication_log_stakeholders', ['target_id'])


def downgrade():
    op.drop_table('communication_log_stakeholders')
    with op.batch_alter_table('communication_log') as batch:
        batch.drop_index('ix_communication_log_policy_revision_id')
        batch.drop_constraint('fk_communication_log_policy_revision_id', type_='foreignkey')
        batch.drop_column('policy_revision_id')
