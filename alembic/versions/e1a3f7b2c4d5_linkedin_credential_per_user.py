"""linkedin credential per-user

Revision ID: e1a3f7b2c4d5
Revises: 89145ffec86c
Create Date: 2026-04-24 10:00:00.000000

Upgrade linkedin_credential from a singleton/admin-only table to a per-user
table. Each Swarm user owns their own row. DB is effectively empty (L3
decision), so no backfill is performed.
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e1a3f7b2c4d5"
down_revision: Union[str, Sequence[str], None] = "89145ffec86c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # Empty-table invariant: this migration assumes no pre-existing rows.
    # If any row exists, fail loudly so the dev/operator resolves it
    # (e.g. by truncating) rather than silently orphaning credentials.
    row_count = bind.execute(sa.text("SELECT COUNT(*) FROM linkedin_credential")).scalar()
    if row_count and row_count > 0:
        raise RuntimeError(
            f"linkedin_credential has {row_count} rows but the per-user migration "
            "expects an empty table. Truncate it (rows are re-obtainable via OAuth) "
            "or write a custom backfill."
        )

    # Drop the old global unique on linkedin_user_id (from be0072c821ec).
    op.drop_constraint("linkedin_credential_linkedin_user_id_key", "linkedin_credential", type_="unique")

    # Add user_id FK. Nullable on add so the ALTER can run on an empty table,
    # then tighten to NOT NULL.
    op.add_column("linkedin_credential", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.alter_column("linkedin_credential", "user_id", existing_type=sa.Uuid(), nullable=False)

    op.create_foreign_key(
        "fk_linkedin_credential_user_id_user_account",
        "linkedin_credential",
        "user_account",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_linkedin_credential_user_id",
        "linkedin_credential",
        ["user_id"],
    )
    op.create_unique_constraint(
        "uq_linkedin_credential_user_linkedin_user",
        "linkedin_credential",
        ["user_id", "linkedin_user_id"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "uq_linkedin_credential_user_linkedin_user",
        "linkedin_credential",
        type_="unique",
    )
    op.drop_index("ix_linkedin_credential_user_id", table_name="linkedin_credential")
    op.drop_constraint(
        "fk_linkedin_credential_user_id_user_account",
        "linkedin_credential",
        type_="foreignkey",
    )
    op.drop_column("linkedin_credential", "user_id")
    op.create_unique_constraint(
        "linkedin_credential_linkedin_user_id_key",
        "linkedin_credential",
        ["linkedin_user_id"],
    )
