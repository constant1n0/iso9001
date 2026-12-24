"""Roles, quality objectives and QMS changes (ISO 9001 5.3, 6.2 and 6.3).

5.3 (D12): ``rol_procesos`` (the processes a role is responsible for; both keys
``ON DELETE RESTRICT``) and ``rol_elementos`` (the responsibilities and authorities of a role as
ordered items: kind, position and text of at most 500 characters; the items go with their role).

6.2 (D13): ``acciones_objetivo`` (the planned actions of a quality objective: owner, deadline,
state, completion date and result; it carries the record metadata columns and every key is
``ON DELETE RESTRICT``), ``objetivos_calidad.politica_revision_id`` (the published revision of the
quality policy the objective supports; nullable, ``ON DELETE RESTRICT``) and ``objetivo_riesgos``
and ``objetivo_oportunidades`` (the risks and opportunities it addresses, ``ON DELETE RESTRICT``).

6.3 (D14): ``cambio_documentos.revision_id`` (the revision of the document that implements the
change; nullable, ``ON DELETE RESTRICT``) and ``historial_fecha_prevista`` (the immutable history
of the planned date of a change: day, person or author label, previous and new date and reason; it
carries the record metadata columns and both keys are ``ON DELETE RESTRICT``).

No row is touched and no free text is converted: the free-text ``responsabilidades`` and
``autoridades`` of a role stay as they are, and so does every planned date.

The downgrade drops the new tables and columns, so the processes, items, actions, citations,
revisions and the date history recorded after this revision are lost.

Revision ID: e2a4c6b8d0f3
Revises: d9f1b3a5c7e8
"""
from alembic import op
import sqlalchemy as sa

revision = 'e2a4c6b8d0f3'
down_revision = 'd9f1b3a5c7e8'
branch_labels = None
depends_on = None

ACTIONS = 'acciones_objetivo'
HISTORY = 'historial_fecha_prevista'
OBJECTIVES = 'objetivos_calidad'
CHANGE_DOCUMENTS = 'cambio_documentos'
ACTION_STATES = ('pendiente', 'en_curso', 'completada', 'cancelada')
ACTION_DONE = (
    "(estado = 'completada' AND fecha_completada IS NOT NULL AND resultado IS NOT NULL "
    "AND length(trim(resultado)) > 0) OR (estado <> 'completada' AND fecha_completada IS NULL)"
)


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


