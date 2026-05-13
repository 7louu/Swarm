"""add owner_id fk to artifact tables

Revision ID: d8f2b3c0a5e1
Revises: c7e1a2b9d4f0
Create Date: 2026-04-22 10:10:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d8f2b3c0a5e1"
down_revision: Union[str, Sequence[str], None] = "c7e1a2b9d4f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = ("ticket", "lead", "project", "task", "content_draft", "company_event")


def upgrade() -> None:
    """Upgrade schema.

    Adds owner_id as a FK to user_account on each artifact table.
    Strategy: add the column nullable, backfill any pre-existing rows to the
    first super-admin, then enforce NOT NULL and the FK constraint. This keeps
    the migration safe if the dev DB still has legacy rows, while matching the
    intended post-migration invariant (owner_id is required).
    """
    bind = op.get_bind()

    fallback_owner = bind.execute(
        sa.text("SELECT id FROM user_account WHERE role = 'SUPER_ADMIN' ORDER BY created_at LIMIT 1")
    ).scalar()

    for table in TABLES:
        op.add_column(table, sa.Column("owner_id", sa.Uuid(), nullable=True))

        row_count = bind.execute(sa.text(f"SELECT COUNT(*) FROM {table}")).scalar()
        if row_count and row_count > 0:
            if fallback_owner is None:
                raise RuntimeError(
                    f"Cannot backfill owner_id on '{table}' ({row_count} rows): "
                    "no SUPER_ADMIN user exists. Create one first via "
                    "`swarm db create-super-admin` or truncate the table."
                )
            bind.execute(
                sa.text(f"UPDATE {table} SET owner_id = :owner WHERE owner_id IS NULL"),
                {"owner": fallback_owner},
            )

        op.alter_column(table, "owner_id", existing_type=sa.Uuid(), nullable=False)
        op.create_foreign_key(
            f"fk_{table}_owner_id_user_account",
            table,
            "user_account",
            ["owner_id"],
            ["id"],
        )
        op.create_index(
            op.f(f"ix_{table}_owner_id"),
            table,
            ["owner_id"],
            unique=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    for table in TABLES:
        op.drop_index(op.f(f"ix_{table}_owner_id"), table_name=table)
        op.drop_constraint(f"fk_{table}_owner_id_user_account", table, type_="foreignkey")
        op.drop_column(table, "owner_id")
