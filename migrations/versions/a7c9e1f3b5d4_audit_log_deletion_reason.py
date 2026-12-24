"""Audit log: the reason of a deletion (ISO 9001 7.5.3).

Adds the nullable ``audit_logs.motivo`` (TEXT) with the CHECK ``ck_audit_logs_motivo``: only a
``delete`` row may carry a reason, and it is not blank and at most 500 characters. The reason is
written once, when the row is inserted; the log stays append-only. No row is touched: every
existing entry keeps a NULL reason, as the deletes before this revision were recorded without one.

The downgrade drops the constraint and the column, so the reasons recorded after this revision
are lost.

Revision ID: a7c9e1f3b5d4
Revises: f1a3c5e7b9d2
"""
from alembic import op
import sqlalchemy as sa

revision = 'a7c9e1f3b5d4'
down_revision = 'f1a3c5e7b9d2'
branch_labels = None
depends_on = None

TABLE = 'audit_logs'
CHECK = ("motivo IS NULL OR (action = 'delete' AND length(trim(motivo)) > 0 "
         "AND length(motivo) <= 500)")


def upgrade() -> None:
    op.add_column(TABLE, sa.Column('motivo', sa.Text(), nullable=True))
    with op.batch_alter_table(TABLE) as batch:
        batch.create_check_constraint('ck_audit_logs_motivo', CHECK)


def downgrade() -> None:
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint('ck_audit_logs_motivo', type_='check')
        batch.drop_column('motivo')
