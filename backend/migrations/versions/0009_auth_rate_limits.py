"""Add shared authentication rate-limit counters.

Revision ID: 0009_auth_rate_limits
Revises: 0008_expert_applications
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_auth_rate_limits"
down_revision = "0008_expert_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_rate_limits",
        sa.Column("key_hash", sa.String(length=64), primary_key=True),
        sa.Column("window_start", sa.BigInteger(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_auth_rate_limits_updated_at", "auth_rate_limits", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_rate_limits_updated_at", table_name="auth_rate_limits")
    op.drop_table("auth_rate_limits")
