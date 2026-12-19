"""Add sourced market price records.

Revision ID: 0006_market_prices
Revises: 0005_transport_marketplace
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_market_prices"
down_revision = "0005_transport_marketplace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_prices",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("crop_name", sa.String(length=100), nullable=False),
        sa.Column("variety", sa.String(length=120), nullable=True),
        sa.Column("grade", sa.String(length=80), nullable=True),
        sa.Column("market_name", sa.String(length=160), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("min_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("max_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("modal_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_unit", sa.String(length=20), server_default="quintal", nullable=False),
        sa.Column("published_on", sa.Date(), nullable=False),
        sa.Column("source_name", sa.String(length=30), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("min_price > 0", name="ck_market_prices_min_positive"),
        sa.CheckConstraint("max_price >= min_price", name="ck_market_prices_max_gte_min"),
        sa.CheckConstraint(
            "modal_price >= min_price AND modal_price <= max_price",
            name="ck_market_prices_modal_range",
        ),
        sa.CheckConstraint(
            "source_name IN ('AGMARKNET', 'eNAM', 'other')",
            name="ck_market_prices_source",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_prices_crop_date", "market_prices", ["crop_name", "published_on"])
    op.create_index(
        "ix_market_prices_location_date",
        "market_prices",
        ["state", "district", "published_on"],
    )


def downgrade() -> None:
    op.drop_index("ix_market_prices_location_date", table_name="market_prices")
    op.drop_index("ix_market_prices_crop_date", table_name="market_prices")
    op.drop_table("market_prices")
