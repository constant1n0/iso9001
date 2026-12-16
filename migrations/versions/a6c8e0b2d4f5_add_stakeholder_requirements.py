"""Add the requirements of each interested party (ISO 9001 4.2 c).

Creates ``stakeholder_requirements``: each row belongs to one interested party
and holds the requirement, whether the QMS addresses it (required, no
"undecided") and how it does or why it does not. Additive: parties and their
free-text ``requisitos_identificados`` are untouched, and nothing is backfilled.

The foreign key to ``partes_interesadas`` is ``ON DELETE RESTRICT``, so a party
that has requirements cannot be deleted until they are.

The downgrade drops the table, so every requirement recorded after this
revision is lost (the parties themselves are kept).

Revision ID: a6c8e0b2d4f5
Revises: f4a6c8e0b2d3
"""
from alembic import op
import sqlalchemy as sa

revision = 'a6c8e0b2d4f5'
down_revision = 'f4a6c8e0b2d3'
branch_labels = None
depends_on = None
TABLE = 'stakeholder_requirements'


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('stakeholder_id', sa.Integer(), nullable=False),
        sa.Column('requirement', sa.Text(), nullable=False),
        sa.Column('addressed', sa.Boolean(), nullable=False),
        sa.Column('how_addressed', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        sa.Column('created_by_id', sa.Integer()),
        sa.Column('updated_by_id', sa.Integer()),
        sa.PrimaryKeyConstraint('id', name='pk_stakeholder_requirements'),
        *(sa.CheckConstraint(f'length(trim({column})) > 0',
                             name=f'ck_stakeholder_requirements_{column}')
          for column in ('requirement', 'how_addressed')),
        sa.ForeignKeyConstraint(
            ['stakeholder_id'], ['partes_interesadas.id_interesado'],
            name='fk_stakeholder_requirements_stakeholder_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
                                  name=f'fk_{TABLE}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    )
    op.create_index('ix_stakeholder_requirements_stakeholder_id', TABLE, ['stakeholder_id'])


def downgrade() -> None:
    op.drop_index('ix_stakeholder_requirements_stakeholder_id', table_name=TABLE)
    op.drop_table(TABLE)
