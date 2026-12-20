"""PostgreSQL-specific checks for the schema created by Alembic.

The API behaviour tests use fast SQLite fixtures. These checks run against the
real PostgreSQL service in CI so PostgreSQL migrations and constraints are not
left unverified.
"""
from sqlalchemy import inspect, text

from app.db import engine


def _require_postgresql():
    assert engine.dialect.name == "postgresql", (
        "These checks must run against the PostgreSQL CI service."
    )


def test_postgresql_connection_and_migrated_schema():
    _require_postgresql()

    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "auth_sessions",
        "plots",
        "crop_cycles",
        "equipment_listings",
        "equipment_bookings",
        "transport_listings",
        "transport_bookings",
        "market_prices",
        "disease_reports",
    }
    assert expected.issubset(tables)


def test_booking_idempotency_is_enforced_by_postgresql():
    _require_postgresql()

    inspector = inspect(engine)
    expected_constraints = {
        "equipment_bookings": "uq_equipment_booking_farmer_idempotency",
        "transport_bookings": "uq_transport_booking_farmer_idempotency",
    }

    for table, constraint_name in expected_constraints.items():
        unique_constraints = {
            item["name"] for item in inspector.get_unique_constraints(table)
        }
        assert constraint_name in unique_constraints, (
            f"{table} is missing its database-level idempotency constraint."
        )


def test_booking_state_and_date_guards_exist_in_postgresql():
    _require_postgresql()

    inspector = inspect(engine)
    expected_checks = {
        "equipment_bookings": {
            "ck_equipment_bookings_status",
            "ck_equipment_bookings_date_order",
        },
        "transport_bookings": {
            "ck_transport_bookings_status",
            "ck_transport_bookings_load_positive",
        },
        "equipment_listings": {
            "ck_equipment_listings_price_positive",
            "ck_equipment_listings_status",
        },
        "transport_listings": {
            "ck_transport_listings_price_positive",
            "ck_transport_listings_capacity_positive",
            "ck_transport_listings_status",
        },
    }

    for table, expected_names in expected_checks.items():
        actual_names = {
            item["name"] for item in inspector.get_check_constraints(table)
        }
        assert expected_names.issubset(actual_names), (
            f"{table} is missing database checks: "
            f"{sorted(expected_names - actual_names)}"
        )


def test_booking_contact_consent_columns_exist_in_postgresql():
    _require_postgresql()

    inspector = inspect(engine)
    expected_columns = {
        "equipment_bookings": {
            "farmer_contact_consent_at",
            "owner_contact_consent_at",
        },
        "transport_bookings": {
            "farmer_contact_consent_at",
            "owner_contact_consent_at",
        },
    }
    for table, expected_names in expected_columns.items():
        actual_names = {column["name"] for column in inspector.get_columns(table)}
        assert expected_names.issubset(actual_names), (
            f"{table} is missing contact consent columns: "
            f"{sorted(expected_names - actual_names)}"
        )


def test_booking_lookup_indexes_exist_in_postgresql():
    _require_postgresql()

    inspector = inspect(engine)
    expected_indexes = {
        "equipment_bookings": "ix_equipment_bookings_listing_dates",
        "transport_bookings": "ix_transport_bookings_listing_date",
    }

    for table, index_name in expected_indexes.items():
        actual_names = {item["name"] for item in inspector.get_indexes(table)}
        assert index_name in actual_names, (
            f"{table} is missing its booking lookup index."
        )


def test_alembic_revision_ids_fit_version_column():
    """Keep migration identifiers within Alembic's default VARCHAR(32) column."""
    import ast
    from pathlib import Path

    migration_dir = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    revision_ids = []
    for migration_file in migration_dir.glob("*.py"):
        if migration_file.name == "__init__.py":
            continue
        tree = ast.parse(migration_file.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "revision"
                for target in node.targets
            ):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    revision_ids.append((migration_file.name, node.value.value))

    assert revision_ids, "No Alembic migration revision identifiers were discovered."
    too_long = [(name, revision) for name, revision in revision_ids if len(revision) > 32]
    assert not too_long, f"Alembic revision IDs exceed VARCHAR(32): {too_long}"
    values = [revision for _, revision in revision_ids]
    assert len(values) == len(set(values)), "Alembic revision identifiers must be unique."
