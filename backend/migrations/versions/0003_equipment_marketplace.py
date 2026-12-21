"""Add equipment listings and booking requests.

Revision ID: 0003_equipment_marketplace
Revises: 0002_auth_sessions
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_equipment_marketplace"
down_revision = "0002_auth_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "equipment_listings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_unit", sa.String(length=12), nullable=False),
        sa.Column("condition", sa.String(length=40), nullable=True),
        sa.Column("service_village", sa.String(length=120), nullable=False),
        sa.Column("service_mandal", sa.String(length=120), nullable=False),
        sa.Column("service_district", sa.String(length=120), nullable=False),
        sa.Column("service_state", sa.String(length=120), nullable=False),
        sa.Column("load_capacity_kg", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "category IN ('tractor', 'rotavator', 'tiller', 'cultivator', 'seed_drill', 'sprayer', 'harvester', 'plough', 'trailer', 'other')",
            name="ck_equipment_listings_category",
        ),
        sa.CheckConstraint("price_unit IN ('hour', 'acre', 'day', 'trip')", name="ck_equipment_listings_price_unit"),
        sa.CheckConstraint("price_amount > 0", name="ck_equipment_listings_price_positive"),
        sa.CheckConstraint("status IN ('active', 'paused', 'unavailable')", name="ck_equipment_listings_status"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_equipment_listings_search",
        "equipment_listings",
        ["status", "category", "service_district", "service_state"],
    )
    op.create_index("ix_equipment_listings_owner_created", "equipment_listings", ["owner_id", "created_at"])

    op.create_table(
        "equipment_bookings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("listing_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("farmer_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("decision_note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('requested', 'accepted', 'rejected', 'cancelled', 'completed')",
            name="ck_equipment_bookings_status",
        ),
        sa.CheckConstraint("end_date >= start_date", name="ck_equipment_bookings_date_order"),
        sa.ForeignKeyConstraint(["listing_id"], ["equipment_listings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farmer_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "farmer_id", "idempotency_key",
            name="uq_equipment_booking_farmer_idempotency",
        ),
    )
    op.create_index(
        "ix_equipment_bookings_listing_dates",
        "equipment_bookings",
        ["listing_id", "status", "start_date", "end_date"],
    )
    op.create_index("ix_equipment_bookings_farmer_created", "equipment_bookings", ["farmer_id", "created_at"])
    op.create_index("ix_equipment_bookings_owner_created", "equipment_bookings", ["owner_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_equipment_bookings_owner_created", table_name="equipment_bookings")
    op.drop_index("ix_equipment_bookings_farmer_created", table_name="equipment_bookings")
    op.drop_index("ix_equipment_bookings_listing_dates", table_name="equipment_bookings")
    op.drop_table("equipment_bookings")
    op.drop_index("ix_equipment_listings_owner_created", table_name="equipment_listings")
    op.drop_index("ix_equipment_listings_search", table_name="equipment_listings")
    op.drop_table("equipment_listings")
