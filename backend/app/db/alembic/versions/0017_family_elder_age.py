"""The elder's age, asked at phone onboarding and shown to the family."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017_family_elder_age"
down_revision = "0016_family_setup_steps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("family_households", sa.Column("elder_age", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("family_households", "elder_age")
