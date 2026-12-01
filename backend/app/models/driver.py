"""Driver profile, vehicle, and vehicle document ORM models."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DocumentVerificationStatus, RecordStatus, VehicleStatus
from app.db.base import Base, TimestampMixin, UTCDateTimeCol, utcnow_naive


class DriverProfile(Base, TimestampMixin):
    __tablename__ = "driver_profiles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RecordStatus.ACTIVE.value
    )

    user = relationship("User", back_populates="driver_profile")


class Vehicle(Base, TimestampMixin):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    organization_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(64), nullable=False)
    truck_size: Mapped[str] = mapped_column(String(32), nullable=False)
    capacity_kg: Mapped[int] = mapped_column(Integer, nullable=False)
    body_type: Mapped[str] = mapped_column(String(64), nullable=False)
    make: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VehicleStatus.ACTIVE.value
    )

    driver_assignments: Mapped[list["DriverVehicleAssignment"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    documents: Mapped[list["VehicleDocument"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_vehicles_specs", "vehicle_type", "truck_size", "body_type", "capacity_kg"),
        Index("ix_vehicles_owner_user", "owner_user_id"),
        Index("ix_vehicles_org", "organization_id"),
    )


class DriverVehicleAssignment(Base):
    __tablename__ = "driver_vehicle_assignments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    driver_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RecordStatus.ACTIVE.value
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )

    vehicle: Mapped["Vehicle"] = relationship(back_populates="driver_assignments")

    __table_args__ = (
        UniqueConstraint("driver_user_id", "vehicle_id", name="uq_driver_vehicle_pair"),
        Index("ix_driver_vehicle_driver_status", "driver_user_id", "status"),
    )


class VehicleDocument(Base):
    __tablename__ = "vehicle_documents"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    private_file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DocumentVerificationStatus.PENDING.value
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )

    vehicle: Mapped["Vehicle"] = relationship(back_populates="documents")

    __table_args__ = (Index("ix_vehicle_documents_vehicle", "vehicle_id"),)
