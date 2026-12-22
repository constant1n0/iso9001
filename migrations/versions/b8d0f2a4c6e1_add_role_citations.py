"""Let awareness sessions and QMS changes cite roles (ISO 9001 5.3).

Creates two link tables: ``awareness_roles`` (the roles whose responsibilities
and authorities a session communicated) and ``cambio_roles`` (the roles a QMS
change affects). Additive: nothing existing is touched and nothing is
backfilled, so every session and change starts with no roles.

Both keys of each table are ``ON DELETE RESTRICT``: a role that a session or a
change cites cannot be deleted, and the links go before their session or
change.

The downgrade drops both tables, so every role citation recorded after this
revision is lost (the sessions, the changes and the roles themselves are kept).

Revision ID: b8d0f2a4c6e1
Revises: a6c8e0b2d4f5
"""
from alembic import op
import sqlalchemy as sa

revision = 'b8d0f2a4c6e1'
down_revision = 'a6c8e0b2d4f5'
branch_labels = None
depends_on = None

ROLES = 'roles_responsabilidades'
# Link table, the column citing the parent, the parent table and its key.
TABLES = (
    ('awareness_roles', 'session_id', 'awareness_sessions', 'id'),
    ('cambio_roles', 'cambio_id', 'cambios_sgc', 'id'),
)


def upgrade() -> None:
    for table, parent_column, parent, parent_key in TABLES:
        op.create_table(
            table,
            sa.Column(parent_column, sa.Integer(), nullable=False),
            sa.Column('rol_id', sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint(parent_column, 'rol_id', name=f'pk_{table}'),
            sa.ForeignKeyConstraint(
                [parent_column], [f'{parent}.{parent_key}'],
                name=f'fk_{table}_{parent_column}_{parent}', ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(
                ['rol_id'], [f'{ROLES}.id_rol'],
                name=f'fk_{table}_rol_id_{ROLES}', ondelete='RESTRICT'),
        )
        op.create_index(f'ix_{table}_rol_id', table, ['rol_id'])


def downgrade() -> None:
    for table, *_ in reversed(TABLES):
        op.drop_index(f'ix_{table}_rol_id', table_name=table)
        op.drop_table(table)
