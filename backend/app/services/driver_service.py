"""Driver profile, vehicle registration, and private vehicle document service."""

from datetime import date
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.enums import DocumentVerificationStatus, RecordStatus, RoleName, VehicleStatus
from app.core.exceptions import ConflictError, NotFoundError
from app.models.driver import (
    DriverProfile,
    DriverVehicleAssignment,
    Vehicle,
    VehicleDocument,
)
from app.models.identity import User
from app.schemas.driver import DriverProfileUpsertIn, VehicleCreateIn
from app.services.audit_service import log_audit_event
from app.services.storage_service import resolve_private_file_path, save_private_upload


def get_driver_profile(db: Session, user_id: int) -> DriverProfile:
    profile = db.execute(
        select(DriverProfile).where(DriverProfile.user_id == user_id)
    ).scalar_one_or_none()
    if profile is None:
        raise NotFoundError("Driver profile not found")
    return profile


def upsert_driver_profile(
    db: Session, *, user_id: int, payload: DriverProfileUpsertIn
) -> DriverProfile:
    profile = db.execute(
        select(DriverProfile).where(DriverProfile.user_id == user_id)
    ).scalar_one_or_none()
    if profile is None:
        profile = DriverProfile(
            user_id=user_id,
            experience_years=payload.experience_years,
            address=payload.address.strip(),
            status=RecordStatus.ACTIVE.value,
        )
        db.add(profile)
    else:
        profile.experience_years = payload.experience_years
        profile.address = payload.address.strip()

    db.flush()
    log_audit_event(
        db,
        user_id=user_id,
        action="DRIVER_PROFILE_UPSERTED",
        entity_type="driver_profile",
        entity_id=profile.id,
    )
    db.commit()
    db.refresh(profile)
    return profile


def list_driver_vehicles(db: Session, user_id: int) -> list[Vehicle]:
    stmt = (
        select(Vehicle)
        .join(DriverVehicleAssignment, DriverVehicleAssignment.vehicle_id == Vehicle.id)
        .options(joinedload(Vehicle.documents))
        .where(
            DriverVehicleAssignment.driver_user_id == user_id,
            DriverVehicleAssignment.status == RecordStatus.ACTIVE.value,
        )
        .order_by(DriverVehicleAssignment.is_primary.desc(), Vehicle.id.desc())
    )
    return list(db.execute(stmt).unique().scalars().all())


def register_driver_vehicle(
    db: Session, *, driver: User, payload: VehicleCreateIn
) -> Vehicle:
    normalized_num = payload.vehicle_number.strip().upper().replace(" ", "")
    vehicle = Vehicle(
        owner_user_id=driver.id,
        organization_id=None,
        vehicle_number=normalized_num,
        vehicle_type=payload.vehicle_type.strip().upper(),
        truck_size=payload.truck_size.strip().upper(),
        capacity_kg=payload.capacity_kg,
        body_type=payload.body_type.strip().upper(),
        make=payload.make.strip(),
        model=payload.model.strip(),
        status=VehicleStatus.ACTIVE.value,
    )
    db.add(vehicle)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A vehicle with this vehicle number already exists") from exc

    if payload.is_primary:
        existing_primary = db.execute(
            select(DriverVehicleAssignment).where(
                DriverVehicleAssignment.driver_user_id == driver.id,
                DriverVehicleAssignment.is_primary.is_(True),
            )
        ).scalars()
        for item in existing_primary:
            item.is_primary = False

    assignment = DriverVehicleAssignment(
        driver_user_id=driver.id,
        vehicle_id=vehicle.id,
        is_primary=payload.is_primary,
        status=RecordStatus.ACTIVE.value,
    )
    db.add(assignment)
    log_audit_event(
        db,
        user_id=driver.id,
        action="VEHICLE_REGISTERED",
        entity_type="vehicle",
        entity_id=vehicle.id,
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle


def _get_driver_owned_vehicle_or_404(db: Session, driver_id: int, vehicle_id: int) -> Vehicle:
    stmt = (
        select(Vehicle)
        .join(DriverVehicleAssignment, DriverVehicleAssignment.vehicle_id == Vehicle.id)
        .where(
            Vehicle.id == vehicle_id,
            DriverVehicleAssignment.driver_user_id == driver_id,
            DriverVehicleAssignment.status == RecordStatus.ACTIVE.value,
        )
    )
    vehicle = db.execute(stmt).scalar_one_or_none()
    if vehicle is None:
        raise NotFoundError("Vehicle not found")
    return vehicle


async def upload_vehicle_document(
    db: Session,
    *,
    driver: User,
    vehicle_id: int,
    document_type: str,
    expiry_date: date | None,
    file: UploadFile,
) -> VehicleDocument:
    vehicle = _get_driver_owned_vehicle_or_404(db, driver.id, vehicle_id)
    rel_path = await save_private_upload(
        file, category="vehicle_docs", owner_scope_id=vehicle.id
    )
    doc = VehicleDocument(
        vehicle_id=vehicle.id,
        document_type=document_type.strip().upper(),
        private_file_path=rel_path,
        expiry_date=expiry_date,
        verification_status=DocumentVerificationStatus.PENDING.value,
    )
    db.add(doc)
    db.flush()
    log_audit_event(
        db,
        user_id=driver.id,
        action="VEHICLE_DOCUMENT_UPLOADED",
        entity_type="vehicle_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def get_authorized_vehicle_document_path(
    db: Session, *, actor: User, vehicle_id: int, doc_id: int
) -> Path:
    doc = db.execute(
        select(VehicleDocument).where(
            VehicleDocument.id == doc_id,
            VehicleDocument.vehicle_id == vehicle_id,
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Vehicle document not found")

    if RoleName.ADMIN.value not in actor.role_names:
        _get_driver_owned_vehicle_or_404(db, actor.id, vehicle_id)

    return resolve_private_file_path(doc.private_file_path)
