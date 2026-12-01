"""Admin overview, notification, and audit log schemas."""

from pydantic import BaseModel

from app.core.enums import AccountStatus
from app.schemas.common import OrmSchema, UTCDateTime


class AdminUserOut(OrmSchema):
    id: int
    phone: str
    email: str | None = None
    full_name: str
    account_status: str
    roles: list[str]
    created_at: UTCDateTime


class AdminUserStatusUpdateIn(BaseModel):
    account_status: AccountStatus


class NotificationOut(OrmSchema):
    id: int
    user_id: int
    type: str
    title: str
    message: str
    reference_type: str | None = None
    reference_id: int | None = None
    is_read: bool
    created_at: UTCDateTime


class AuditLogOut(OrmSchema):
    id: int
    user_id: int | None = None
    action: str
    entity_type: str
    entity_id: int | None = None
    created_at: UTCDateTime
