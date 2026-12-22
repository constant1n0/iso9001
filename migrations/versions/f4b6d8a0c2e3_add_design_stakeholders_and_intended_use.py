"""Let design projects cite interested parties and add intended-use outputs (8.3.2, 8.3.5).

Creates the link table ``design_stakeholders`` (the interested parties that take part
in a design project) with composite primary key, both foreign keys named, ``ON DELETE
RESTRICT`` on the party key and an index on the party column; adds the optional text
column ``design_projects.stakeholder_participation``; and widens the CHECK
``ck_design_outputs_kind`` with the output type ``intended_use_information``.
Additive: nothing existing is touched and nothing is backfilled, so every project
starts with no parties and no text, and every output keeps its type.

The downgrade refuses to run while any output uses the new type, so no output (versioned
evidence) is silently rewritten or lost. Otherwise it restores the previous CHECK and
drops the link table and the column, so every party citation and every participation
text recorded after this revision is lost (the projects and the parties themselves are
kept).

Revision ID: f4b6d8a0c2e3
Revises: b8d0f2a4c6e1
"""
from alembic import op
import sqlalchemy as sa

revision = 'f4b6d8a0c2e3'
down_revision = 'b8d0f2a4c6e1'
branch_labels = None
depends_on = None

OUTPUTS = 'design_outputs'
KIND_CHECK = 'ck_design_outputs_kind'
NEW_KIND = 'intended_use_information'
OLD_KINDS = ('specification', 'drawing', 'procedure_instruction', 'prototype_sample',
             'software', 'other')
# The new kind goes before 'other', as in the order DesignOutputType declares.
OTHER = OLD_KINDS.index('other')
NEW_KINDS = OLD_KINDS[:OTHER] + (NEW_KIND,) + OLD_KINDS[OTHER:]
LINKS = 'design_stakeholders'


def _kinds(kinds):
    return 'kind IN (' + ', '.join(repr(kind) for kind in kinds) + ')'


def upgrade():
    op.create_table(
        LINKS,
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('stakeholder_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('project_id', 'stakeholder_id', name=f'pk_{LINKS}'),
        sa.ForeignKeyConstraint(
            ['project_id'], ['design_projects.id'], name=f'fk_{LINKS}_project_id',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['stakeholder_id'], ['partes_interesadas.id_interesado'],
            name=f'fk_{LINKS}_stakeholder_id', ondelete='RESTRICT', onupdate='RESTRICT'),
    )
    op.create_index(f'ix_{LINKS}_stakeholder_id', LINKS, ['stakeholder_id'])
    op.add_column('design_projects', sa.Column('stakeholder_participation', sa.Text()))
    with op.batch_alter_table(OUTPUTS) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, _kinds(NEW_KINDS))


def downgrade():
    used = op.get_bind().execute(
        sa.text(f"SELECT COUNT(*) FROM {OUTPUTS} WHERE kind = '{NEW_KIND}'")).scalar()
    if used:
        raise RuntimeError(
            f'Cannot downgrade: {used} design output(s) use the type {NEW_KIND}. Outputs are '
            'versioned evidence; the downgrade does not delete or rewrite them.')
    with op.batch_alter_table(OUTPUTS) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, _kinds(OLD_KINDS))
    op.drop_column('design_projects', 'stakeholder_participation')
    op.drop_index(f'ix_{LINKS}_stakeholder_id', table_name=LINKS)
    op.drop_table(LINKS)
