"""Load, location, enquiry, and assignment schemas."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.core.enums import AssignmentStatus, LocationType
from app.schemas.common import OrmSchema, UTCDateTime


class LoadLocationIn(BaseModel):
    address: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=4, max_length=16)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    external_place_id: str | None = Field(default=None, max_length=128)


class LoadLocationOut(OrmSchema):
    id: int
    location_type: str
    address: str
    city: str
    state: str
    postal_code: str
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    external_place_id: str | None = None


class LoadCreateIn(BaseModel):
    organization_id: int | None = None
    required_vehicle_type: str = Field(min_length=2, max_length=64)
    required_truck_size: str = Field(min_length=2, max_length=32)
    required_capacity_kg: int = Field(gt=0, le=150000)
    required_body_type: str = Field(min_length=2, max_length=64)
    material: str = Field(min_length=2, max_length=150)
    pickup_date: date
    freight_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", pattern="^INR$")
    notes: str | None = Field(default=None, max_length=2000)
    expires_at: UTCDateTime | None = None
    publish_immediately: bool = True
    source: LoadLocationIn
    destination: LoadLocationIn

    @field_validator("required_vehicle_type", "required_truck_size", "required_body_type")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class LoadUpdateIn(BaseModel):
    required_vehicle_type: str | None = Field(default=None, min_length=2, max_length=64)
    required_truck_size: str | None = Field(default=None, min_length=2, max_length=32)
    required_capacity_kg: int | None = Field(default=None, gt=0, le=150000)
    required_body_type: str | None = Field(default=None, min_length=2, max_length=64)
    material: str | None = Field(default=None, min_length=2, max_length=150)
    pickup_date: date | None = None
    freight_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    notes: str | None = Field(default=None, max_length=2000)
    expires_at: UTCDateTime | None = None
    source: LoadLocationIn | None = None
    destination: LoadLocationIn | None = None


class LoadOut(OrmSchema):
    id: int
    posted_by_user_id: int
    organization_id: int | None = None
    required_vehicle_type: str
    required_truck_size: str
    required_capacity_kg: int
    required_body_type: str
    material: str
    pickup_date: date
    freight_amount: Decimal
    currency: str
    notes: str | None = None
    status: str
    expires_at: UTCDateTime | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime
    source: LoadLocationOut | None = None
    destination: LoadLocationOut | None = None

    @classmethod
    def from_orm_load(cls, load_obj: object) -> "LoadOut":
        base = cls.model_validate(load_obj)
        locs = getattr(load_obj, "locations", []) or []
        for loc in locs:
            loc_out = LoadLocationOut.model_validate(loc)
            if loc.location_type == LocationType.SOURCE.value:
                base.source = loc_out
            elif loc.location_type == LocationType.DESTINATION.value:
                base.destination = loc_out
        return base


class EnquiryCreateIn(BaseModel):
    message: str | None = Field(default=None, max_length=1000)


class DriverVehicleSnippet(BaseModel):
    vehicle_number: str
    vehicle_type: str
    truck_size: str
    capacity_kg: int
    body_type: str


class ProviderEnquiryDriverInfo(BaseModel):
    """Driver details exposed to a provider ONLY after the driver enquired on their load."""

    user_id: int
    full_name: str
    phone: str
    experience_years: int | None = None
    vehicles: list[DriverVehicleSnippet] = Field(default_factory=list)


class ProviderEnquiryOut(OrmSchema):
    id: int
    load_id: int
    driver_user_id: int
    message: str | None = None
    status: str
    created_at: UTCDateTime
    updated_at: UTCDateTime
    driver: ProviderEnquiryDriverInfo


class DriverEnquiryOut(OrmSchema):
    id: int
    load_id: int
    driver_user_id: int
    message: str | None = None
    status: str
    created_at: UTCDateTime
    updated_at: UTCDateTime
    load: LoadOut


class AssignDriverIn(BaseModel):
    driver_user_id: int


class AssignmentStatusUpdateIn(BaseModel):
    status: AssignmentStatus


class LoadAssignmentOut(OrmSchema):
    id: int
    load_id: int
    driver_user_id: int
    assigned_by_user_id: int
    status: str
    assigned_at: UTCDateTime
    completed_at: UTCDateTime | None = None
    load: LoadOut | None = None
