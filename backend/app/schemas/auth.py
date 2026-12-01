"""Authentication, onboarding, and user identity schemas."""

from pydantic import BaseModel, EmailStr, Field

from app.core.enums import RoleName
from app.schemas.common import OrmSchema, UTCDateTime


class RequestOtpIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)


class RequestOtpOut(BaseModel):
    phone: str
    message: str
    dev_hint: str | None = None


class VerifyOtpIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    otp: str = Field(min_length=4, max_length=10)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)


class PasswordRegisterIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr | None = None


class PasswordLoginIn(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=1, max_length=128)


class OnboardingRolesIn(BaseModel):
    roles: list[RoleName] = Field(min_length=1)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None


class OrganizationSummaryOut(OrmSchema):
    id: int
    name: str
    organization_type: str
    organization_role: str
    status: str


class EntitlementOut(BaseModel):
    has_active_access: bool
    status: str
    trial_used: bool
    expires_at: UTCDateTime | None = None
    plan_name: str | None = None


class UserMeOut(OrmSchema):
    id: int
    phone: str
    email: str | None = None
    full_name: str
    account_status: str
    roles: list[str]
    organizations: list[OrganizationSummaryOut]
    kyc_status: str
    entitlement: EntitlementOut
    created_at: UTCDateTime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserMeOut
