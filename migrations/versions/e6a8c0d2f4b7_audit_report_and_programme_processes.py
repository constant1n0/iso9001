"""Audit report and the processes of the audit programme (ISO 9001 9.2.2 a and e).

Adds to ``auditorias`` the report columns ``conclusion`` (a member name of ``ConclusionAuditoria``
in a VARCHAR(20) with the CHECK ``ck_auditorias_conclusion``), ``fecha_informe`` and
``informado_a_id`` (a person, ``ON DELETE RESTRICT``, indexed). Every column is nullable and no
row is touched: an audit completed before this revision stays valid without a report.

Creates ``auditoria_procesos`` (the processes an audit cites: both keys ``ON DELETE RESTRICT``,
like the 10.2 link tables) and ``programa_procesos`` (the processes a programme plans: the
frequency and the method are enum names with CHECKs, ``importancia`` is required text of up to
1000 characters, the pair programme and process is unique and both keys are ``ON DELETE
RESTRICT``; it carries the record metadata columns).

The downgrade drops the two tables and the three columns, so the reports, the citations and the
planned processes recorded after this revision are lost.

Revision ID: e6a8c0d2f4b7
Revises: d4f6a8c0e2b5
"""
from alembic import op
import sqlalchemy as sa

revision = 'e6a8c0d2f4b7'
down_revision = 'd4f6a8c0e2b5'
branch_labels = None
depends_on = None

AUDITS = 'auditorias'
CITATIONS = 'auditoria_procesos'
LINES = 'programa_procesos'
CONCLUSIONS = ('conforme', 'con_observaciones', 'no_conforme')
FREQUENCIES = ('mensual', 'trimestral', 'semestral', 'anual', 'bienal')
METHODS = ('presencial', 'remota', 'documental', 'mixta')


def _names(members: tuple[str, ...]) -> str:
    return ', '.join(f"'{name}'" for name in members)


def upgrade() -> None:
    op.add_column(AUDITS, sa.Column('conclusion', sa.String(length=20), nullable=True))
    op.add_column(AUDITS, sa.Column('fecha_informe', sa.Date(), nullable=True))
    op.add_column(AUDITS, sa.Column('informado_a_id', sa.Integer(), nullable=True))
    with op.batch_alter_table(AUDITS) as batch:
        batch.create_check_constraint('ck_auditorias_conclusion',
                                      f'conclusion IN ({_names(CONCLUSIONS)})')
        batch.create_foreign_key('fk_auditorias_informado_a_id_personas', 'personas',
                                 ['informado_a_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_auditorias_informado_a_id', AUDITS, ['informado_a_id'])

    op.create_table(
        CITATIONS,
        sa.Column('auditoria_id', sa.Integer(), nullable=False),
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('auditoria_id', 'proceso_id', name='pk_auditoria_procesos'),
        sa.ForeignKeyConstraint(
            ['auditoria_id'], ['auditorias.id'],
            name='fk_auditoria_procesos_auditoria_id_auditorias', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_auditoria_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT'),
    )
    op.create_index('ix_auditoria_procesos_proceso_id', CITATIONS, ['proceso_id'])

    op.create_table(
        LINES,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('programa_id', sa.Integer(), nullable=False),
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        # Mirrors ``models.text_enum``: member names in a VARCHAR(20) with a CHECK.
        sa.Column('frecuencia', sa.Enum(*FREQUENCIES, native_enum=False, length=20,
                                        create_constraint=True,
                                        name='ck_programa_procesos_frecuencia'), nullable=False),
        sa.Column('metodo', sa.Enum(*METHODS, native_enum=False, length=20,
                                    create_constraint=True, name='ck_programa_procesos_metodo'),
                  nullable=False),
        sa.Column('importancia', sa.String(length=1000), nullable=False),
        # ``RecordMetadataMixin``
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('programa_id', 'proceso_id', name='uq_programa_procesos_pair'),
        sa.CheckConstraint('length(trim(importancia)) > 0',
                           name='ck_programa_procesos_importancia'),
        sa.ForeignKeyConstraint(
            ['programa_id'], ['programas_auditoria.id'],
            name='fk_programa_procesos_programa_id_programas_auditoria', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_programa_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT'),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
                                  name=f'fk_{LINES}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    )
    op.create_index('ix_programa_procesos_proceso_id', LINES, ['proceso_id'])


def downgrade() -> None:
    op.drop_index('ix_programa_procesos_proceso_id', table_name=LINES)
    op.drop_table(LINES)
    op.drop_index('ix_auditoria_procesos_proceso_id', table_name=CITATIONS)
    op.drop_table(CITATIONS)
    op.drop_index('ix_auditorias_informado_a_id', table_name=AUDITS)
    with op.batch_alter_table(AUDITS) as batch:
        batch.drop_constraint('fk_auditorias_informado_a_id_personas', type_='foreignkey')
        batch.drop_constraint('ck_auditorias_conclusion', type_='check')
    op.drop_column(AUDITS, 'informado_a_id')
    op.drop_column(AUDITS, 'fecha_informe')
    op.drop_column(AUDITS, 'conclusion')
