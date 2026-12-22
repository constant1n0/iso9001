"""Record how equipment status is identified and protected (7.1.5).

Adds two optional text columns to the equipment and three nullable columns to
its checks. Checks recorded before this revision keep all three empty; the
constraint admits that state and, for new rows, requires both answers together
and a non-blank observation when either answer is false.

Revision ID: b7d9f1a3c5e8
Revises: a4c6e8f0b2d5
"""
from alembic import op
import sqlalchemy as sa

revision = 'b7d9f1a3c5e8'
down_revision = 'a4c6e8f0b2d5'
branch_labels = None
depends_on = None
EQUIPMENT = 'equipos_medicion'
CHECKS = 'comprobaciones_equipo'
CONSTRAINT = 'ck_comprobaciones_equipo_proteccion'
RULE = ("(etiqueta_actualizada IS NULL AND proteccion_intacta IS NULL "
        "AND observacion_proteccion IS NULL) "
        "OR (etiqueta_actualizada IS NOT NULL AND proteccion_intacta IS NOT NULL "
        "AND ((etiqueta_actualizada AND proteccion_intacta) "
        "OR (observacion_proteccion IS NOT NULL AND length(trim(observacion_proteccion)) > 0)))")


def upgrade():
    op.add_column(EQUIPMENT, sa.Column('identificacion_estado', sa.Text(), nullable=True))
    op.add_column(EQUIPMENT, sa.Column('medidas_proteccion', sa.Text(), nullable=True))
    op.add_column(CHECKS, sa.Column('etiqueta_actualizada', sa.Boolean(), nullable=True))
    op.add_column(CHECKS, sa.Column('proteccion_intacta', sa.Boolean(), nullable=True))
    if op.get_bind().dialect.name == 'sqlite':
        # Inline on the last column avoids rebuilding a table cited by certificates.
        op.execute(sa.text(f'ALTER TABLE {CHECKS} ADD COLUMN observacion_proteccion TEXT '
                           f'CONSTRAINT {CONSTRAINT} CHECK ({RULE})'))
    else:
        op.add_column(CHECKS, sa.Column('observacion_proteccion', sa.Text(), nullable=True))
        op.create_check_constraint(CONSTRAINT, CHECKS, RULE)


def downgrade():
    if op.get_bind().dialect.name != 'sqlite':
        op.drop_constraint(CONSTRAINT, CHECKS, type_='check')
    for column in ('observacion_proteccion', 'proteccion_intacta', 'etiqueta_actualizada'):
        op.drop_column(CHECKS, column)
    for column in ('medidas_proteccion', 'identificacion_estado'):
        op.drop_column(EQUIPMENT, column)
