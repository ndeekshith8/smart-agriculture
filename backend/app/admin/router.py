from datetime import datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.db import get_db
from app.models import OwnerProfile, User
from app.admin.schemas import OwnerApplicationAdminResponse, OwnerApplicationDecision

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
    if payload.decision == "approve":
        expiry = datetime.combine(payload.expires_on, time.max, tzinfo=timezone.utc)
        profile.verification_status = "verified"
        profile.verification_expires_at = expiry
        owner.account_status = "active"
    else:
        profile.verification_status = "rejected"
        profile.verification_expires_at = None
        owner.account_status = "suspended"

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
