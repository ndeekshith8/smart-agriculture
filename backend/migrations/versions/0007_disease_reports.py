"""Add private crop disease reports.

Revision ID: 0007_disease_reports
Revises: 0006_market_prices
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_disease_reports"
down_revision = "0006_market_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "disease_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("farmer_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("crop_cycle_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("image_storage_key", sa.String(length=80), nullable=False),
        sa.Column("image_mime_type", sa.String(length=40), server_default="image/jpeg", nullable=False),
        sa.Column("farmer_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="submitted", nullable=False),
        sa.Column("ai_status", sa.String(length=20), server_default="not_configured", nullable=False),
        sa.Column("ai_prediction", sa.String(length=160), nullable=True),
        sa.Column("ai_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("ai_model_version", sa.String(length=80), nullable=True),
        sa.Column("expert_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("expert_notes", sa.Text(), nullable=True),
        sa.Column("expert_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('submitted', 'under_review', 'resolved', 'closed')",
            name="ck_disease_reports_status",
        ),
        sa.CheckConstraint(
            "ai_status IN ('not_configured', 'queued', 'completed', 'uncertain', 'failed')",
            name="ck_disease_reports_ai_status",
        ),
        sa.CheckConstraint(
            "ai_confidence IS NULL OR (ai_confidence >= 0 AND ai_confidence <= 1)",
            name="ck_disease_reports_ai_confidence",
        ),
        sa.ForeignKeyConstraint(["farmer_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["crop_cycle_id"], ["crop_cycles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["expert_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("image_storage_key"),
    )
    op.create_index(
        "ix_disease_reports_farmer_created",
        "disease_reports",
        ["farmer_id", "created_at"],
    )
    op.create_index(
        "ix_disease_reports_cycle_created",
        "disease_reports",
        ["crop_cycle_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_disease_reports_cycle_created", table_name="disease_reports")
    op.drop_index("ix_disease_reports_farmer_created", table_name="disease_reports")
    op.drop_table("disease_reports")
