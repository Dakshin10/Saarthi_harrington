"""Family Link: caregiver relation, language and one-shot connected notice."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_family_link_profile"
down_revision = "0007_safety_events"
branch_labels = None
depends_on = None


def _create_households_if_missing() -> None:
    """family_households predates Alembic (made by init_db's create_all), so no earlier
    migration creates it. On a fresh database, create it here with its pre-0008 columns."""
    if sa.inspect(op.get_bind()).has_table("family_households"):
        return
    op.create_table(
        "family_households",
        sa.Column("family_id", sa.String(64), primary_key=True),
        sa.Column("install_id", sa.String(64), nullable=False),
        sa.Column("elder_name", sa.String(64), nullable=False),
        sa.Column("caregiver_name", sa.String(64), nullable=True),
        sa.Column("pairing_code", sa.String(12), nullable=True),
        sa.Column("pairing_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("caregiver_token_hash", sa.String(64), nullable=True),
        sa.Column("consent_family_status", sa.Boolean(), nullable=True),
        sa.Column("pending_poke_label", sa.String(64), nullable=True),
        sa.Column("pending_poke_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_family_households_install_id", "family_households", ["install_id"], unique=True
    )


def upgrade() -> None:
    _create_households_if_missing()
    op.add_column("family_households", sa.Column("caregiver_relation", sa.String(24)))
    op.add_column("family_households", sa.Column("caregiver_lang", sa.String(4)))
    op.add_column(
        "family_households",
        sa.Column(
            "connected_notice_pending", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("family_households", "connected_notice_pending")
    op.drop_column("family_households", "caregiver_lang")
    op.drop_column("family_households", "caregiver_relation")
