"""In-app notification routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import PaginationDep
from app.db.session import get_db
from app.permissions.dependencies import CurrentUser
from app.schemas.admin import NotificationOut
from app.schemas.common import PaginatedResponse
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=PaginatedResponse[NotificationOut])
def list_my_notifications(
    current_user: CurrentUser,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[NotificationOut]:
    items, total = notification_service.list_user_notifications(
        db,
        user_id=current_user.id,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[NotificationOut.model_validate(i) for i in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> NotificationOut:
    item = notification_service.mark_notification_read(
        db, user_id=current_user.id, notification_id=notification_id
    )
    return NotificationOut.model_validate(item)
