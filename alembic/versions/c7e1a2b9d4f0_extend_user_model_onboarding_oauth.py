"""extend user model with onboarding and oauth fields

Revision ID: c7e1a2b9d4f0
Revises: 18718824defb
Create Date: 2026-04-22 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7e1a2b9d4f0"
down_revision: Union[str, Sequence[str], None] = "18718824defb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


primary_use_case_enum = sa.Enum(
    "SUPPORT",
    "SALES",
    "PROJECT_MANAGEMENT",
    "MARKETING",
    "ALL",
    name="primaryusecase",
)
auth_provider_enum = sa.Enum("LOCAL", "GOOGLE", name="authprovider")


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # Create new enum types
    primary_use_case_enum.create(bind, checkfirst=True)
    auth_provider_enum.create(bind, checkfirst=True)

    # password_hash becomes nullable to support OAuth-only users
    op.alter_column("user_account", "password_hash", existing_type=sa.String(), nullable=True)

    # Add new columns with server_default so existing rows get valid values
    op.add_column(
        "user_account",
        sa.Column("avatar_seed", sa.String(), nullable=False, server_default=""),
    )
    op.add_column(
        "user_account",
        sa.Column("avatar_style", sa.String(), nullable=False, server_default="avataaars"),
    )
    op.add_column(
        "user_account",
        sa.Column("primary_use_case", primary_use_case_enum, nullable=True),
    )
    op.add_column(
        "user_account",
        sa.Column(
            "onboarding_completed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "user_account",
        sa.Column(
            "onboarding_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.add_column(
        "user_account",
        sa.Column(
            "auth_provider",
            auth_provider_enum,
            nullable=False,
            server_default="LOCAL",
        ),
    )
    op.add_column(
        "user_account",
        sa.Column(
            "google_linked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "user_account",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    # Existing super-admin accounts predate onboarding and email verification,
    # mark them as completed so they bypass the onboarding flow.
    op.execute("UPDATE user_account SET email_verified = true, onboarding_completed = true WHERE role = 'SUPER_ADMIN'")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("user_account", "email_verified")
    op.drop_column("user_account", "google_linked")
    op.drop_column("user_account", "auth_provider")
    op.drop_column("user_account", "onboarding_version")
    op.drop_column("user_account", "onboarding_completed")
    op.drop_column("user_account", "primary_use_case")
    op.drop_column("user_account", "avatar_style")
    op.drop_column("user_account", "avatar_seed")

    op.alter_column("user_account", "password_hash", existing_type=sa.String(), nullable=False)

    bind = op.get_bind()
    auth_provider_enum.drop(bind, checkfirst=True)
    primary_use_case_enum.drop(bind, checkfirst=True)
