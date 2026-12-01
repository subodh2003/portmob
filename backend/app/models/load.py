"""Load, location, enquiry, and assignment ORM models."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Computed,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AssignmentStatus, EnquiryStatus, LoadStatus
from app.db.base import Base, TimestampMixin, UTCDateTimeCol, utcnow_naive


class Load(Base, TimestampMixin):
    __tablename__ = "loads"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    posted_by_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    organization_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    required_vehicle_type: Mapped[str] = mapped_column(String(64), nullable=False)
    required_truck_size: Mapped[str] = mapped_column(String(32), nullable=False)
    required_capacity_kg: Mapped[int] = mapped_column(Integer, nullable=False)
    required_body_type: Mapped[str] = mapped_column(String(64), nullable=False)
    material: Mapped[str] = mapped_column(String(150), nullable=False)
    pickup_date: Mapped[date] = mapped_column(Date, nullable=False)
    freight_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=LoadStatus.DRAFT.value
    )
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTimeCol, nullable=True)

    locations: Mapped[list["LoadLocation"]] = relationship(
        back_populates="load", cascade="all, delete-orphan", lazy="joined"
    )
    enquiries: Mapped[list["LoadEnquiry"]] = relationship(
        back_populates="load", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["LoadAssignment"]] = relationship(
        back_populates="load", cascade="all, delete-orphan"
    )
    posted_by = relationship("User", foreign_keys=[posted_by_user_id])
    organization = relationship("Organization", foreign_keys=[organization_id])

    __table_args__ = (
        Index("ix_loads_status_pickup", "status", "pickup_date"),
        Index("ix_loads_provider_status", "posted_by_user_id", "status"),
        Index("ix_loads_org_status", "organization_id", "status"),
        Index(
            "ix_loads_vehicle_reqs",
            "required_vehicle_type",
            "required_truck_size",
            "required_body_type",
            "required_capacity_kg",
        ),
    )


class LoadLocation(Base):
    __tablename__ = "load_locations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("loads.id", ondelete="CASCADE"), nullable=False
    )
    location_type: Mapped[str] = mapped_column(String(16), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(16), nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    external_place_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )

    load: Mapped["Load"] = relationship(back_populates="locations")

    __table_args__ = (
        UniqueConstraint("load_id", "location_type", name="uq_load_location_type"),
        Index("ix_load_locations_type_city_state", "location_type", "city", "state"),
    )


class LoadEnquiry(Base, TimestampMixin):
    __tablename__ = "load_enquiries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("loads.id", ondelete="CASCADE"), nullable=False
    )
    driver_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=EnquiryStatus.PENDING.value
    )
    active_flag: Mapped[int | None] = mapped_column(
        Integer,
        Computed("IF(status IN ('PENDING', 'ACCEPTED'), 1, NULL)", persisted=True),
        nullable=True,
    )

    load: Mapped["Load"] = relationship(back_populates="enquiries")
    driver = relationship("User", foreign_keys=[driver_user_id])

    __table_args__ = (
        UniqueConstraint(
            "load_id",
            "driver_user_id",
            "active_flag",
            name="uq_load_enquiry_active_driver",
        ),
        Index("ix_load_enquiries_load_status", "load_id", "status"),
        Index("ix_load_enquiries_driver_status", "driver_user_id", "status"),
    )


class LoadAssignment(Base):
    __tablename__ = "load_assignments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("loads.id", ondelete="CASCADE"), nullable=False
    )
    driver_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_by_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AssignmentStatus.ASSIGNED.value
    )
    active_flag: Mapped[int | None] = mapped_column(
        Integer,
        Computed(
            "IF(status IN ('ASSIGNED', 'IN_TRANSIT', 'DELIVERED'), 1, NULL)",
            persisted=True,
        ),
        nullable=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTimeCol, nullable=True)

    load: Mapped["Load"] = relationship(back_populates="assignments")
    driver = relationship("User", foreign_keys=[driver_user_id])
    assigned_by = relationship("User", foreign_keys=[assigned_by_user_id])

    __table_args__ = (
        UniqueConstraint("load_id", "active_flag", name="uq_load_assignment_active"),
        Index("ix_load_assignments_driver_status", "driver_user_id", "status"),
        Index("ix_load_assignments_load_status", "load_id", "status"),
    )
