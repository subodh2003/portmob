"""Audit logging service."""

from sqlalchemy.orm import Session

from app.models.system import AuditLog


def log_audit_event(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
) -> AuditLog:
    """Persist an audit log record in the current database transaction."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(entry)
    return entry
