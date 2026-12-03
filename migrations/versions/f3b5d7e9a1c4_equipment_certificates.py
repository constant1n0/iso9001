"""Add optional equipment-check certificates without rewriting existing checks.

Revision ID: f3b5d7e9a1c4
Revises: e2a4c6e8f0b3

Downgrading removes metadata only; stored certificate files remain on disk.
"""
from alembic import op
import sqlalchemy as sa

revision = 'f3b5d7e9a1c4'
down_revision = 'e2a4c6e8f0b3'
branch_labels = None
depends_on = None

TABLE = 'equipment_check_certificates'


def upgrade():
    op.create_table(TABLE,
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('check_id', sa.Integer(), sa.ForeignKey('comprobaciones_equipo.id',
            name='fk_equipment_certificate_check', ondelete='RESTRICT', onupdate='RESTRICT'),
            nullable=False, unique=True),
        sa.Column('attachment_path', sa.String(32), nullable=False, unique=True),
        sa.Column('attachment_name', sa.String(255), nullable=False),
        sa.Column('attachment_size', sa.Integer(), nullable=False),
        sa.Column('attachment_sha256', sa.String(64), nullable=False),
        sa.Column('attachment_mime', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        *(sa.Column(key, sa.Integer(), sa.ForeignKey('users.id',
            name=f'fk_{TABLE}_{key}_users', ondelete='SET NULL'))
          for key in ('created_by_id', 'updated_by_id')),
        sa.CheckConstraint('attachment_size > 0', name='ck_equipment_certificate_size'),
        sa.CheckConstraint("attachment_mime = 'application/pdf'", name='ck_equipment_certificate_pdf'))


def downgrade():
    op.drop_table(TABLE)
