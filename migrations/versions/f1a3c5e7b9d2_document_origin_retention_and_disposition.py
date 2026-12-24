"""Document origin, retention and disposition (ISO 9001 7.5.3).

Adds to ``documents`` the columns ``origen_externo`` (NOT NULL, ``false`` for every existing row),
``emisor_externo`` (VARCHAR(200)) and ``conservacion_meses`` (months an obsolete revision is kept;
NULL keeps it for ever), with the CHECKs ``ck_documents_origen_externo`` (an external document names
its issuer, an internal one has none) and ``ck_documents_conservacion_meses`` (positive). No row is
touched: every existing document stays internal and keeps its obsolete revisions for ever.

Creates ``disposiciones_revision``, one immutable record per obsolete revision (unique
``revision_id``, ``ON DELETE RESTRICT`` to the revision and to the person who disposed of it): the
method is an enum name in a VARCHAR(20) with the CHECK ``ck_disposiciones_revision_metodo``, the
date is required and the note optional. It carries the record metadata columns.

The downgrade drops the table and the three columns, so the dispositions, origins and retention
periods recorded after this revision are lost.

Revision ID: f1a3c5e7b9d2
Revises: e6a8c0d2f4b7
"""
from alembic import op
import sqlalchemy as sa

revision = 'f1a3c5e7b9d2'
down_revision = 'e6a8c0d2f4b7'
branch_labels = None
depends_on = None

DOCUMENTS = 'documents'
DISPOSITIONS = 'disposiciones_revision'
METHODS = ('destruida', 'archivada')
ORIGIN_CHECK = ('(origen_externo AND emisor_externo IS NOT NULL AND length(trim(emisor_externo)) > 0) '
                'OR (NOT origen_externo AND emisor_externo IS NULL)')
RETENTION_CHECK = 'conservacion_meses IS NULL OR conservacion_meses > 0'


def upgrade() -> None:
    op.add_column(DOCUMENTS, sa.Column('origen_externo', sa.Boolean(), nullable=False,
                                       server_default=sa.false()))
    op.add_column(DOCUMENTS, sa.Column('emisor_externo', sa.String(length=200), nullable=True))
    op.add_column(DOCUMENTS, sa.Column('conservacion_meses', sa.Integer(), nullable=True))
    with op.batch_alter_table(DOCUMENTS) as batch:
        batch.create_check_constraint('ck_documents_origen_externo', ORIGIN_CHECK)
        batch.create_check_constraint('ck_documents_conservacion_meses', RETENTION_CHECK)

    op.create_table(
        DISPOSITIONS,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('revision_id', sa.Integer(), nullable=False),
        # Mirrors ``models.text_enum``: member names in a VARCHAR(20) with a CHECK.
        sa.Column('metodo', sa.Enum(*METHODS, native_enum=False, length=20,
                                    create_constraint=True,
                                    name='ck_disposiciones_revision_metodo'), nullable=False),
        sa.Column('fecha', sa.Date(), nullable=False),
        sa.Column('persona_id', sa.Integer(), nullable=False),
        sa.Column('nota', sa.Text(), nullable=True),
        # ``RecordMetadataMixin``
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('revision_id', name='uq_disposiciones_revision_revision_id'),
        sa.ForeignKeyConstraint(
            ['revision_id'], ['document_revisions.id'],
            name='fk_disposiciones_revision_revision_id_document_revisions',
            ondelete='RESTRICT', onupdate='RESTRICT'),
        sa.ForeignKeyConstraint(
            ['persona_id'], ['personas.id'],
            name='fk_disposiciones_revision_persona_id_personas', ondelete='RESTRICT'),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
                                  name=f'fk_{DISPOSITIONS}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    )
    op.create_index('ix_disposiciones_revision_persona_id', DISPOSITIONS, ['persona_id'])


def downgrade() -> None:
    op.drop_index('ix_disposiciones_revision_persona_id', table_name=DISPOSITIONS)
    op.drop_table(DISPOSITIONS)
    with op.batch_alter_table(DOCUMENTS) as batch:
        batch.drop_constraint('ck_documents_conservacion_meses', type_='check')
        batch.drop_constraint('ck_documents_origen_externo', type_='check')
    op.drop_column(DOCUMENTS, 'conservacion_meses')
    op.drop_column(DOCUMENTS, 'emisor_externo')
    op.drop_column(DOCUMENTS, 'origen_externo')
