"""Company data and outgoing mail server of the installation (company-settings).

One row per installation (``id`` is always 1), written in «Administración ›
Configuración»: the company data, the logo's stored name and media type, and
the outgoing mail server, with the password encrypted. The table starts empty,
so mail keeps using the settings of the code and the environment until an
administrator saves a server.

Additive only. The downgrade drops the table: the saved company data and mail
settings are lost (the logo file stays in the document storage directory).

Revision ID: d7f9b1c3e5a8
Revises: b3d5f7a9c1e6
"""
from alembic import op
import sqlalchemy as sa

revision = 'd7f9b1c3e5a8'
down_revision = 'b3d5f7a9c1e6'
branch_labels = None
depends_on = None

TABLE = 'configuracion_organizacion'


def _metadata(table):
    return [
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
        sa.Column('created_by_id', sa.Integer()),
        sa.Column('updated_by_id', sa.Integer()),
        *(sa.ForeignKeyConstraint([column], ['users.id'],
            name=f'fk_{table}_{column}_users', ondelete='SET NULL')
          for column in ('created_by_id', 'updated_by_id')),
    ]


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column('razon_social', sa.String(200)),
        sa.Column('nombre_comercial', sa.String(200)),
        sa.Column('nif', sa.String(20)),
        sa.Column('direccion', sa.String(300)),
        sa.Column('codigo_postal', sa.String(10)),
        sa.Column('localidad', sa.String(120)),
        sa.Column('provincia', sa.String(120)),
        sa.Column('pais', sa.String(120)),
        sa.Column('telefono', sa.String(40)),
        sa.Column('email', sa.String(255)),
        sa.Column('web', sa.String(255)),
        sa.Column('logo_archivo', sa.String(64)),
        sa.Column('logo_tipo', sa.String(20)),
        sa.Column('smtp_servidor', sa.String(253)),
        sa.Column('smtp_puerto', sa.Integer()),
        sa.Column('smtp_seguridad', sa.Enum('starttls', 'ssl', 'ninguna', native_enum=False,
                  length=20, create_constraint=True,
                  name='ck_configuracion_organizacion_seguridad')),
        sa.Column('smtp_usuario', sa.String(255)),
        sa.Column('smtp_password_cifrada', sa.Text()),
        sa.Column('smtp_clave_cambiada_en', sa.DateTime(timezone=True)),
        sa.Column('remitente_email', sa.String(255)),
        sa.Column('remitente_nombre', sa.String(120)),
        sa.CheckConstraint('id = 1', name='ck_configuracion_organizacion_unica'),
        sa.CheckConstraint('smtp_puerto IS NULL OR (smtp_puerto >= 1 AND smtp_puerto <= 65535)',
                           name='ck_configuracion_organizacion_puerto'),
        *_metadata(TABLE),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
