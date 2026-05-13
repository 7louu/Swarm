"""add in_progress to contentstatus enum

Revision ID: a1b2c3d4e5f6
Revises: 3a68c575c875
Create Date: 2026-04-02 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "3a68c575c875"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE cannot run inside a transaction block
    op.execute("COMMIT")
    op.execute("ALTER TYPE contentstatus ADD VALUE IF NOT EXISTS 'IN_PROGRESS'")


def downgrade() -> None:
    # PostgreSQL does not support removing individual enum values.
    # To fully reverse, you would need to recreate the type without IN_PROGRESS.
    # Leaving as no-op since the value being present is harmless.
    pass
