"""Driver profile, vehicle, and vehicle document schemas."""

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.common import OrmSchema, UTCDateTime


class DriverProfileUpsertIn(BaseModel):
    experience_years: int = Field(ge=0, le=60)
    address: str = Field(min_length=5, max_length=1000)


class DriverProfileOut(OrmSchema):
    id: int
    user_id: int
    experience_years: int
    address: str
    status: str
    created_at: UTCDateTime
    updated_at: UTCDateTime


class VehicleCreateIn(BaseModel):
    vehicle_number: str = Field(min_length=4, max_length=32)
    vehicle_type: str = Field(min_length=2, max_length=64)
    truck_size: str = Field(min_length=2, max_length=32)
    capacity_kg: int = Field(gt=0, le=150000)
    body_type: str = Field(min_length=2, max_length=64)
    make: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=64)
    is_primary: bool = True


class VehicleDocumentOut(OrmSchema):
    id: int
    vehicle_id: int
    document_type: str
    expiry_date: date | None = None
    verification_status: str
    created_at: UTCDateTime


class VehicleOut(OrmSchema):
    id: int
    owner_user_id: int | None = None
    organization_id: int | None = None
    vehicle_number: str
    vehicle_type: str
    truck_size: str
    capacity_kg: int
    body_type: str
    make: str
    model: str
    status: str
    created_at: UTCDateTime
    documents: list[VehicleDocumentOut] = Field(default_factory=list)
