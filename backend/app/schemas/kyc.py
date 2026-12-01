"""KYC case and document schemas."""

from pydantic import BaseModel, Field

from app.core.enums import KycStatus
from app.schemas.common import OrmSchema, UTCDateTime


class KycDocumentOut(OrmSchema):
    id: int
    kyc_case_id: int
    document_type: str
    verification_status: str
    rejection_reason: str | None = None
    created_at: UTCDateTime


class KycCaseOut(OrmSchema):
    id: int
    user_id: int
    status: str
    submitted_at: UTCDateTime | None = None
    reviewed_at: UTCDateTime | None = None
    reviewed_by_user_id: int | None = None
    rejection_reason: str | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime
    documents: list[KycDocumentOut] = Field(default_factory=list)
    required_document_types: list[str] = Field(default_factory=list)


class KycReviewIn(BaseModel):
    status: KycStatus
    rejection_reason: str | None = Field(default=None, max_length=1000)
