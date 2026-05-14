"""migrate_encrypted_type_to_string_encrypted_type

Revision ID: f9853dae42ed
Revises: c3d4e5f6a7b8, f3a4b5c6d7e8
Create Date: 2026-05-14 17:47:53.336404

Migrates access_token and refresh_token columns on linkedin_credential,
hubspot_credential, and jira_credential from BYTEA (EncryptedType default)
to TEXT (StringEncryptedType). Safe to run on empty tables (pre-deployment).
Any existing encrypted rows will have their token columns cleared; OAuth users
must reconnect their integrations after this migration.
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f9853dae42ed"
down_revision: Union[str, Sequence[str], None] = ("c3d4e5f6a7b8", "f3a4b5c6d7e8")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = (
    "linkedin_credential",
    "hubspot_credential",
    "jira_credential",
)


def upgrade() -> None:
    for table in _TABLES:
        # Drop BYTEA columns; recreate as TEXT.
        # access_token is NOT NULL — use a temporary server_default so the
        # ADD COLUMN succeeds even if the table has stray rows, then drop it.
        op.drop_column(table, "access_token")
        op.drop_column(table, "refresh_token")
        op.add_column(
            table,
            sa.Column(
                "access_token",
                sa.Text(),
                nullable=False,
                server_default=sa.text("''"),
            ),
        )
        op.alter_column(table, "access_token", server_default=None)
        op.add_column(
            table,
            sa.Column("refresh_token", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    import sqlalchemy_utils

    for table in _TABLES:
        op.drop_column(table, "access_token")
        op.drop_column(table, "refresh_token")
        op.add_column(
            table,
            sa.Column(
                "access_token",
                sqlalchemy_utils.types.encrypted.encrypted_type.EncryptedType(),
                nullable=False,
                server_default=sa.text("''"),
            ),
        )
        op.alter_column(table, "access_token", server_default=None)
        op.add_column(
            table,
            sa.Column(
                "refresh_token",
                sqlalchemy_utils.types.encrypted.encrypted_type.EncryptedType(),
                nullable=True,
            ),
        )
