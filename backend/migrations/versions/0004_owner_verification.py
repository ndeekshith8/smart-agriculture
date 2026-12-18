"""Add owner application and verification fields.

Revision ID: 0004_owner_verification
Revises: 0003_equipment_marketplace
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_owner_verification"
down_revision = "0003_equipment_marketplace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("owner_profiles", sa.Column("business_name", sa.String(length=160), nullable=True))
    op.add_column("owner_profiles", sa.Column("preferred_language", sa.String(length=10), nullable=False, server_default="te"))
    op.add_column("owner_profiles", sa.Column("consent_to_terms_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "owner_profiles",
        sa.Column("owner_type", sa.String(length=20), nullable=False, server_default="individual"),
    )
    op.add_column("owner_profiles", sa.Column("registration_reference", sa.String(length=100), nullable=True))
    op.add_column(
        "owner_profiles",
        sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="pending"),
    )
    op.add_column("owner_profiles", sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("owner_profiles", sa.Column("verification_note", sa.String(length=500), nullable=True))
    op.add_column("owner_profiles", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("owner_profiles", sa.Column("reviewed_by", sa.Uuid(as_uuid=True), nullable=True))
    op.create_check_constraint(
        "ck_owner_profiles_owner_type",
        "owner_profiles",
        "owner_type IN ('individual', 'business', 'cooperative')",
    )
    op.create_check_constraint(
        "ck_owner_profiles_verification_status",
        "owner_profiles",
        "verification_status IN ('pending', 'verified', 'rejected', 'expired', 'revoked')",
    )
    op.create_foreign_key(
        "fk_owner_profiles_reviewed_by_users",
        "owner_profiles",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_owner_profiles_reviewed_by_users", "owner_profiles", type_="foreignkey")
    op.drop_constraint("ck_owner_profiles_verification_status", "owner_profiles", type_="check")
    op.drop_constraint("ck_owner_profiles_owner_type", "owner_profiles", type_="check")
    op.drop_column("owner_profiles", "reviewed_by")
    op.drop_column("owner_profiles", "reviewed_at")
    op.drop_column("owner_profiles", "verification_note")
    op.drop_column("owner_profiles", "verification_expires_at")
    op.drop_column("owner_profiles", "verification_status")
    op.drop_column("owner_profiles", "registration_reference")
    op.drop_column("owner_profiles", "owner_type")
    op.drop_column("owner_profiles", "consent_to_terms_at")
    op.drop_column("owner_profiles", "preferred_language")
    op.drop_column("owner_profiles", "business_name")
