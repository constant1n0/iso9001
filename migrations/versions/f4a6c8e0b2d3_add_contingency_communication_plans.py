"""Mark contingency communication plans (8.2.1 e).

Adds one boolean column to ``communication_plan``. Plans recorded before this
revision start unmarked; nothing is backfilled.

The downgrade drops the column, so the marks recorded after this revision are
lost (the plans themselves are kept).

Revision ID: f4a6c8e0b2d3
Revises: e2c4a6b8d0f1
"""
from alembic import op
import sqlalchemy as sa

revision = 'f4a6c8e0b2d3'
down_revision = 'e2c4a6b8d0f1'
branch_labels = None
depends_on = None
TABLE = 'communication_plan'


def upgrade():
    op.add_column(TABLE, sa.Column('contingency', sa.Boolean(), nullable=False,
                                   server_default=sa.false()))


def downgrade():
    op.drop_column(TABLE, 'contingency')
