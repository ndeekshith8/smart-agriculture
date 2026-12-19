"""Add transport listings and bookings.

Revision ID: 0005_transport_marketplace
Revises: 0004_owner_verification
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_transport_marketplace"
down_revision = "0004_owner_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transport_listings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vehicle_type", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_unit", sa.String(length=12), nullable=False),
        sa.Column("load_capacity_kg", sa.Integer(), nullable=False),
        sa.Column("service_village", sa.String(length=120), nullable=False),
        sa.Column("service_mandal", sa.String(length=120), nullable=False),
        sa.Column("service_district", sa.String(length=120), nullable=False),
        sa.Column("service_state", sa.String(length=120), nullable=False),
        sa.Column("registration_status", sa.String(length=20), nullable=False),
        sa.Column("insurance_status", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "vehicle_type IN ('tractor_trolley', 'pickup', 'mini_truck', 'truck', 'other')",
            name="ck_transport_listings_vehicle_type",
        ),
        sa.CheckConstraint("price_unit IN ('trip', 'tonne')", name="ck_transport_listings_price_unit"),
        sa.CheckConstraint("price_amount > 0", name="ck_transport_listings_price_positive"),
        sa.CheckConstraint("load_capacity_kg > 0", name="ck_transport_listings_capacity_positive"),
        sa.CheckConstraint(
            "registration_status IN ('not_provided', 'submitted', 'verified', 'rejected')",
            name="ck_transport_listings_registration_status",
        ),
        sa.CheckConstraint(
            "insurance_status IN ('not_provided', 'submitted', 'verified', 'rejected')",
            name="ck_transport_listings_insurance_status",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'paused', 'unavailable')",
            name="ck_transport_listings_status",
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_transport_listings_search",
        "transport_listings",
        ["status", "vehicle_type", "service_district", "service_state"],
    )
    op.create_index(
        "ix_transport_listings_owner_created",
        "transport_listings",
        ["owner_id", "created_at"],
    )

    op.create_table(
        "transport_bookings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("listing_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("farmer_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("pickup_date", sa.Date(), nullable=False),
        sa.Column("pickup_village", sa.String(length=120), nullable=False),
        sa.Column("pickup_mandal", sa.String(length=120), nullable=False),
        sa.Column("pickup_district", sa.String(length=120), nullable=False),
        sa.Column("pickup_state", sa.String(length=120), nullable=False),
        sa.Column("destination_village", sa.String(length=120), nullable=False),
        sa.Column("destination_mandal", sa.String(length=120), nullable=False),
        sa.Column("destination_district", sa.String(length=120), nullable=False),
        sa.Column("destination_state", sa.String(length=120), nullable=False),
        sa.Column("load_description", sa.String(length=200), nullable=False),
        sa.Column("load_weight_kg", sa.Integer(), nullable=False),
        sa.Column("price_amount_snapshot", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_unit_snapshot", sa.String(length=12), nullable=False),
        sa.Column("estimated_charge", sa.Numeric(12, 2), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("decision_note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('requested', 'accepted', 'rejected', 'cancelled', 'completed')",
            name="ck_transport_bookings_status",
        ),
        sa.CheckConstraint("load_weight_kg > 0", name="ck_transport_bookings_load_positive"),
        sa.ForeignKeyConstraint(["listing_id"], ["transport_listings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farmer_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "farmer_id", "idempotency_key",
            name="uq_transport_booking_farmer_idempotency",
        ),
    )
    op.create_index(
        "ix_transport_bookings_listing_date",
        "transport_bookings",
        ["listing_id", "status", "pickup_date"],
    )
    op.create_index(
        "ix_transport_bookings_farmer_created",
        "transport_bookings",
        ["farmer_id", "created_at"],
    )
    op.create_index(
        "ix_transport_bookings_owner_created",
        "transport_bookings",
        ["owner_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_transport_bookings_owner_created", table_name="transport_bookings")
    op.drop_index("ix_transport_bookings_farmer_created", table_name="transport_bookings")
    op.drop_index("ix_transport_bookings_listing_date", table_name="transport_bookings")
    op.drop_table("transport_bookings")
    op.drop_index("ix_transport_listings_owner_created", table_name="transport_listings")
    op.drop_index("ix_transport_listings_search", table_name="transport_listings")
    op.drop_table("transport_listings")
