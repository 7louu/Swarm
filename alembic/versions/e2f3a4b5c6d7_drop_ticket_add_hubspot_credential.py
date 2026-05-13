from typing import Sequence, Union

import sqlalchemy as sa
import sqlalchemy_utils

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e2f3a4b5c6d7"
down_revision: Union[str, Sequence[str], None] = "c1d2e3f4a5b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ----- Drop ticket table (now stored in HubSpot) -----
    # Indexes were added in 8cceafdf142d; drop_table cascades to its own
    # indexes but we drop named indexes explicitly for clarity / safety
    # against environments where `IF EXISTS` is required.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "ticket" in inspector.get_table_names():
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("ticket")}
        for idx_name in (
            "ix_ticket_owner_id",
            "ix_ticket_status",
            "ix_ticket_priority",
            "ix_ticket_assigned_to",
        ):
            if idx_name in existing_indexes:
                op.drop_index(idx_name, table_name="ticket")
        op.drop_table("ticket")

    # Drop the now-orphaned enum types so a future migration can re-create
    # them under different names if HubSpot is ever swapped out.
    op.execute("DROP TYPE IF EXISTS ticketstatus")
    op.execute("DROP TYPE IF EXISTS ticketpriority")

    # ----- Create hubspot_credential -----
    op.create_table(
        "hubspot_credential",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "access_token",
            sqlalchemy_utils.types.encrypted.encrypted_type.EncryptedType(),
            nullable=False,
        ),
        sa.Column(
            "refresh_token",
            sqlalchemy_utils.types.encrypted.encrypted_type.EncryptedType(),
            nullable=True,
        ),
        sa.Column("token_expires_at", sa.DateTime(), nullable=False),
        sa.Column("hub_id", sa.String(), nullable=False),
        sa.Column("hub_domain", sa.String(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "hub_id", name="uq_hubspot_credential_user_hub"),
    )
    op.create_index(
        "ix_hubspot_credential_user_id",
        "hubspot_credential",
        ["user_id"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Re-create the ticket table (without owner_id seeding because the
    # original table predates the per-user owner column; a real downgrade
    # would chain through earlier migrations).
    op.drop_index("ix_hubspot_credential_user_id", table_name="hubspot_credential")
    op.drop_table("hubspot_credential")

    op.create_table(
        "ticket",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", name="ticketstatus"),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.Enum("LOW", "MEDIUM", "HIGH", "URGENT", name="ticketpriority"),
            nullable=False,
        ),
        sa.Column("assigned_to", sa.String(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("tags", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["user_account.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ticket_owner_id", "ticket", ["owner_id"])
    op.create_index("ix_ticket_status", "ticket", ["status"])
    op.create_index("ix_ticket_priority", "ticket", ["priority"])
    op.create_index("ix_ticket_assigned_to", "ticket", ["assigned_to"])
