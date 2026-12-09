"""Record quality culture and ethical behaviour (5.1.1 and 7.3).

Adds the fifth awareness topic ``topic_culture`` (false for existing sessions; nothing
is backfilled) and the leadership item stored as ``5.1.1 cultura``. Both
CHECK constraints are replaced with versions that accept the new values and the
leadership code column is widened, because the new code is 13 characters.

The downgrade refuses to run while any row uses the new values, so no record is
silently rewritten or lost.

Revision ID: e2c4a6b8d0f1
Revises: c8e0a2b4d6f1
"""
from alembic import op
import sqlalchemy as sa

revision = 'e2c4a6b8d0f1'
down_revision = 'c8e0a2b4d6f1'
branch_labels = None
depends_on = None

SESSIONS = 'awareness_sessions'
EVIDENCE = 'leadership_evidence'
TOPICS_CHECK = 'ck_awareness_sessions_topics'
SUBCLAUSE_CHECK = 'ck_leadership_subclause'
OLD_CODES = [f'5.1.1 {letter}' for letter in 'abcdefghij'] + [f'5.1.2 {letter}' for letter in 'abc']
NEW_CODES = OLD_CODES[:10] + ['5.1.1 cultura'] + OLD_CODES[10:]
OLD_TOPICS = 'topic_a OR topic_b OR topic_c OR topic_d'
NEW_TOPICS = OLD_TOPICS + ' OR topic_culture'


def _codes(codes):
    return 'CAST(subclause AS TEXT) IN (' + ', '.join(repr(code) for code in codes) + ')'


def upgrade():
    with op.batch_alter_table(SESSIONS) as batch:
        batch.drop_constraint(TOPICS_CHECK, type_='check')
        batch.add_column(sa.Column('topic_culture', sa.Boolean(), nullable=False,
                                   server_default=sa.false()))
        batch.create_check_constraint(TOPICS_CHECK, NEW_TOPICS)
    with op.batch_alter_table(EVIDENCE) as batch:
        batch.drop_constraint(SUBCLAUSE_CHECK, type_='check')
        batch.alter_column('subclause', existing_type=sa.String(10), type_=sa.String(20),
                           existing_nullable=False)
        batch.create_check_constraint(SUBCLAUSE_CHECK, _codes(NEW_CODES))


def downgrade():
    connection = op.get_bind()
    sessions = connection.execute(
        sa.text(f'SELECT COUNT(*) FROM {SESSIONS} WHERE topic_culture')).scalar()
    items = connection.execute(sa.text(
        f"SELECT COUNT(*) FROM {EVIDENCE} WHERE subclause = '5.1.1 cultura'")).scalar()
    if sessions or items:
        raise RuntimeError(
            f'Cannot downgrade: {sessions} awareness session(s) use the quality culture topic and '
            f'{items} leadership evidence row(s) use the item 5.1.1 cultura. Both are immutable '
            'records; the downgrade does not delete or rewrite them.')
    with op.batch_alter_table(EVIDENCE) as batch:
        batch.drop_constraint(SUBCLAUSE_CHECK, type_='check')
        batch.alter_column('subclause', existing_type=sa.String(20), type_=sa.String(10),
                           existing_nullable=False)
        batch.create_check_constraint(SUBCLAUSE_CHECK, _codes(OLD_CODES))
    with op.batch_alter_table(SESSIONS) as batch:
        batch.drop_constraint(TOPICS_CHECK, type_='check')
        batch.drop_column('topic_culture')
        batch.create_check_constraint(TOPICS_CHECK, OLD_TOPICS)