def _link_table(name, first, first_target, second, second_target):
    """A plain link table: both keys ``ON DELETE RESTRICT``, an index on the second."""
    first_table, first_key = first_target.split('.')
    second_table, second_key = second_target.split('.')
    op.create_table(
        name,
        sa.Column(first, sa.Integer(), nullable=False),
        sa.Column(second, sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint(first, second, name=f'pk_{name}'),
        sa.ForeignKeyConstraint([first], [first_target],
                                name=f'fk_{name}_{first}_{first_table}', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint([second], [second_target],
                                name=f'fk_{name}_{second}_{second_table}', ondelete='RESTRICT'),
    )
    op.create_index(f'ix_{name}_{second}', name, [second])


def upgrade() -> None:
    # 5.3: the processes of a role and the items of its responsibilities and authorities.
    _link_table('rol_procesos', 'rol_id', 'roles_responsabilidades.id_rol',
                'proceso_id', 'procesos_operacion.id_proceso')
    op.create_table(
        'rol_elementos',
        sa.Column('rol_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=15), nullable=False),
        sa.Column('posicion', sa.Integer(), nullable=False),
        sa.Column('texto', sa.String(length=500), nullable=False),
        sa.PrimaryKeyConstraint('rol_id', 'tipo', 'posicion', name='pk_rol_elementos'),
        sa.ForeignKeyConstraint(
            ['rol_id'], ['roles_responsabilidades.id_rol'],
            name='fk_rol_elementos_rol_id_roles_responsabilidades', ondelete='CASCADE'),
        sa.CheckConstraint("tipo IN ('responsabilidad', 'autoridad')",
                           name='ck_rol_elementos_tipo'),
        sa.CheckConstraint('posicion >= 1', name='ck_rol_elementos_posicion'),
        sa.CheckConstraint('length(trim(texto)) > 0', name='ck_rol_elementos_texto'),
    )

    # 6.2: the policy revision, the risks and opportunities and the actions of an objective.
    op.add_column(OBJECTIVES, sa.Column('politica_revision_id', sa.Integer(), nullable=True))
    with op.batch_alter_table(OBJECTIVES) as batch:
        batch.create_foreign_key(
            'fk_objetivos_calidad_politica_revision_id_document_revisions',
            'document_revisions', ['politica_revision_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_objetivos_calidad_politica_revision_id', OBJECTIVES,
                    ['politica_revision_id'])
    _link_table('objetivo_riesgos', 'objetivo_id', 'objetivos_calidad.id',
                'riesgo_id', 'riesgos.id')
    _link_table('objetivo_oportunidades', 'objetivo_id', 'objetivos_calidad.id',
                'oportunidad_id', 'oportunidades.id')
    op.create_table(
        ACTIONS,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('objetivo_id', sa.Integer(), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=False),
        sa.Column('responsable_id', sa.Integer(), nullable=False),
        sa.Column('fecha_limite', sa.Date(), nullable=False),
        sa.Column('estado', sa.Enum(*ACTION_STATES, native_enum=False, length=20,
                                    create_constraint=True, name=f'ck_{ACTIONS}_estado'),
                  nullable=False, server_default='pendiente'),
        sa.Column('fecha_completada', sa.Date(), nullable=True),
        sa.Column('resultado', sa.Text(), nullable=True),
        *_metadata_columns(ACTIONS),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(ACTION_DONE, name=f'ck_{ACTIONS}_completada'),
        sa.ForeignKeyConstraint(
            ['objetivo_id'], ['objetivos_calidad.id'],
            name=f'fk_{ACTIONS}_objetivo_id_objetivos_calidad', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['responsable_id'], ['personas.id'],
            name=f'fk_{ACTIONS}_responsable_id_personas', ondelete='RESTRICT'),
    )
    op.create_index(f'ix_{ACTIONS}_objetivo_id', ACTIONS, ['objetivo_id'])
    op.create_index(f'ix_{ACTIONS}_responsable_id', ACTIONS, ['responsable_id'])

    # 6.3: the revision that implements a change and the history of its planned date.
    op.add_column(CHANGE_DOCUMENTS, sa.Column('revision_id', sa.Integer(), nullable=True))
    with op.batch_alter_table(CHANGE_DOCUMENTS) as batch:
        batch.create_foreign_key(
            'fk_cambio_documentos_revision_id_document_revisions',
            'document_revisions', ['revision_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_cambio_documentos_revision_id', CHANGE_DOCUMENTS, ['revision_id'])
    op.create_table(
        HISTORY,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('cambio_id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('persona_id', sa.Integer(), nullable=True),
        sa.Column('autor', sa.String(length=150), nullable=False),
        sa.Column('fecha_anterior', sa.Date(), nullable=True),
        sa.Column('fecha_nueva', sa.Date(), nullable=True),
        sa.Column('motivo', sa.Text(), nullable=True),
        *_metadata_columns(HISTORY),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(
            ['cambio_id'], ['cambios_sgc.id'],
            name=f'fk_{HISTORY}_cambio_id_cambios_sgc', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name=f'fk_{HISTORY}_persona_id_personas', ondelete='RESTRICT'),
    )
    op.create_index(f'ix_{HISTORY}_cambio_id', HISTORY, ['cambio_id'])
    op.create_index(f'ix_{HISTORY}_persona_id', HISTORY, ['persona_id'])


def downgrade() -> None:
    op.drop_index(f'ix_{HISTORY}_persona_id', table_name=HISTORY)
    op.drop_index(f'ix_{HISTORY}_cambio_id', table_name=HISTORY)
    op.drop_table(HISTORY)
    op.drop_index('ix_cambio_documentos_revision_id', table_name=CHANGE_DOCUMENTS)
    with op.batch_alter_table(CHANGE_DOCUMENTS) as batch:
        batch.drop_constraint('fk_cambio_documentos_revision_id_document_revisions',
                              type_='foreignkey')
        batch.drop_column('revision_id')

    op.drop_index(f'ix_{ACTIONS}_responsable_id', table_name=ACTIONS)
    op.drop_index(f'ix_{ACTIONS}_objetivo_id', table_name=ACTIONS)
    op.drop_table(ACTIONS)
    op.drop_index('ix_objetivo_oportunidades_oportunidad_id', table_name='objetivo_oportunidades')
    op.drop_table('objetivo_oportunidades')
    op.drop_index('ix_objetivo_riesgos_riesgo_id', table_name='objetivo_riesgos')
    op.drop_table('objetivo_riesgos')
    op.drop_index('ix_objetivos_calidad_politica_revision_id', table_name=OBJECTIVES)
    with op.batch_alter_table(OBJECTIVES) as batch:
        batch.drop_constraint('fk_objetivos_calidad_politica_revision_id_document_revisions',
                              type_='foreignkey')
        batch.drop_column('politica_revision_id')

    op.drop_table('rol_elementos')
    op.drop_index('ix_rol_procesos_proceso_id', table_name='rol_procesos')
    op.drop_table('rol_procesos')
