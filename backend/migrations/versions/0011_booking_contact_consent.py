"""Add mutual contact-sharing consent to bookings.

Revision ID: 0011_booking_contact_consent
Revises: 0010_audit_logs
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_booking_contact_consent"
down_revision = "0010_audit_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "equipment_bookings",
        sa.Column("farmer_contact_consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "equipment_bookings",
        sa.Column("owner_contact_consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "transport_bookings",
        sa.Column("farmer_contact_consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "transport_bookings",
        sa.Column("owner_contact_consent_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("transport_bookings", "owner_contact_consent_at")
    op.drop_column("transport_bookings", "farmer_contact_consent_at")
    op.drop_column("equipment_bookings", "owner_contact_consent_at")
    op.drop_column("equipment_bookings", "farmer_contact_consent_at")
