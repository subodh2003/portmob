"""Organization and member management schemas."""

from pydantic import BaseModel, Field

from app.core.enums import OrganizationRole, OrganizationType
from app.schemas.common import OrmSchema, UTCDateTime


class OrganizationCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    organization_type: OrganizationType
    business_address: str = Field(min_length=5, max_length=1000)


class OrganizationOut(OrmSchema):
    id: int
    name: str
    organization_type: str
    business_address: str
    status: str
    created_at: UTCDateTime
    updated_at: UTCDateTime


class OrganizationMemberAddIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    organization_role: OrganizationRole = OrganizationRole.OPERATOR


class OrganizationMemberOut(OrmSchema):
    id: int
    organization_id: int
    user_id: int
    full_name: str
    phone: str
    organization_role: str
    status: str
    created_at: UTCDateTime
