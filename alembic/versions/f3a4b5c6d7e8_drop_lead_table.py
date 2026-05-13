"""drop lead table (migrated to HubSpot Contacts)

Revision ID: f3a4b5c6d7e8
Revises: e2f3a4b5c6d7
Create Date: 2026-05-05 11:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3a4b5c6d7e8"
down_revision: Union[str, Sequence[str], None] = "e2f3a4b5c6d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop the lead table; HubSpot Contacts is now the source of truth."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "lead" in inspector.get_table_names():
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("lead")}
        for idx_name in (
            "ix_lead_owner_id",
            "ix_lead_email",
            "ix_lead_source",
            "ix_lead_status",
        ):
            if idx_name in existing_indexes:
                op.drop_index(idx_name, table_name="lead")
        op.drop_table("lead")

    op.execute("DROP TYPE IF EXISTS leadstatus")
    op.execute("DROP TYPE IF EXISTS leadsource")


def downgrade() -> None:
    """Re-create the lead table (without per-user data; rebuild from HubSpot if needed)."""
    op.create_table(
        "lead",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("company", sa.String(), nullable=True),
        sa.Column("linkedin_url", sa.String(), nullable=True),
        sa.Column("phone", sa.String(), nullable=True),
        sa.Column(
            "source",
            sa.Enum("LNKD", "WEB", "REF", "EVT", "OTH", name="leadsource"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("NEW", "CONTACTED", "QUALIFIED", "CONVERTED", "LOST", name="leadstatus"),
            nullable=False,
        ),
        sa.Column("notes", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["user_account.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lead_owner_id", "lead", ["owner_id"])
    op.create_index("ix_lead_email", "lead", ["email"])
    op.create_index("ix_lead_source", "lead", ["source"])
    op.create_index("ix_lead_status", "lead", ["status"])
