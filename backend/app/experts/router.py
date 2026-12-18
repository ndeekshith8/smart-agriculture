from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.core.config import settings
from app.db import get_db
from app.experts.schemas import ExpertCaseResponse, ExpertCaseReviewRequest
from app.models import CropCycle, DiseaseReport, Plot, User

router = APIRouter(prefix="/expert/cases", tags=["Expert consultations"])


def _case_response(report: DiseaseReport, cycle: CropCycle, plot: Plot) -> ExpertCaseResponse:
    image_path = Path(settings.upload_storage_path).resolve() / report.image_storage_key
    return ExpertCaseResponse(
        report_id=report.id,
        crop_cycle_id=cycle.id,
        crop_name=cycle.crop_name,
        farmer_notes=report.farmer_notes,
        created_at=report.created_at,
        report_status=report.status,
        village=plot.village,
        district=plot.district,
        state=plot.state,
        image_available=image_path.is_file(),
        expert_guidance=report.expert_notes,
        expert_reviewed_at=report.expert_reviewed_at,
    )


def _assigned_case(db: Session, report_id: UUID, expert_id: UUID):
    record = db.execute(
        select(DiseaseReport, CropCycle, Plot)
        .join(CropCycle, DiseaseReport.crop_cycle_id == CropCycle.id)
        .join(Plot, CropCycle.plot_id == Plot.id)
        .where(
            DiseaseReport.id == report_id,
            DiseaseReport.expert_id == expert_id,
            DiseaseReport.consent_to_expert_review.is_(True),
        )
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Assigned crop report not found.")
    return record


@router.get("", response_model=list[ExpertCaseResponse])
def list_assigned_cases(
    current_expert: User = Depends(require_roles("expert")),
    db: Session = Depends(get_db),
):
    records = db.execute(
        select(DiseaseReport, CropCycle, Plot)
        .join(CropCycle, DiseaseReport.crop_cycle_id == CropCycle.id)
        .join(Plot, CropCycle.plot_id == Plot.id)
        .where(
            DiseaseReport.expert_id == current_expert.id,
            DiseaseReport.consent_to_expert_review.is_(True),
        )
        .order_by(DiseaseReport.created_at.asc())
        .limit(100)
    ).all()
    return [_case_response(report, cycle, plot) for report, cycle, plot in records]


@router.get("/{report_id}/image")
def get_assigned_case_image(
    report_id: UUID,
    current_expert: User = Depends(require_roles("expert")),
    db: Session = Depends(get_db),
):
    report, _, _ = _assigned_case(db, report_id, current_expert.id)
    if settings.app_env == "production":
        raise HTTPException(status_code=503, detail="Private object storage is required for production image access.")
    root = Path(settings.upload_storage_path).resolve()
    image_path = (root / report.image_storage_key).resolve()
    if image_path.parent != root or not image_path.is_file():
        raise HTTPException(status_code=404, detail="The report image is not available.")
    return FileResponse(
        image_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{report_id}/review", response_model=ExpertCaseResponse)
def review_assigned_case(
    report_id: UUID,
    payload: ExpertCaseReviewRequest,
    current_expert: User = Depends(require_roles("expert")),
    db: Session = Depends(get_db),
):
    report, cycle, plot = _assigned_case(db, report_id, current_expert.id)
    if report.status in {"resolved", "closed"}:
        raise HTTPException(status_code=409, detail="This crop report has already been closed.")
    report.expert_notes = payload.guidance.strip()
    report.expert_reviewed_at = datetime.now(timezone.utc)
    report.status = "resolved" if payload.outcome == "guidance_provided" else "under_review"
    db.commit()
    db.refresh(report)
    return _case_response(report, cycle, plot)
