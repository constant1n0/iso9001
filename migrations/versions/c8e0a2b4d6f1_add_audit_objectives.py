"""Record the objectives of each internal audit (9.2.2).

Adds one optional text column to ``auditorias``. Audits recorded before this
revision keep it empty; nothing is backfilled.

Revision ID: c8e0a2b4d6f1
Revises: b7d9f1a3c5e8
"""
from alembic import op
import sqlalchemy as sa

revision = 'c8e0a2b4d6f1'
down_revision = 'b7d9f1a3c5e8'
branch_labels = None
depends_on = None
TABLE = 'auditorias'


def upgrade():
    op.add_column(TABLE, sa.Column('objetivos', sa.Text(), nullable=True))


def downgrade():
    op.drop_column(TABLE, 'objetivos')
