"""Last login of each user and the closer of each nonconformity (domain model, D20).

``users.last_login`` is the last successful web login (timestamp with time zone, NULL until the
account logs in again); ``no_conformidades.closed_by_id`` (``ON DELETE SET NULL``, like
``created_by_id``) and ``closed_at`` (timestamp with time zone) record who closed the
nonconformity and when. No row is touched and nothing is backfilled: the closings made before
this revision keep their date (``fecha_cierre``) and have no closer.

The downgrade drops the three columns (and the foreign key with ``closed_by_id``), so the last
logins and the closers recorded after this revision are lost.

Revision ID: b3d5f7a9c1e6
Revises: a1c3e5b7d9f2
"""
from alembic import op
import sqlalchemy as sa

revision = 'b3d5f7a9c1e6'
down_revision = 'a1c3e5b7d9f2'
branch_labels = None
depends_on = None

FOREIGN_KEY = 'fk_no_conformidades_closed_by_id_users'


def upgrade() -> None:
    op.add_column('users', sa.Column('last_login', sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table('no_conformidades') as batch:
        batch.add_column(sa.Column('closed_by_id', sa.Integer(), nullable=True))
        batch.add_column(sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key(FOREIGN_KEY, 'users', ['closed_by_id'], ['id'],
                                 ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('no_conformidades') as batch:
        batch.drop_constraint(FOREIGN_KEY, type_='foreignkey')
        batch.drop_column('closed_at')
        batch.drop_column('closed_by_id')
    op.drop_column('users', 'last_login')
