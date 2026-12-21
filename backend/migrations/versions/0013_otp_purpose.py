"""Add OTP purpose to separate phone verification and password reset challenges.

Revision ID: 0013_otp_purpose
Revises: 0012_merge_heads
"""
from alembic import op
import sqlalchemy as sa

revision = "0013_otp_purpose"
down_revision = "0012_merge_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "phone_verification_challenges",
        sa.Column(
            "purpose",
            sa.String(length=32),
            nullable=False,
            server_default="phone_verification",
        ),
    )
    op.create_index(
        "ix_phone_verification_challenges_purpose_created",
        "phone_verification_challenges",
        ["purpose", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_phone_verification_challenges_purpose_created",
        table_name="phone_verification_challenges",
    )
    op.drop_column("phone_verification_challenges", "purpose")
