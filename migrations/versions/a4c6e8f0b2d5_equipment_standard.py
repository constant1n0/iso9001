"""Add optional traceable equipment standards; preserve existing checks.

Revision ID: a4c6e8f0b2d5
Revises: f3b5d7e9a1c4
"""
from alembic import op
import sqlalchemy as sa

revision = 'a4c6e8f0b2d5'
down_revision = 'f3b5d7e9a1c4'
branch_labels = None
depends_on = None
TABLE = 'comprobaciones_equipo'
FK = 'fk_comprobaciones_equipo_patron_id'
CHECK = 'ck_comprobaciones_equipo_patron'
INDEX = 'ix_comprobaciones_equipo_patron_id'


def upgrade():
    if op.get_bind().dialect.name == 'sqlite':
        # Inline constraints avoid rebuilding a table already cited by certificates.
        op.execute(sa.text(f'ALTER TABLE {TABLE} ADD COLUMN patron_id INTEGER '
            f'CONSTRAINT {FK} REFERENCES equipos_medicion(id) ON DELETE RESTRICT '
            f'CONSTRAINT {CHECK} CHECK (patron_id <> equipo_id)'))
    else:
        op.add_column(TABLE, sa.Column('patron_id', sa.Integer(), nullable=True))
        op.create_foreign_key(FK, TABLE, 'equipos_medicion', ['patron_id'], ['id'],
                              ondelete='RESTRICT')
        op.create_check_constraint(CHECK, TABLE, 'patron_id <> equipo_id')
    op.create_index(INDEX, TABLE, ['patron_id'])


def downgrade():
    op.drop_index(INDEX, table_name=TABLE)
    if op.get_bind().dialect.name != 'sqlite':
        op.drop_constraint(CHECK, TABLE, type_='check')
        op.drop_constraint(FK, TABLE, type_='foreignkey')
    op.drop_column(TABLE, 'patron_id')
