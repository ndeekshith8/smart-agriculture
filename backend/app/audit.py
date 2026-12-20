from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditLog, User


_ALLOWED_DETAIL_KEYS = {"decision", "previous_status", "new_status", "verification_status"}


def record_audit_event(
    db: Session,
    *,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: UUID | str | None = None,
    details: dict[str, str | int | bool | None] | None = None,
) -> AuditLog:
    """Add a minimal audit event to the caller's transaction.

    Only allowlisted, non-sensitive state fields are retained. Callers must commit
    the event together with the business change so the log cannot get ahead of it.
    """
    safe_details = {
        key: value
        for key, value in (details or {}).items()
        if key in _ALLOWED_DETAIL_KEYS
        and (value is None or isinstance(value, (str, int, bool)))
    }
    for key, value in tuple(safe_details.items()):
        if isinstance(value, str):
            safe_details[key] = value[:80]

    event = AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else "system",
        action=action[:80],
        resource_type=resource_type[:60],
        resource_id=str(resource_id)[:64] if resource_id is not None else None,
        details=safe_details,
    )
    db.add(event)
    return event
