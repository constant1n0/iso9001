"""Context, scope and process links (ISO 9001 4.1, 4.3 and 4.4).

4.1: ``cuestiones_contexto.superada_en`` (nullable date, CHECK ``ck_cuestiones_contexto_superada_en``:
only a ``superada`` issue carries it) and ``historial_pertinencia``, the immutable history of the
relevance of each issue (one row per change: day, person or author label, previous and new value
and justification; it carries the record metadata columns; both keys are ``ON DELETE RESTRICT``).

4.3: ``alcance_procesos`` and ``alcance_documentos`` (the processes and documents a scope version
cites, like the 10.2 link tables: every key ``ON DELETE RESTRICT``) and ``alcance_lineas`` (the
products and services and the sites of a version as lines: kind, position, name and optional
description; the lines go with their version).

4.4: ``proceso_documentos`` (the documents a process cites, both keys ``ON DELETE RESTRICT``) and
``proceso_secuencia`` (``proceso_id`` delivers its outputs to ``siguiente_id``; a process never
feeds itself).

No row is touched and no free text is converted: an issue superseded before this revision keeps a
NULL ``superada_en`` (its last change stands in) and the free-text products, services and sites of
a scope version stay as they are.

The downgrade drops the five new tables and the column, so the history, the links, the lines and
the sequence recorded after this revision are lost.

Revision ID: d9f1b3a5c7e8
Revises: a7c9e1f3b5d4
"""
from alembic import op
import sqlalchemy as sa

revision = 'd9f1b3a5c7e8'
down_revision = 'a7c9e1f3b5d4'
branch_labels = None
depends_on = None

ISSUES = 'cuestiones_contexto'
HISTORY = 'historial_pertinencia'
SUPERSEDED_CHECK = "superada_en IS NULL OR estado = 'superada'"


def upgrade() -> None:
    op.add_column(ISSUES, sa.Column('superada_en', sa.Date(), nullable=True))
    with op.batch_alter_table(ISSUES) as batch:
        batch.create_check_constraint('ck_cuestiones_contexto_superada_en', SUPERSEDED_CHECK)

    op.create_table(
        HISTORY,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('cuestion_id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('persona_id', sa.Integer(), nullable=True),
        sa.Column('autor', sa.String(length=150), nullable=False),
        sa.Column('pertinente_anterior', sa.Boolean(), nullable=False),
        sa.Column('pertinente_nueva', sa.Boolean(), nullable=False),
        sa.Column('justificacion_anterior', sa.Text(), nullable=True),
        sa.Column('justificacion_nueva', sa.Text(), nullable=True),
        # ``RecordMetadataMixin``
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(
            ['cuestion_id'], ['cuestiones_contexto.id'],
            name='fk_historial_pertinencia_cuestion_id_cuestiones_contexto',
            ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_historial_pertinencia_persona_id_personas', ondelete='RESTRICT'),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
                                  name=f'fk_{HISTORY}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    )
    op.create_index('ix_historial_pertinencia_cuestion_id', HISTORY, ['cuestion_id'])
    op.create_index('ix_historial_pertinencia_persona_id', HISTORY, ['persona_id'])

    op.create_table(
        'alcance_procesos',
        sa.Column('alcance_id', sa.Integer(), nullable=False),
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('alcance_id', 'proceso_id', name='pk_alcance_procesos'),
        sa.ForeignKeyConstraint(
            ['alcance_id'], ['alcances_sgc.id'],
            name='fk_alcance_procesos_alcance_id_alcances_sgc', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_alcance_procesos_proceso_id_procesos_operacion', ondelete='RESTRICT'),
    )
    op.create_index('ix_alcance_procesos_proceso_id', 'alcance_procesos', ['proceso_id'])

    op.create_table(
        'alcance_documentos',
        sa.Column('alcance_id', sa.Integer(), nullable=False),
        sa.Column('documento_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('alcance_id', 'documento_id', name='pk_alcance_documentos'),
        sa.ForeignKeyConstraint(
            ['alcance_id'], ['alcances_sgc.id'],
            name='fk_alcance_documentos_alcance_id_alcances_sgc', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['documento_id'], ['documents.id'],
            name='fk_alcance_documentos_documento_id_documents', ondelete='RESTRICT'),
    )
    op.create_index('ix_alcance_documentos_documento_id', 'alcance_documentos', ['documento_id'])

    op.create_table(
        'alcance_lineas',
        sa.Column('alcance_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=10), nullable=False),
        sa.Column('posicion', sa.Integer(), nullable=False),
        sa.Column('nombre', sa.String(length=200), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('alcance_id', 'tipo', 'posicion', name='pk_alcance_lineas'),
        sa.ForeignKeyConstraint(
            ['alcance_id'], ['alcances_sgc.id'],
            name='fk_alcance_lineas_alcance_id_alcances_sgc', ondelete='CASCADE'),
        sa.CheckConstraint("tipo IN ('producto', 'centro')", name='ck_alcance_lineas_tipo'),
        sa.CheckConstraint('posicion >= 1', name='ck_alcance_lineas_posicion'),
        sa.CheckConstraint('length(trim(nombre)) > 0', name='ck_alcance_lineas_nombre'),
    )

    op.create_table(
        'proceso_documentos',
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        sa.Column('documento_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('proceso_id', 'documento_id', name='pk_proceso_documentos'),
        sa.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_proceso_documentos_proceso_id_procesos_operacion', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['documento_id'], ['documents.id'],
            name='fk_proceso_documentos_documento_id_documents', ondelete='RESTRICT'),
    )
    op.create_index('ix_proceso_documentos_documento_id', 'proceso_documentos', ['documento_id'])

    op.create_table(
        'proceso_secuencia',
        sa.Column('proceso_id', sa.Integer(), nullable=False),
        sa.Column('siguiente_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('proceso_id', 'siguiente_id', name='pk_proceso_secuencia'),
        sa.CheckConstraint('proceso_id <> siguiente_id', name='ck_proceso_secuencia_distintos'),
        sa.ForeignKeyConstraint(
            ['proceso_id'], ['procesos_operacion.id_proceso'],
            name='fk_proceso_secuencia_proceso_id_procesos_operacion', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['siguiente_id'], ['procesos_operacion.id_proceso'],
            name='fk_proceso_secuencia_siguiente_id_procesos_operacion', ondelete='RESTRICT'),
    )
    op.create_index('ix_proceso_secuencia_siguiente_id', 'proceso_secuencia', ['siguiente_id'])


def downgrade() -> None:
    op.drop_index('ix_proceso_secuencia_siguiente_id', table_name='proceso_secuencia')
    op.drop_table('proceso_secuencia')
    op.drop_index('ix_proceso_documentos_documento_id', table_name='proceso_documentos')
    op.drop_table('proceso_documentos')
    op.drop_table('alcance_lineas')
    op.drop_index('ix_alcance_documentos_documento_id', table_name='alcance_documentos')
    op.drop_table('alcance_documentos')
    op.drop_index('ix_alcance_procesos_proceso_id', table_name='alcance_procesos')
    op.drop_table('alcance_procesos')
    op.drop_index('ix_historial_pertinencia_persona_id', table_name=HISTORY)
    op.drop_index('ix_historial_pertinencia_cuestion_id', table_name=HISTORY)
    op.drop_table(HISTORY)
    with op.batch_alter_table(ISSUES) as batch:
        batch.drop_constraint('ck_cuestiones_contexto_superada_en', type_='check')
        batch.drop_column('superada_en')
