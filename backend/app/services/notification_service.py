"""In-app notification service (modular interface for future push/SMS adapters)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.system import Notification


def create_notification(
    db: Session,
    *,
    user_id: int,
    type: str,
    title: str,
    message: str,
    reference_type: str | None = None,
    reference_id: int | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        type=type,
        title=title,
        message=message,
        reference_type=reference_type,
        reference_id=reference_id,
        is_read=False,
    )
    db.add(notification)
    return notification


def list_user_notifications(
    db: Session, *, user_id: int, page: int, page_size: int
) -> tuple[list[Notification], int]:
    base_stmt = select(Notification).where(Notification.user_id == user_id)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    items = list(
        db.execute(
            base_stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return items, total


def mark_notification_read(db: Session, *, user_id: int, notification_id: int) -> Notification:
    notification = db.execute(
        select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
    ).scalar_one_or_none()
    if notification is None:
        raise NotFoundError("Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification
