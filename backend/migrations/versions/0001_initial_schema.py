"""Create the first Smart Agriculture data model.

Revision ID: 0001_initial_schema
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("account_status", sa.String(length=20), nullable=False),
        sa.Column("is_phone_verified", sa.Boolean(), nullable=False),
        sa.Column("is_email_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('farmer', 'owner', 'expert', 'admin')", name="ck_users_role"),
        sa.CheckConstraint("account_status IN ('pending', 'active', 'suspended', 'closed')", name="ck_users_account_status"),
    )
    op.create_index("ix_users_phone_number", "users", ["phone_number"], unique=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "farmer_profiles",
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("preferred_language", sa.String(length=10), nullable=False),
        sa.Column("consent_to_terms_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "owner_profiles",
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("service_village", sa.String(length=120), nullable=True),
        sa.Column("service_mandal", sa.String(length=120), nullable=True),
        sa.Column("service_district", sa.String(length=120), nullable=True),
        sa.Column("service_state", sa.String(length=120), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "expert_profiles",
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("specialization", sa.String(length=160), nullable=True),
        sa.Column("qualification", sa.String(length=200), nullable=True),
        sa.Column("verification_status", sa.String(length=20), nullable=False),
        sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("verification_status IN ('pending', 'verified', 'rejected', 'expired', 'revoked')", name="ck_expert_profiles_verification_status"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "plots",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("farmer_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("plot_name", sa.String(length=120), nullable=True),
        sa.Column("soil_type", sa.String(length=20), nullable=False),
        sa.Column("water_source", sa.String(length=20), nullable=False),
        sa.Column("village", sa.String(length=120), nullable=False),
        sa.Column("mandal", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("soil_type IN ('red', 'black', 'sandy', 'red_sandy', 'clay', 'other')", name="ck_plots_soil_type"),
        sa.CheckConstraint("water_source IN ('borewell', 'canal', 'rainwater', 'river', 'lake_pond', 'other')", name="ck_plots_water_source"),
        sa.ForeignKeyConstraint(["farmer_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_plots_farmer_created", "plots", ["farmer_id", "created_at"])

    op.create_table(
        "crop_cycles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("plot_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("crop_name", sa.String(length=100), nullable=False),
        sa.Column("variety", sa.String(length=120), nullable=True),
        sa.Column("season", sa.String(length=20), nullable=False),
        sa.Column("cultivation_date", sa.Date(), nullable=False),
        sa.Column("expected_harvest_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("season IN ('kharif', 'rabi', 'zaid', 'perennial', 'other')", name="ck_crop_cycles_season"),
        sa.CheckConstraint("status IN ('planned', 'active', 'harvested', 'cancelled')", name="ck_crop_cycles_status"),
        sa.CheckConstraint("expected_harvest_date IS NULL OR expected_harvest_date >= cultivation_date", name="ck_crop_cycles_harvest_after_start"),
        sa.ForeignKeyConstraint(["plot_id"], ["plots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_crop_cycles_plot_status", "crop_cycles", ["plot_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_crop_cycles_plot_status", table_name="crop_cycles")
    op.drop_table("crop_cycles")
    op.drop_index("ix_plots_farmer_created", table_name="plots")
    op.drop_table("plots")
    op.drop_table("expert_profiles")
    op.drop_table("owner_profiles")
    op.drop_table("farmer_profiles")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_phone_number", table_name="users")
    op.drop_table("users")
