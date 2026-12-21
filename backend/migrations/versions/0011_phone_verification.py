"""Add short-lived phone verification challenges.

Revision ID: 0011_phone_verification
Revises: 0010_audit_logs
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_phone_verification"
down_revision = "0010_audit_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "phone_verification_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=False),
        sa.Column("otp_digest", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_phone_verification_challenges_user_id", "phone_verification_challenges", ["user_id"])
    op.create_index(
        "ix_phone_verification_challenges_user_created",
        "phone_verification_challenges", ["user_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_phone_verification_challenges_user_created", table_name="phone_verification_challenges")
    op.drop_index("ix_phone_verification_challenges_user_id", table_name="phone_verification_challenges")
    op.drop_table("phone_verification_challenges")
