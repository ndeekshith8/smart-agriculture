import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import Base
from app.models import CropCycle, FarmerProfile, Plot, User


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_initial_schema_creates_expected_tables(db_session):
    expected = {
        "users",
        "farmer_profiles",
        "owner_profiles",
        "expert_profiles",
        "plots",
        "crop_cycles",
    }
    assert expected.issubset(set(Base.metadata.tables))


def test_farmer_can_have_multiple_plots_and_crop_cycles(db_session):
    farmer = User(full_name="Ravi Kumar", role="farmer", account_status="active")
    farmer.farmer_profile = FarmerProfile(preferred_language="te")
    db_session.add(farmer)
    db_session.flush()

    first_plot = Plot(
        farmer=farmer,
        soil_type="black",
        water_source="borewell",
        village="Village A",
        mandal="Mandal A",
        district="Guntur",
        state="Andhra Pradesh",
    )
    second_plot = Plot(
        farmer=farmer,
        soil_type="red",
        water_source="canal",
        village="Village A",
        mandal="Mandal A",
        district="Guntur",
        state="Andhra Pradesh",
    )
    first_plot.crop_cycles.append(
        CropCycle(crop_name="Paddy", season="kharif", cultivation_date=date(2026, 6, 1))
    )
    db_session.add_all([first_plot, second_plot])
    db_session.commit()

    assert len(farmer.plots) == 2
    assert len(first_plot.crop_cycles) == 1
    assert first_plot.crop_cycles[0].crop_name == "Paddy"


def test_invalid_soil_type_is_rejected_by_database(db_session):
    farmer = User(full_name="Test Farmer", role="farmer", account_status="active")
    db_session.add(farmer)
    db_session.flush()
    db_session.add(
        Plot(
            farmer=farmer,
            soil_type="unknown_soil",
            water_source="canal",
            village="Village",
            mandal="Mandal",
            district="District",
            state="State",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_crop_harvest_date_cannot_precede_cultivation_date(db_session):
    farmer = User(full_name="Test Farmer", role="farmer", account_status="active")
    db_session.add(farmer)
    db_session.flush()
    plot = Plot(
        farmer=farmer,
        soil_type="red",
        water_source="rainwater",
        village="Village",
        mandal="Mandal",
        district="District",
        state="State",
    )
    plot.crop_cycles.append(
        CropCycle(
            crop_name="Maize",
            season="kharif",
            cultivation_date=date(2026, 7, 1),
            expected_harvest_date=date(2026, 6, 1),
        )
    )
    db_session.add(plot)
    with pytest.raises(IntegrityError):
        db_session.commit()
