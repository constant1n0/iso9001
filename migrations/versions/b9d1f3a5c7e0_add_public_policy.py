"""Add administrator-enabled public quality policy publication.

Revision ID: b9d1f3a5c7e0
Revises: a8c0e2f4b6d9
"""
from alembic import op
import sqlalchemy as sa

revision = 'b9d1f3a5c7e0'
down_revision = 'a8c0e2f4b6d9'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('documents', sa.Column('public_policy', sa.Boolean(),
                                        nullable=False, server_default=sa.false()))
    # Compare text so a fresh upgrade can add the enum label and this guard
    # in one PostgreSQL transaction without using an uncommitted enum value.
    op.create_check_constraint('ck_documents_public_policy_category', 'documents',
                               "NOT public_policy OR CAST(category AS TEXT) = 'POLITICA_CALIDAD'")


def downgrade():
    op.drop_constraint('ck_documents_public_policy_category', 'documents', type_='check')
    op.drop_column('documents', 'public_policy')
