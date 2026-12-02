"""Add top-management roles and append-only leadership evidence (5.1).

Revision ID: d1f3a5c7e9b2
Revises: c0e2f4a6b8d1
"""
from alembic import op
import sqlalchemy as sa

revision = 'd1f3a5c7e9b2'
down_revision = 'c0e2f4a6b8d1'
branch_labels = None
depends_on = None


def metadata_columns(table):
    return [sa.Column('created_at', sa.DateTime(timezone=True)),
            sa.Column('updated_at', sa.DateTime(timezone=True)),
            *(sa.Column(key, sa.Integer(), sa.ForeignKey('users.id',
                name=f'fk_{table}_{key}_users', ondelete='SET NULL'))
              for key in ('created_by_id', 'updated_by_id'))]


def upgrade():
    op.add_column('roles_responsabilidades', sa.Column('alta_direccion', sa.Boolean(),
                  nullable=False, server_default=sa.false()))
    codes = [f'5.1.1 {letter}' for letter in 'abcdefghij'] + [f'5.1.2 {letter}' for letter in 'abc']
    op.create_table('leadership_evidence',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('person_id', sa.Integer(), sa.ForeignKey('personas.id',
            name='fk_leadership_evidence_person', ondelete='RESTRICT', onupdate='RESTRICT'),
            nullable=False),
        sa.Column('subclause', sa.String(10), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('reference', sa.Text()),
        *metadata_columns('leadership_evidence'),
        sa.CheckConstraint('length(trim(description)) > 0', name='ck_leadership_description'),
        sa.CheckConstraint('CAST(subclause AS TEXT) IN (' + ', '.join(repr(c) for c in codes) + ')',
                           name='ck_leadership_subclause'))
    op.create_index('ix_leadership_evidence_person_id', 'leadership_evidence', ['person_id'])
    op.create_table('leadership_annulments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('evidence_id', sa.Integer(), sa.ForeignKey('leadership_evidence.id',
            name='fk_leadership_annulments_evidence', ondelete='RESTRICT', onupdate='RESTRICT'),
            nullable=False, unique=True),
        sa.Column('reason', sa.Text(), nullable=False),
        *metadata_columns('leadership_annulments'),
        sa.CheckConstraint('length(trim(reason)) > 0', name='ck_leadership_annulment_reason'))
    for name, target in (
        ('leadership_reviews', 'revisiones_direccion.id'),
        ('leadership_communications', 'communication_log.id'),
        ('leadership_objectives', 'objetivos_calidad.id'),
    ):
        op.create_table(name,
            sa.Column('communication_id', sa.Integer(), nullable=False),
            sa.Column('target_id', sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint('communication_id', 'target_id', name=f'pk_{name}'),
            sa.ForeignKeyConstraint(['communication_id'], ['leadership_evidence.id'],
                name=f'fk_{name}_communication_id', ondelete='RESTRICT', onupdate='RESTRICT'),
            sa.ForeignKeyConstraint(['target_id'], [target],
                name=f'fk_{name}_target_id', ondelete='RESTRICT', onupdate='RESTRICT'))
        op.create_index(f'ix_{name}_target_id', name, ['target_id'])


def downgrade():
    for name in ('leadership_objectives', 'leadership_communications', 'leadership_reviews',
                 'leadership_annulments', 'leadership_evidence'):
        op.drop_table(name)
    op.drop_column('roles_responsabilidades', 'alta_direccion')
