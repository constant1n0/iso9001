"""Add opt-in reading requirements and immutable reasoned annulments.

Revision ID: e2a4c6e8f0b3
Revises: d1f3a5c7e9b2

Do not rewrite or constrain legacy confirmations: duplicates and draft citations
remain valid historical records. New insertions are checked under the document
workflow lock by the service, including non-annulled uniqueness.
"""
from alembic import op
import sqlalchemy as sa

revision = 'e2a4c6e8f0b3'
down_revision = 'd1f3a5c7e9b2'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('documents', sa.Column('requires_read_confirmation', sa.Boolean(),
                  nullable=False, server_default=sa.false()))
    op.create_table('read_confirmation_annulments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('confirmation_id', sa.Integer(), sa.ForeignKey('confirmaciones_lectura.id',
            name='fk_read_confirmation_annulments_confirmation',
            ondelete='RESTRICT', onupdate='RESTRICT'), nullable=False, unique=True),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        *(sa.Column(key, sa.Integer(), sa.ForeignKey('users.id',
            name=f'fk_read_confirmation_annulments_{key}_users', ondelete='SET NULL'))
          for key in ('created_by_id', 'updated_by_id')),
        sa.CheckConstraint('length(trim(reason)) > 0', name='ck_read_confirmation_annulment_reason'))


def downgrade():
    op.drop_table('read_confirmation_annulments')
    op.drop_column('documents', 'requires_read_confirmation')
