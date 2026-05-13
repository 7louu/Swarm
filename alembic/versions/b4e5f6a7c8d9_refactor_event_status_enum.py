"""refactor event status enum

Revision ID: b4e5f6a7c8d9
Revises: a1b2c3d4e5f6
Create Date: 2026-04-03 11:28:25.729268

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4e5f6a7c8d9"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Rename old enum, create new one, convert column with value remapping in one step
    op.execute("ALTER TYPE eventstatus RENAME TO eventstatus_old")
    op.execute("CREATE TYPE eventstatus AS ENUM ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'DELETED')")
    op.execute(
        "ALTER TABLE company_event ALTER COLUMN status TYPE eventstatus "
        "USING (CASE status::text "
        "WHEN 'APPROVED' THEN 'COMPLETED' "
        "WHEN 'POSTED' THEN 'COMPLETED' "
        "WHEN 'REJECTED' THEN 'PENDING' "
        "WHEN 'FAILED' THEN 'PENDING' "
        "ELSE status::text "
        "END)::eventstatus"
    )
    op.execute("DROP TYPE eventstatus_old")


def downgrade() -> None:
    # Restore old enum type
    op.execute("ALTER TYPE eventstatus RENAME TO eventstatus_new")
    op.execute(
        "CREATE TYPE eventstatus AS ENUM ("
        "'PENDING', 'APPROVED', 'REJECTED', 'IN_PROGRESS', 'POSTED', 'FAILED', 'DELETED'"
        ")"
    )
    op.execute("UPDATE company_event SET status = 'APPROVED' WHERE status = 'COMPLETED'")
    op.execute("ALTER TABLE company_event ALTER COLUMN status TYPE eventstatus USING status::text::eventstatus")
    op.execute("DROP TYPE eventstatus_new")
