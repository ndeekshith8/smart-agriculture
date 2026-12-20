from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import expire_expert_verification_if_needed, require_roles
from app.audit import record_audit_event
from app.db import get_db
from app.models import AgriculturalExpertProfile, AuditLog, CropCycle, DiseaseReport, MarketPrice, OwnerProfile, User
from app.market.schemas import MarketPriceCreate, MarketPriceResponse
from app.admin.schemas import OwnerApplicationAdminResponse, OwnerApplicationDecision
from app.experts.schemas import (
    AdminDiseaseReportResponse, AssignExpertRequest,
    ExpertApplicationAdminResponse, ExpertApplicationDecision,
)

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/owner-applications", response_model=list[OwnerApplicationAdminResponse])
def list_owner_applications(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    records = db.execute(
        select(User, OwnerProfile)
        .join(OwnerProfile, OwnerProfile.user_id == User.id)
        .where(User.role == "owner", OwnerProfile.verification_status == "pending")
        .order_by(User.created_at.asc())
    ).all()
    return [
        OwnerApplicationAdminResponse(
            owner_id=user.id,
            full_name=user.full_name,
            phone_number=user.phone_number,
            email=user.email,
            business_name=profile.business_name,
            owner_type=profile.owner_type,
            registration_reference=profile.registration_reference,
            service_village=profile.service_village,
            service_mandal=profile.service_mandal,
            service_district=profile.service_district,
            service_state=profile.service_state,
            verification_status=profile.verification_status,
            created_at=user.created_at,
        )
        for user, profile in records
    ]


@router.post("/owner-applications/{owner_id}/decision", response_model=OwnerApplicationAdminResponse)
def decide_owner_application(
    owner_id: UUID,
    payload: OwnerApplicationDecision,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    owner = db.scalar(
        select(User).where(User.id == owner_id, User.role == "owner").with_for_update()
    )
    profile = db.get(OwnerProfile, owner_id)
    if owner is None or profile is None:
        raise HTTPException(status_code=404, detail="Owner application not found.")
    if profile.verification_status != "pending" or owner.account_status != "pending":
        raise HTTPException(status_code=409, detail="This owner application has already been reviewed.")

    now = datetime.now(timezone.utc)
    profile.reviewed_at = now
    profile.reviewed_by = current_admin.id
    profile.verification_note = payload.note
    previous_status = profile.verification_status
    if payload.decision == "approve":
        expiry = datetime.combine(payload.expires_on, time.max, tzinfo=timezone.utc)
        profile.verification_status = "verified"
        profile.verification_expires_at = expiry
        owner.account_status = "active"
    else:
        profile.verification_status = "rejected"
        profile.verification_expires_at = None
        owner.account_status = "suspended"

    record_audit_event(
        db, actor=current_admin, action=f"owner_application.{payload.decision}",
        resource_type="owner", resource_id=owner.id,
        details={"decision": payload.decision, "previous_status": previous_status, "new_status": profile.verification_status},
    )
    db.commit()
    db.refresh(owner)
    db.refresh(profile)
    return OwnerApplicationAdminResponse(
        owner_id=owner.id,
        full_name=owner.full_name,
        phone_number=owner.phone_number,
        email=owner.email,
        business_name=profile.business_name,
        owner_type=profile.owner_type,
        registration_reference=profile.registration_reference,
        service_village=profile.service_village,
        service_mandal=profile.service_mandal,
        service_district=profile.service_district,
        service_state=profile.service_state,
        verification_status=profile.verification_status,
        created_at=owner.created_at,
    )





@router.get("/market-prices", response_model=list[MarketPriceResponse])
def list_market_prices(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    records = db.scalars(
        select(MarketPrice).order_by(
            MarketPrice.published_on.desc(), MarketPrice.created_at.desc()
        ).limit(100)
    ).all()
    return [
        MarketPriceResponse(
            id=record.id,
            crop_name=record.crop_name,
            variety=record.variety,
            grade=record.grade,
            market_name=record.market_name,
            district=record.district,
            state=record.state,
            min_price=record.min_price,
            max_price=record.max_price,
            modal_price=record.modal_price,
            price_unit="quintal",
            published_on=record.published_on,
            source_name=record.source_name,
            source_url=record.source_url,
            is_stale=record.published_on < date.today() - timedelta(days=7),
        )
        for record in records
    ]

@router.post("/market-prices", response_model=MarketPriceResponse, status_code=201)
def create_market_price(
    payload: MarketPriceCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    duplicate_query = select(MarketPrice.id).where(
        func.lower(MarketPrice.crop_name) == payload.crop_name.lower(),
        func.lower(MarketPrice.market_name) == payload.market_name.lower(),
        MarketPrice.published_on == payload.published_on,
        MarketPrice.source_name == payload.source_name,
    )
    if payload.variety is None:
        duplicate_query = duplicate_query.where(MarketPrice.variety.is_(None))
    else:
        duplicate_query = duplicate_query.where(MarketPrice.variety == payload.variety)
    if payload.grade is None:
        duplicate_query = duplicate_query.where(MarketPrice.grade.is_(None))
    else:
        duplicate_query = duplicate_query.where(MarketPrice.grade == payload.grade)
    if db.scalar(duplicate_query):
        raise HTTPException(status_code=409, detail="A price record for this crop, market, date and source already exists.")

    record = MarketPrice(
        **payload.model_dump(exclude={"source_url"}),
        source_url=str(payload.source_url) if payload.source_url else None,
    )
    db.add(record)
    record_audit_event(
        db, actor=current_admin, action="market_price.created",
        resource_type="market_price", resource_id=record.id,
    )
    db.commit()
    db.refresh(record)
    return MarketPriceResponse(
        id=record.id,
        crop_name=record.crop_name,
        variety=record.variety,
        grade=record.grade,
        market_name=record.market_name,
        district=record.district,
        state=record.state,
        min_price=record.min_price,
        max_price=record.max_price,
        modal_price=record.modal_price,
        price_unit="quintal",
        published_on=record.published_on,
        source_name=record.source_name,
        source_url=record.source_url,
        is_stale=record.published_on < date.today() - timedelta(days=7),
    )



@router.get("/expert-applications", response_model=list[ExpertApplicationAdminResponse])
def list_expert_applications(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    records = db.execute(
        select(User, AgriculturalExpertProfile)
        .join(AgriculturalExpertProfile, AgriculturalExpertProfile.user_id == User.id)
        .where(
            User.role == "expert",
            AgriculturalExpertProfile.verification_status == "pending",
        )
        .order_by(User.created_at.asc())
    ).all()
    return [
        ExpertApplicationAdminResponse(
            expert_id=user.id,
            full_name=user.full_name,
            phone_number=user.phone_number,
            email=user.email,
            specialization=profile.specialization,
            qualification=profile.qualification,
            institution=profile.institution,
            professional_registration_number=profile.professional_registration_number,
            service_district=profile.service_district,
            service_state=profile.service_state,
            verification_status=profile.verification_status,
            created_at=user.created_at,
        )
        for user, profile in records
    ]


@router.post(
    "/expert-applications/{expert_id}/decision",
    response_model=ExpertApplicationAdminResponse,
)
def decide_expert_application(
    expert_id: UUID,
    payload: ExpertApplicationDecision,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    expert = db.scalar(
        select(User).where(User.id == expert_id, User.role == "expert").with_for_update()
    )
    profile = db.get(AgriculturalExpertProfile, expert_id)
    if expert is None or profile is None:
        raise HTTPException(status_code=404, detail="Expert application not found.")
    if profile.verification_status != "pending" or expert.account_status != "pending":
        raise HTTPException(status_code=409, detail="This expert application has already been reviewed.")

    now = datetime.now(timezone.utc)
    profile.reviewed_at = now
    profile.reviewed_by = current_admin.id
    profile.verification_note = payload.note
    previous_status = profile.verification_status
    if payload.decision == "approve":
        expiry = datetime.combine(payload.expires_on, time.max, tzinfo=timezone.utc)
        profile.verification_status = "verified"
        profile.verification_expires_at = expiry
        expert.account_status = "active"
    else:
        profile.verification_status = "rejected"
        profile.verification_expires_at = None
        expert.account_status = "suspended"

    record_audit_event(
        db, actor=current_admin, action=f"expert_application.{payload.decision}",
        resource_type="expert", resource_id=expert.id,
        details={"decision": payload.decision, "previous_status": previous_status, "new_status": profile.verification_status},
    )
    db.commit()
    db.refresh(expert)
    db.refresh(profile)
    return ExpertApplicationAdminResponse(
        expert_id=expert.id,
        full_name=expert.full_name,
        phone_number=expert.phone_number,
        email=expert.email,
        specialization=profile.specialization,
        qualification=profile.qualification,
        institution=profile.institution,
        professional_registration_number=profile.professional_registration_number,
        service_district=profile.service_district,
        service_state=profile.service_state,
        verification_status=profile.verification_status,
        created_at=expert.created_at,
    )


@router.get("/disease-reports", response_model=list[AdminDiseaseReportResponse])
def list_reports_waiting_for_expert(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    records = db.execute(
        select(DiseaseReport, User, CropCycle)
        .join(User, DiseaseReport.farmer_id == User.id)
        .join(CropCycle, DiseaseReport.crop_cycle_id == CropCycle.id)
        .where(
            DiseaseReport.consent_to_expert_review.is_(True),
            DiseaseReport.expert_id.is_(None),
            DiseaseReport.status == "submitted",
        )
        .order_by(DiseaseReport.created_at.asc())
        .limit(100)
    ).all()
    return [
        AdminDiseaseReportResponse(
            report_id=report.id,
            farmer_name=farmer.full_name,
            crop_name=cycle.crop_name,
            farmer_notes=report.farmer_notes,
            created_at=report.created_at,
            consent_to_expert_review=report.consent_to_expert_review,
            report_status=report.status,
            assigned_expert_name=None,
        )
        for report, farmer, cycle in records
    ]


@router.post("/disease-reports/{report_id}/assign", response_model=AdminDiseaseReportResponse)
def assign_report_to_expert(
    report_id: UUID,
    payload: AssignExpertRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    expert = db.scalar(
        select(User).where(User.id == payload.expert_id, User.role == "expert").with_for_update()
    )
    if expert is None:
        raise HTTPException(status_code=404, detail="Expert account not found.")
    expire_expert_verification_if_needed(db, expert)
    profile = db.get(AgriculturalExpertProfile, expert.id)
    if (
        expert.account_status != "active"
        or profile is None
        or profile.verification_status != "verified"
        or profile.verification_expires_at is None
    ):
        raise HTTPException(status_code=409, detail="Choose an expert with active verification.")
    expiry = profile.verification_expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="The expert's verification has expired.")

    report = db.scalar(
        select(DiseaseReport).where(DiseaseReport.id == report_id).with_for_update()
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Crop report not found.")
    if not report.consent_to_expert_review:
        raise HTTPException(status_code=403, detail="The farmer has not consented to expert review.")
    if report.expert_id is not None or report.status != "submitted":
        raise HTTPException(status_code=409, detail="This report is already assigned or being reviewed.")

    report.expert_id = expert.id
    previous_status = report.status
    report.status = "under_review"
    record_audit_event(
        db, actor=current_admin, action="disease_report.assigned",
        resource_type="disease_report", resource_id=report.id,
        details={"previous_status": previous_status, "new_status": report.status},
    )
    db.commit()
    db.refresh(report)
    farmer = db.get(User, report.farmer_id)
    cycle = db.get(CropCycle, report.crop_cycle_id)
    return AdminDiseaseReportResponse(
        report_id=report.id,
        farmer_name=farmer.full_name,
        crop_name=cycle.crop_name,
        farmer_notes=report.farmer_notes,
        created_at=report.created_at,
        consent_to_expert_review=report.consent_to_expert_review,
        report_status=report.status,
        assigned_expert_name=expert.full_name,
    )


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    limit = max(1, min(limit, 100))
    offset = max(0, min(offset, 10000))
    records = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit).offset(offset)
    ).all()
    return [
        {
            "id": str(item.id),
            "actor_id": str(item.actor_id) if item.actor_id else None,
            "actor_role": item.actor_role,
            "action": item.action,
            "resource_type": item.resource_type,
            "resource_id": item.resource_id,
            "details": item.details,
            "created_at": item.created_at,
        }
        for item in records
    ]


@router.get("/verified-experts", response_model=list[ExpertApplicationAdminResponse])
def list_verified_experts(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin")),
):
    now = datetime.now(timezone.utc)
    records = db.execute(
        select(User, AgriculturalExpertProfile)
        .join(AgriculturalExpertProfile, AgriculturalExpertProfile.user_id == User.id)
        .where(
            User.role == "expert",
            User.account_status == "active",
            AgriculturalExpertProfile.verification_status == "verified",
            AgriculturalExpertProfile.verification_expires_at > now,
        )
        .order_by(User.full_name.asc())
    ).all()
    return [
        ExpertApplicationAdminResponse(
            expert_id=user.id,
            full_name=user.full_name,
            phone_number=user.phone_number,
            email=user.email,
            specialization=profile.specialization,
            qualification=profile.qualification,
            institution=profile.institution,
            professional_registration_number=profile.professional_registration_number,
            service_district=profile.service_district,
            service_state=profile.service_state,
            verification_status=profile.verification_status,
            created_at=user.created_at,
        )
        for user, profile in records
    ]
