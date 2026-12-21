import io
import uuid
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.core.config import settings
from app.db import get_db
from app.disease.schemas import DiseaseReportResponse, ExpertConsentUpdateRequest
from app.models import CropCycle, DiseaseReport, Plot, User

router = APIRouter(prefix="/farmer/disease-reports", tags=["Crop issue reports"])

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_DIMENSION = 6000
MAX_IMAGE_PIXELS = 25_000_000
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "application/octet-stream"}
FORMAT_CONTENT_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


def _storage_root() -> Path:
    if settings.app_env == "production":
        raise HTTPException(
            status_code=503,
            detail="Private object storage must be configured before production image uploads are enabled.",
        )
    if settings.upload_storage_backend != "local":
        raise HTTPException(status_code=503, detail="The configured image storage backend is not available.")
    root = Path(settings.upload_storage_path).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def _sanitize_image(raw: bytes, content_type: str | None) -> bytes:
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG or WebP image.")
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            actual_format = probe.format
            width, height = probe.size
            if actual_format not in FORMAT_CONTENT_TYPES:
                raise HTTPException(status_code=415, detail="Upload a JPEG, PNG or WebP image.")
            expected_type = FORMAT_CONTENT_TYPES[actual_format]
            if content_type and content_type != "application/octet-stream" and content_type.lower() != expected_type:
                raise HTTPException(status_code=415, detail="The image content does not match its file type.")
            if width < 128 or height < 128:
                raise HTTPException(status_code=422, detail="Choose a clearer image at least 128 pixels wide and high.")
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION or width * height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=413, detail="The image dimensions are too large. Use an image under 6000 pixels per side.")
            if getattr(probe, "n_frames", 1) != 1:
                raise HTTPException(status_code=415, detail="Animated images are not supported.")
            probe.verify()

        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source)
            image.load()
            cleaned = image.convert("RGB")
            output = io.BytesIO()
            cleaned.save(output, format="JPEG", quality=90, optimize=True)
            return output.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid supported image.") from exc


def _report_response(db: Session, report: DiseaseReport) -> DiseaseReportResponse:
    cycle = db.get(CropCycle, report.crop_cycle_id)
    image_path = Path(settings.upload_storage_path).resolve() / report.image_storage_key
    expert = db.get(User, report.expert_id) if report.expert_id else None
    return DiseaseReportResponse(
        id=report.id,
        crop_cycle_id=report.crop_cycle_id,
        crop_name=cycle.crop_name if cycle else "Crop record",
        farmer_notes=report.farmer_notes,
        consent_to_expert_review=report.consent_to_expert_review,
        expert_guidance=report.expert_notes,
        expert_name=expert.full_name if expert else None,
        expert_reviewed_at=report.expert_reviewed_at,
        status=report.status,
        ai_status=report.ai_status,
        ai_prediction=report.ai_prediction,
        ai_confidence=report.ai_confidence,
        image_available=image_path.is_file(),
        created_at=report.created_at,
    )


@router.post("", response_model=DiseaseReportResponse, status_code=status.HTTP_201_CREATED)
def create_disease_report(
    crop_cycle_id: UUID = Form(),
    farmer_notes: str | None = Form(default=None, max_length=1000),
    image: UploadFile = File(),
    consent_to_expert_review: bool = Form(default=False),
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    cycle = db.scalar(
        select(CropCycle)
        .join(Plot, CropCycle.plot_id == Plot.id)
        .where(CropCycle.id == crop_cycle_id, Plot.farmer_id == current_user.id)
    )
    if cycle is None:
        raise HTTPException(status_code=404, detail="Crop record not found.")

    raw = image.file.read(MAX_IMAGE_BYTES + 1)
    image.file.close()
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be 8 MB or smaller.")
    if not raw:
        raise HTTPException(status_code=422, detail="Choose an image before submitting the report.")

    cleaned_image = _sanitize_image(raw, image.content_type)
    root = _storage_root()
    storage_key = f"{uuid.uuid4().hex}.jpg"
    image_path = root / storage_key
    try:
        with image_path.open("xb") as output:
            output.write(cleaned_image)
        image_path.chmod(0o600)
        report = DiseaseReport(
            farmer_id=current_user.id,
            crop_cycle_id=cycle.id,
            image_storage_key=storage_key,
            image_mime_type="image/jpeg",
            farmer_notes=farmer_notes.strip() if farmer_notes else None,
            consent_to_expert_review=consent_to_expert_review,
            status="submitted",
            ai_status="not_configured",
        )
        db.add(report)
        db.commit()
        db.refresh(report)
    except Exception:
        db.rollback()
        image_path.unlink(missing_ok=True)
        raise

    return _report_response(db, report)


@router.get("", response_model=list[DiseaseReportResponse])
def list_disease_reports(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    reports = db.scalars(
        select(DiseaseReport)
        .where(DiseaseReport.farmer_id == current_user.id)
        .order_by(DiseaseReport.created_at.desc())
        .limit(100)
    ).all()
    return [_report_response(db, report) for report in reports]


@router.get("/{report_id}/image")
def get_disease_report_image(
    report_id: UUID,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    report = db.scalar(
        select(DiseaseReport).where(
            DiseaseReport.id == report_id,
            DiseaseReport.farmer_id == current_user.id,
        )
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Crop issue report not found.")
    root = _storage_root()
    image_path = (root / report.image_storage_key).resolve()
    if image_path.parent != root or not image_path.is_file():
        raise HTTPException(status_code=404, detail="The report image is not available.")
    return FileResponse(
        image_path,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch("/{report_id}/consent", response_model=DiseaseReportResponse)
def update_expert_sharing_consent(
    report_id: UUID,
    payload: ExpertConsentUpdateRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    report = db.scalar(
        select(DiseaseReport)
        .where(
            DiseaseReport.id == report_id,
            DiseaseReport.farmer_id == current_user.id,
        )
        .with_for_update()
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Crop issue report not found.")

    if payload.consent_to_expert_review:
        if report.status != "submitted" or report.expert_id is not None:
            raise HTTPException(
                status_code=409,
                detail="Expert sharing can only be enabled before a report is assigned.",
            )
        report.consent_to_expert_review = True
    else:
        report.consent_to_expert_review = False
        if report.status == "under_review":
            report.status = "closed"

    db.commit()
    db.refresh(report)
    return _report_response(db, report)
