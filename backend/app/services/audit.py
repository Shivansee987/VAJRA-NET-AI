from sqlalchemy.orm import Session

from app.models import AuditEvent


def record_audit_event(
    db: Session,
    action: str,
    *,
    target_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            action=action,
            target_id=target_id,
            details=details or {},
        )
    )
