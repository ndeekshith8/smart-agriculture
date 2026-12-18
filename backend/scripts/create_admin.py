"""Create the first administrator account after database migrations have run.

Run from the backend directory:
    python scripts/create_admin.py
"""
import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_, select

from app.core.security import hash_password
from app.db import SessionLocal
from app.models import User


def main() -> None:
    print("Create a Smart Agriculture administrator account.")
    full_name = input("Administrator name: ").strip()
    email = input("Administrator email: ").strip().lower()
    phone_number = input("Phone number (optional): ").strip() or None
    password = getpass("Password (minimum 16 characters): ")
    confirmation = getpass("Confirm password: ")

    if len(full_name) < 2 or len(email) < 5:
        raise SystemExit("Enter a valid name and email address.")
    if len(password) < 16:
        raise SystemExit("Use a password with at least 16 characters.")
    if password != confirmation:
        raise SystemExit("The passwords do not match.")

    conditions = [User.email == email]
    if phone_number:
        conditions.append(User.phone_number == phone_number)

    with SessionLocal() as db:
        if db.scalar(select(User).where(or_(*conditions))):
            raise SystemExit("An account already uses that email address or phone number.")
        admin = User(
            full_name=full_name,
            email=email,
            phone_number=phone_number,
            password_hash=hash_password(password),
            role="admin",
            account_status="active",
            is_phone_verified=False,
            is_email_verified=False,
        )
        db.add(admin)
        db.commit()
        print(f"Administrator account created: {admin.id}")


if __name__ == "__main__":
    main()
