"""Add awareness sessions, attendee results and exact revision citations (7.3).

Revision ID: a8c0e2f4b6d9
Revises: f7b9c1d3e5a8
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'a8c0e2f4b6d9'
down_revision = 'f7b9c1d3e5a8'
branch_labels = None
depends_on = None


def metadata_columns(table):
    return [sa.Column('created_at', sa.DateTime(timezone=True)),
            sa.Column('updated_at', sa.DateTime(timezone=True)),
            *(sa.Column(key, sa.Integer(), sa.ForeignKey('users.id',
                name=f'fk_{table}_{key}_users', ondelete='SET NULL'))
              for key in ('created_by_id', 'updated_by_id'))]


def checked_enum(name, *values):
    return sa.Enum(*values, native_enum=False, length=20, create_constraint=True, name=name)


def upgrade():
    op.create_table(
        'awareness_sessions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('presenter_id', sa.Integer(), sa.ForeignKey('personas.id',
            name='fk_awareness_sessions_presenter', ondelete='RESTRICT'), nullable=False),
        *(sa.Column(key, sa.Boolean(), nullable=False, server_default=sa.false())
          for key in ('topic_a', 'topic_b', 'topic_c', 'topic_d')),
        sa.Column('evidence', sa.Text()),
        sa.Column('state', checked_enum('ck_awareness_sessions_state', 'borrador', 'cerrada'),
                  nullable=False, server_default='borrador'),
        sa.Column('objectives_snapshot', sa.JSON(none_as_null=True).with_variant(
            JSONB(none_as_null=True), 'postgresql')),
        *metadata_columns('awareness_sessions'),
        sa.CheckConstraint('topic_a OR topic_b OR topic_c OR topic_d',
                           name='ck_awareness_sessions_topics'),
        sa.CheckConstraint("state = 'borrador' OR (evidence IS NOT NULL AND trim(evidence) <> '')",
                           name='ck_awareness_sessions_evidence'),
        sa.CheckConstraint("(state = 'borrador' AND objectives_snapshot IS NULL) OR "
                           "(state = 'cerrada' AND objectives_snapshot IS NOT NULL)",
                           name='ck_awareness_sessions_snapshot'),
    )
    op.create_index('ix_awareness_sessions_presenter_id', 'awareness_sessions', ['presenter_id'])
    op.create_table(
        'awareness_attendees',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('session_id', sa.Integer(), sa.ForeignKey('awareness_sessions.id',
            name='fk_awareness_attendees_session', ondelete='RESTRICT'), nullable=False),
        sa.Column('persona_id', sa.Integer(), sa.ForeignKey('personas.id',
            name='fk_awareness_attendees_person', ondelete='RESTRICT'), nullable=False),
        sa.Column('result', checked_enum('ck_awareness_attendees_result_enum',
                                        'comprende', 'requiere_refuerzo')),
        sa.Column('method', checked_enum('ck_awareness_attendees_method',
                                        'pregunta', 'cuestionario', 'observacion')),
        sa.Column('reinforcement_action', sa.Text()),
        *metadata_columns('awareness_attendees'),
        sa.UniqueConstraint('session_id', 'persona_id', name='uq_awareness_attendees_person'),
        sa.CheckConstraint('(result IS NULL AND method IS NULL AND reinforcement_action IS NULL) OR '
                           '(result IS NOT NULL AND method IS NOT NULL)',
                           name='ck_awareness_attendees_result'),
        sa.CheckConstraint("result <> 'requiere_refuerzo' OR (reinforcement_action IS NOT NULL "
                           "AND trim(reinforcement_action) <> '')",
                           name='ck_awareness_attendees_reinforcement'),
    )
    for key in ('session_id', 'persona_id'):
        op.create_index(f'ix_awareness_attendees_{key}', 'awareness_attendees', [key])
    op.create_table(
        'awareness_revisions',
        sa.Column('session_id', sa.Integer(), sa.ForeignKey('awareness_sessions.id',
            name='fk_awareness_revisions_session', ondelete='RESTRICT'), primary_key=True),
        sa.Column('revision_id', sa.Integer(), sa.ForeignKey('document_revisions.id',
            name='fk_awareness_revisions_revision', ondelete='RESTRICT'), primary_key=True),
    )
    op.create_index('ix_awareness_revisions_revision_id', 'awareness_revisions', ['revision_id'])


def downgrade():
    op.drop_table('awareness_revisions')
    op.drop_table('awareness_attendees')
    op.drop_table('awareness_sessions')
