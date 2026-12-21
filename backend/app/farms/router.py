from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.db import get_db
from app.farms.schemas import CropCycleCreate, CropCycleResponse, CropCycleUpdate, PlotCreate, PlotResponse
from app.models import CropCycle, Plot, User

router = APIRouter(prefix="/farmer", tags=["Farmer workspace"])

def _owned_plot(db: Session, plot_id: UUID, farmer_id: UUID) -> Plot:
    plot = db.scalar(select(Plot).where(Plot.id == plot_id, Plot.farmer_id == farmer_id))
    if plot is None:
        raise HTTPException(status_code=404, detail="Farm plot not found.")
    return plot

@router.get("/plots", response_model=list[PlotResponse])
def list_plots(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    return list(db.scalars(select(Plot).where(Plot.farmer_id == current_user.id)
        .order_by(Plot.created_at.desc())).all())

@router.post("/plots", response_model=PlotResponse, status_code=status.HTTP_201_CREATED)
def create_plot(payload: PlotCreate, current_user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    plot = Plot(farmer_id=current_user.id, **payload.model_dump())
    db.add(plot)
    db.commit()
    db.refresh(plot)
    return plot

@router.get("/plots/{plot_id}", response_model=PlotResponse)
def get_plot(plot_id: UUID, current_user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    return _owned_plot(db, plot_id, current_user.id)

@router.get("/plots/{plot_id}/crop-cycles", response_model=list[CropCycleResponse])
def list_crop_cycles(plot_id: UUID, current_user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    _owned_plot(db, plot_id, current_user.id)
    return list(db.scalars(select(CropCycle).where(CropCycle.plot_id == plot_id)
        .order_by(CropCycle.created_at.desc())).all())

@router.post("/plots/{plot_id}/crop-cycles", response_model=CropCycleResponse,
             status_code=status.HTTP_201_CREATED)
def create_crop_cycle(plot_id: UUID, payload: CropCycleCreate,
                      current_user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    plot = _owned_plot(db, plot_id, current_user.id)
    cycle = CropCycle(plot_id=plot.id, **payload.model_dump(),
        status="active" if payload.cultivation_date <= date.today() else "planned")
    db.add(cycle)
    db.commit()
    db.refresh(cycle)
    return cycle

@router.patch("/crop-cycles/{cycle_id}", response_model=CropCycleResponse)
def update_crop_cycle(cycle_id: UUID, payload: CropCycleUpdate,
                      current_user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    if current_user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer access is required.")
    cycle = db.scalar(select(CropCycle).join(Plot).where(
        CropCycle.id == cycle_id, Plot.farmer_id == current_user.id))
    if cycle is None:
        raise HTTPException(status_code=404, detail="Crop record not found.")
    changes = payload.model_dump(exclude_unset=True)
    if "expected_harvest_date" in changes and changes["expected_harvest_date"] is not None:
        if changes["expected_harvest_date"] < cycle.cultivation_date:
            raise HTTPException(status_code=422,
                detail="Expected harvest date cannot be before cultivation date.")
    for field, value in changes.items():
        setattr(cycle, field, value)
    db.commit()
    db.refresh(cycle)
    return cycle
