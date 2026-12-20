"""Merge booking contact consent and phone verification migration heads.

Revision ID: 0012_merge_booking_and_phone_verification
Revises: 0011_booking_contact_consent, 0011_phone_verification
"""
revision = "0012_merge_booking_and_phone_verification"
down_revision = ("0011_booking_contact_consent", "0011_phone_verification")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
