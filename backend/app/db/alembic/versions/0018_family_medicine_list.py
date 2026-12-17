"""The phone's saved medicine reminders, as last reported, for the family's medicine list."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018_family_medicine_list"
down_revision = "0017_family_elder_age"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("family_households", sa.Column("medicine_list", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("family_households", "medicine_list")
