"""Add expert application details and report sharing consent.

Revision ID: 0008_expert_applications
Revises: 0007_disease_reports
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_expert_applications"
down_revision = "0007_disease_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("expert_profiles", sa.Column("institution", sa.String(length=160), nullable=True))
    op.add_column(
        "expert_profiles",
        sa.Column("professional_registration_number", sa.String(length=100), nullable=True),
    )
    op.add_column("expert_profiles", sa.Column("service_district", sa.String(length=120), nullable=True))
    op.add_column("expert_profiles", sa.Column("service_state", sa.String(length=120), nullable=True))
    op.add_column(
        "expert_profiles",
        sa.Column("preferred_language", sa.String(length=10), server_default="te", nullable=False),
    )
    op.add_column(
        "expert_profiles",
        sa.Column("consent_to_terms_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("expert_profiles", sa.Column("verification_note", sa.String(length=500), nullable=True))
    op.add_column("expert_profiles", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("expert_profiles", sa.Column("reviewed_by", sa.Uuid(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_expert_profiles_reviewed_by_users",
        "expert_profiles",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "disease_reports",
        sa.Column("consent_to_expert_review", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("disease_reports", "consent_to_expert_review")
    op.drop_constraint("fk_expert_profiles_reviewed_by_users", "expert_profiles", type_="foreignkey")
    op.drop_column("expert_profiles", "reviewed_by")
    op.drop_column("expert_profiles", "reviewed_at")
    op.drop_column("expert_profiles", "verification_note")
    op.drop_column("expert_profiles", "consent_to_terms_at")
    op.drop_column("expert_profiles", "preferred_language")
    op.drop_column("expert_profiles", "service_state")
    op.drop_column("expert_profiles", "service_district")
    op.drop_column("expert_profiles", "professional_registration_number")
    op.drop_column("expert_profiles", "institution")
