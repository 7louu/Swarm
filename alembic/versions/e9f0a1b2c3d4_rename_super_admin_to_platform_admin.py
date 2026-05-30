"""rename super_admin to platform_admin in userrole enum

Revision ID: e9f0a1b2c3d4
Revises: a2b3c4d5e6f7
Create Date: 2026-05-30 14:39:14

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "e9f0a1b2c3d4"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE userrole RENAME VALUE 'SUPER_ADMIN' TO 'PLATFORM_ADMIN'")


def downgrade() -> None:
    op.execute("ALTER TYPE userrole RENAME VALUE 'PLATFORM_ADMIN' TO 'SUPER_ADMIN'")
