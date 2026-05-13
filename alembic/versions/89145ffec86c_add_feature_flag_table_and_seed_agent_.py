"""add feature_flag table and seed agent flags

Revision ID: 89145ffec86c
Revises: d8f2b3c0a5e1
Create Date: 2026-04-22 23:30:54.595646

"""

from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "89145ffec86c"
down_revision: Union[str, Sequence[str], None] = "d8f2b3c0a5e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


AGENT_FLAGS = [
    ("agent_tech_support", "Enable the tech support agent"),
    ("agent_sales", "Enable the sales agent"),
    ("agent_project_manager", "Enable the project manager agent"),
    ("agent_marketing", "Enable the marketing agent"),
]


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "feature_flag",
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("NOW()"), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )

    feature_flag_table = sa.table(
        "feature_flag",
        sa.column("key", sa.String),
        sa.column("enabled", sa.Boolean),
        sa.column("description", sa.String),
    )
    op.bulk_insert(
        feature_flag_table,
        [{"key": key, "enabled": True, "description": desc} for key, desc in AGENT_FLAGS],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("feature_flag")
