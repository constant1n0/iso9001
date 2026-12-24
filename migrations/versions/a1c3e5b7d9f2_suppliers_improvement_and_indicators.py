"""Verifications of supplied products and the history of a supplier's state (8.4).

8.4.2 d (D17): ``verificaciones_proveedor`` records each verification of what an external provider
supplied (day, what was verified, the method and the result as member names with CHECKs, the
person who verified it and an optional nonconformity; it carries the record metadata columns and
every key is ``ON DELETE RESTRICT``) and ``historial_estado_proveedor`` keeps one immutable line per
decision on the state of a provider (day, person or author label, previous and new state and the
reason; same metadata columns and keys).

D18 (the effectiveness trend of improvements) and D19 (the audit indicators register becomes
read-only) need no schema change, and neither does the derived process flag
``procesos_operacion.control_proveedor``: the column stays with its stored values and is no longer
written.

No row is touched: providers decided before this revision have no history lines.

The downgrade drops both tables, so the verifications and the state history recorded after this
revision are lost.

Revision ID: a1c3e5b7d9f2
Revises: f6b8d0a2c4e7
"""
from alembic import op
import sqlalchemy as sa

revision = 'a1c3e5b7d9f2'
down_revision = 'f6b8d0a2c4e7'
branch_labels = None
depends_on = None

VERIFICATIONS = 'verificaciones_proveedor'
HISTORY = 'historial_estado_proveedor'
METHODS = ('inspeccion', 'certificado', 'ensayo', 'revision_documental', 'otro')
RESULTS = ('conforme', 'no_conforme')
STATES = ('pendiente', 'aprobado', 'condicionado', 'bloqueado')


def _names(members: tuple[str, ...]) -> str:
    return ', '.join(f"'{name}'" for name in members)


def _metadata_columns(table):
    """``RecordMetadataMixin`` columns and their foreign keys to ``users``."""
    return [
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        *(sa.ForeignKeyConstraint([f'{column}_id'], ['users.id'],
                                  name=f'fk_{table}_{column}_id_users', ondelete='SET NULL')
          for column in ('created_by', 'updated_by')),
    ]


def upgrade() -> None:
    op.create_table(
        VERIFICATIONS,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('proveedor_id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=False),
        sa.Column('metodo', sa.String(length=30), nullable=False),
        sa.Column('resultado', sa.String(length=20), nullable=False),
        sa.Column('verificador_id', sa.Integer(), nullable=False),
        sa.Column('no_conformidad_id', sa.Integer(), nullable=True),
        sa.Column('comentario', sa.Text(), nullable=True),
        *_metadata_columns(VERIFICATIONS),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(f'metodo IN ({_names(METHODS)})',
                           name='ck_verificaciones_proveedor_metodo'),
        sa.CheckConstraint(f'resultado IN ({_names(RESULTS)})',
                           name='ck_verificaciones_proveedor_resultado'),
        sa.ForeignKeyConstraint(
            ['proveedor_id'], ['proveedores.id'],
            name=f'fk_{VERIFICATIONS}_proveedor_id_proveedores', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['verificador_id'], ['personas.id'],
            name=f'fk_{VERIFICATIONS}_verificador_id_personas', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['no_conformidad_id'], ['no_conformidades.id'],
            name=f'fk_{VERIFICATIONS}_no_conformidad_id_no_conformidades', ondelete='RESTRICT'),
    )
    op.create_index(f'ix_{VERIFICATIONS}_proveedor_id', VERIFICATIONS, ['proveedor_id'])
    op.create_index(f'ix_{VERIFICATIONS}_verificador_id', VERIFICATIONS, ['verificador_id'])
    op.create_index(f'ix_{VERIFICATIONS}_no_conformidad_id', VERIFICATIONS,
                    ['no_conformidad_id'])

    op.create_table(
        HISTORY,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('proveedor_id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('persona_id', sa.Integer(), nullable=True),
        sa.Column('autor', sa.String(length=150), nullable=False),
        sa.Column('estado_anterior', sa.String(length=20), nullable=False),
        sa.Column('estado_nuevo', sa.String(length=20), nullable=False),
        sa.Column('motivo', sa.Text(), nullable=True),
        *_metadata_columns(HISTORY),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(f'estado_anterior IN ({_names(STATES)})',
                           name='ck_historial_estado_proveedor_estado_anterior'),
        sa.CheckConstraint(f'estado_nuevo IN ({_names(STATES)})',
                           name='ck_historial_estado_proveedor_estado_nuevo'),
        sa.ForeignKeyConstraint(
            ['proveedor_id'], ['proveedores.id'],
            name=f'fk_{HISTORY}_proveedor_id_proveedores', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name=f'fk_{HISTORY}_persona_id_personas', ondelete='RESTRICT'),
    )
    op.create_index(f'ix_{HISTORY}_proveedor_id', HISTORY, ['proveedor_id'])
    op.create_index(f'ix_{HISTORY}_persona_id', HISTORY, ['persona_id'])


def downgrade() -> None:
    op.drop_index(f'ix_{HISTORY}_persona_id', table_name=HISTORY)
    op.drop_index(f'ix_{HISTORY}_proveedor_id', table_name=HISTORY)
    op.drop_table(HISTORY)
    op.drop_index(f'ix_{VERIFICATIONS}_no_conformidad_id', table_name=VERIFICATIONS)
    op.drop_index(f'ix_{VERIFICATIONS}_verificador_id', table_name=VERIFICATIONS)
    op.drop_index(f'ix_{VERIFICATIONS}_proveedor_id', table_name=VERIFICATIONS)
    op.drop_table(VERIFICATIONS)
