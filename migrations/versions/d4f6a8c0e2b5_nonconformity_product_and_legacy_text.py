"""Identify the product of a nonconformity (ISO 9001 8.7) and retire its legacy text.

Adds three optional columns to ``no_conformidades``: ``producto_servicio`` (the product or
service affected, 200 characters), ``lote`` (the lot or batch, 100) and ``cantidad`` (the
quantity affected, ``Numeric(12, 3)``), with the CHECK ``ck_no_conformidades_cantidad``
(a quantity, when given, is positive). Additive: no row is touched and nothing is
backfilled.

The legacy free text ``accion_correctiva`` of nonconformities and audits is no longer
written by the application, but its columns and values stay as they are: there is no data
migration and nothing to undo in the schema.

The downgrade drops the CHECK and the three columns, so the product identification
recorded after this revision is lost.

Revision ID: d4f6a8c0e2b5
Revises: c2e4a6b8d0f1
"""
from alembic import op
import sqlalchemy as sa

revision = 'd4f6a8c0e2b5'
down_revision = 'c2e4a6b8d0f1'
branch_labels = None
depends_on = None

TABLE = 'no_conformidades'
CHECK = 'ck_no_conformidades_cantidad'


def upgrade() -> None:
    op.add_column(TABLE, sa.Column('producto_servicio', sa.String(length=200), nullable=True))
    op.add_column(TABLE, sa.Column('lote', sa.String(length=100), nullable=True))
    op.add_column(TABLE, sa.Column('cantidad', sa.Numeric(precision=12, scale=3), nullable=True))
    with op.batch_alter_table(TABLE) as batch:
        batch.create_check_constraint(CHECK, 'cantidad > 0')


def downgrade() -> None:
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint(CHECK, type_='check')
    op.drop_column(TABLE, 'cantidad')
    op.drop_column(TABLE, 'lote')
    op.drop_column(TABLE, 'producto_servicio')
