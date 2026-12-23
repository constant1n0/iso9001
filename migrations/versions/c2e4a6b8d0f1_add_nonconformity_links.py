"""Let nonconformities cite risks, opportunities and similar nonconformities (ISO 9001 10.2).

Creates three link tables: ``nc_riesgos`` (the risks updated because of a
nonconformity), ``nc_oportunidades`` (the opportunities) and ``nc_similares``
(the other nonconformities similar to it, a directed citation whose CHECK
``ck_nc_similares_distinct`` refuses a nonconformity citing itself). Additive:
nothing existing is touched and nothing is backfilled, so every nonconformity
starts with no citations.

Every key of each table is ``ON DELETE RESTRICT``: a risk, an opportunity or a
nonconformity that another one cites cannot be deleted, and a citing
nonconformity's links go before it.

The downgrade drops the three tables, so every citation recorded after this
revision is lost (the nonconformities, the risks and the opportunities
themselves are kept).

Revision ID: c2e4a6b8d0f1
Revises: f4b6d8a0c2e3
"""
from alembic import op
import sqlalchemy as sa

revision = 'c2e4a6b8d0f1'
down_revision = 'f4b6d8a0c2e3'
branch_labels = None
depends_on = None

NC = 'no_conformidades'
# Link table, the column naming the cited record, the cited table and its key.
TABLES = (
    ('nc_riesgos', 'riesgo_id', 'riesgos', 'id'),
    ('nc_oportunidades', 'oportunidad_id', 'oportunidades', 'id'),
    ('nc_similares', 'similar_id', NC, 'id'),
)


def upgrade() -> None:
    for table, cited_column, cited, cited_key in TABLES:
        constraints = [
            sa.PrimaryKeyConstraint('nc_id', cited_column, name=f'pk_{table}'),
            sa.ForeignKeyConstraint(
                ['nc_id'], [f'{NC}.id'], name=f'fk_{table}_nc_id_{NC}', ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(
                [cited_column], [f'{cited}.{cited_key}'],
                name=f'fk_{table}_{cited_column}_{cited}', ondelete='RESTRICT'),
        ]
        if table == 'nc_similares':
            constraints.append(sa.CheckConstraint(
                'nc_id <> similar_id', name='ck_nc_similares_distinct'))
        op.create_table(
            table,
            sa.Column('nc_id', sa.Integer(), nullable=False),
            sa.Column(cited_column, sa.Integer(), nullable=False),
            *constraints,
        )
        op.create_index(f'ix_{table}_{cited_column}', table, [cited_column])


def downgrade() -> None:
    for table, cited_column, *_ in reversed(TABLES):
        op.drop_index(f'ix_{table}_{cited_column}', table_name=table)
        op.drop_table(table)
