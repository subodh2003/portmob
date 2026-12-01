"""Load management, deterministic eligibility, enquiries, and assignments."""

from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AssignmentStatus,
    EnquiryStatus,
    LoadStatus,
    LocationType,
    RecordStatus,
    VehicleStatus,
)
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.db.base import utcnow_naive
from app.models.driver import DriverProfile, DriverVehicleAssignment, Vehicle
from app.models.identity import User
from app.models.load import Load, LoadAssignment, LoadEnquiry, LoadLocation
from app.permissions.dependencies import get_owned_load_or_404, verify_org_membership
from app.repositories.load_repository import (
    get_assignment_by_id,
    get_enquiry_by_id,
    get_load_with_locations,
    provider_loads_filter,
)
from app.schemas.load import (
    DriverEnquiryOut,
    DriverVehicleSnippet,
    LoadAssignmentOut,
    LoadCreateIn,
    LoadLocationIn,
    LoadOut,
    LoadUpdateIn,
    ProviderEnquiryDriverInfo,
    ProviderEnquiryOut,
)
from app.services.audit_service import log_audit_event
from app.services.notification_service import create_notification


def _build_location(load_id: int, loc_type: LocationType, data: LoadLocationIn) -> LoadLocation:
    return LoadLocation(
        load_id=load_id,
        location_type=loc_type.value,
        address=data.address.strip(),
        city=data.city.strip(),
        state=data.state.strip(),
        postal_code=data.postal_code.strip(),
        latitude=data.latitude,
        longitude=data.longitude,
        external_place_id=data.external_place_id,
    )


def _update_location(loc: LoadLocation, data: LoadLocationIn) -> None:
    loc.address = data.address.strip()
    loc.city = data.city.strip()
    loc.state = data.state.strip()
    loc.postal_code = data.postal_code.strip()
    loc.latitude = data.latitude
    loc.longitude = data.longitude
    loc.external_place_id = data.external_place_id


def create_provider_load(db: Session, *, provider: User, payload: LoadCreateIn) -> Load:
    if payload.organization_id is not None:
        verify_org_membership(db, provider.id, payload.organization_id)

    initial_status = (
        LoadStatus.AVAILABLE.value if payload.publish_immediately else LoadStatus.DRAFT.value
    )
    load = Load(
        posted_by_user_id=provider.id,
        organization_id=payload.organization_id,
        required_vehicle_type=payload.required_vehicle_type,
        required_truck_size=payload.required_truck_size,
        required_capacity_kg=payload.required_capacity_kg,
        required_body_type=payload.required_body_type,
        material=payload.material.strip(),
        pickup_date=payload.pickup_date,
        freight_amount=payload.freight_amount,
        currency="INR",
        notes=payload.notes.strip() if payload.notes else None,
        status=initial_status,
        expires_at=payload.expires_at.replace(tzinfo=None) if payload.expires_at else None,
    )
    db.add(load)
    db.flush()

    db.add(_build_location(load.id, LocationType.SOURCE, payload.source))
    db.add(_build_location(load.id, LocationType.DESTINATION, payload.destination))
    log_audit_event(
        db,
        user_id=provider.id,
        action="LOAD_CREATED",
        entity_type="load",
        entity_id=load.id,
    )
    db.commit()
    loaded = get_load_with_locations(db, load.id)
    assert loaded is not None
    return loaded


def list_provider_loads(
    db: Session,
    *,
    provider: User,
    status_filter: LoadStatus | None,
    page: int,
    page_size: int,
) -> tuple[list[Load], int]:
    ownership_pred = provider_loads_filter(db, provider.id)
    base_stmt = select(Load).where(ownership_pred)
    if status_filter is not None:
        base_stmt = base_stmt.where(Load.status == status_filter.value)

    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    items = list(
        db.execute(
            base_stmt.options(joinedload(Load.locations))
            .order_by(Load.created_at.desc(), Load.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    return items, total


def update_provider_load(
    db: Session, *, provider: User, load_id: int, payload: LoadUpdateIn
) -> Load:
    load = get_owned_load_or_404(db, provider, load_id, for_update=True)
    if load.status not in (LoadStatus.DRAFT.value, LoadStatus.AVAILABLE.value):
        raise BadRequestError("Only DRAFT or AVAILABLE loads can be edited")

    if payload.required_vehicle_type is not None:
        load.required_vehicle_type = payload.required_vehicle_type.strip().upper()
    if payload.required_truck_size is not None:
        load.required_truck_size = payload.required_truck_size.strip().upper()
    if payload.required_capacity_kg is not None:
        load.required_capacity_kg = payload.required_capacity_kg
    if payload.required_body_type is not None:
        load.required_body_type = payload.required_body_type.strip().upper()
    if payload.material is not None:
        load.material = payload.material.strip()
    if payload.pickup_date is not None:
        load.pickup_date = payload.pickup_date
    if payload.freight_amount is not None:
        load.freight_amount = payload.freight_amount
    if payload.notes is not None:
        load.notes = payload.notes.strip()
    if payload.expires_at is not None:
        load.expires_at = payload.expires_at.replace(tzinfo=None)

    loc_map = {loc.location_type: loc for loc in load.locations}
    if payload.source is not None and LocationType.SOURCE.value in loc_map:
        _update_location(loc_map[LocationType.SOURCE.value], payload.source)
    if payload.destination is not None and LocationType.DESTINATION.value in loc_map:
        _update_location(loc_map[LocationType.DESTINATION.value], payload.destination)

    log_audit_event(
        db,
        user_id=provider.id,
        action="LOAD_UPDATED",
        entity_type="load",
        entity_id=load.id,
    )
    db.commit()
    refreshed = get_load_with_locations(db, load.id)
    assert refreshed is not None
    return refreshed


def transition_provider_load_status(
    db: Session,
    *,
    provider: User,
    load_id: int,
    target_status: LoadStatus,
) -> Load:
    load = get_owned_load_or_404(db, provider, load_id, for_update=True)
    current = LoadStatus(load.status)

    allowed_transitions: dict[LoadStatus, set[LoadStatus]] = {
        LoadStatus.DRAFT: {LoadStatus.AVAILABLE, LoadStatus.CANCELLED},
        LoadStatus.AVAILABLE: {LoadStatus.CANCELLED},
        LoadStatus.DELIVERED: {LoadStatus.COMPLETED},
    }
    if target_status not in allowed_transitions.get(current, set()):
        raise BadRequestError(
            f"Invalid load status transition from {current.value} to {target_status.value}"
        )

    load.status = target_status.value

    if target_status == LoadStatus.CANCELLED:
        pending_enquiries = db.execute(
            select(LoadEnquiry).where(
                LoadEnquiry.load_id == load.id,
                LoadEnquiry.status == EnquiryStatus.PENDING.value,
            )
        ).scalars()
        for enq in pending_enquiries:
            enq.status = EnquiryStatus.REJECTED.value
            create_notification(
                db,
                user_id=enq.driver_user_id,
                type="LOAD_CANCELLED",
                title="Load Cancelled",
                message=f"Load #{load.id} ({load.material}) was cancelled by the provider.",
                reference_type="load",
                reference_id=load.id,
            )

    if target_status == LoadStatus.COMPLETED:
        assignment = db.execute(
            select(LoadAssignment).where(
                LoadAssignment.load_id == load.id,
                LoadAssignment.status == AssignmentStatus.DELIVERED.value,
            )
        ).scalar_one_or_none()
        if assignment is not None:
            assignment.status = AssignmentStatus.COMPLETED.value
            assignment.completed_at = utcnow_naive()
            create_notification(
                db,
                user_id=assignment.driver_user_id,
                type="LOAD_COMPLETED",
                title="Load Completed",
                message=f"Load #{load.id} has been marked completed.",
                reference_type="load",
                reference_id=load.id,
            )

    log_audit_event(
        db,
        user_id=provider.id,
        action=f"LOAD_STATUS_{target_status.value}",
        entity_type="load",
        entity_id=load.id,
    )
    db.commit()
    refreshed = get_load_with_locations(db, load.id)
    assert refreshed is not None
    return refreshed


def _get_driver_active_vehicles(db: Session, driver_user_id: int) -> list[Vehicle]:
    stmt = (
        select(Vehicle)
        .join(DriverVehicleAssignment, DriverVehicleAssignment.vehicle_id == Vehicle.id)
        .where(
            DriverVehicleAssignment.driver_user_id == driver_user_id,
            DriverVehicleAssignment.status == RecordStatus.ACTIVE.value,
            Vehicle.status == VehicleStatus.ACTIVE.value,
        )
    )
    return list(db.execute(stmt).scalars().all())


def _is_vehicle_eligible_for_load(vehicle: Vehicle, load: Load) -> bool:
    return (
        vehicle.vehicle_type == load.required_vehicle_type
        and vehicle.truck_size == load.required_truck_size
        and vehicle.body_type == load.required_body_type
        and vehicle.capacity_kg >= load.required_capacity_kg
    )


def _driver_eligibility_predicate(vehicles: list[Vehicle]):
    return or_(
        *[
            and_(
                Load.required_vehicle_type == v.vehicle_type,
                Load.required_truck_size == v.truck_size,
                Load.required_body_type == v.body_type,
                Load.required_capacity_kg <= v.capacity_kg,
            )
            for v in vehicles
        ]
    )


def browse_eligible_driver_loads(
    db: Session,
    *,
    driver: User,
    source_city: str | None,
    destination_city: str | None,
    vehicle_type: str | None,
    truck_size: str | None,
    min_capacity_kg: int | None,
    body_type: str | None,
    material: str | None,
    pickup_date_from: date | None,
    pickup_date_to: date | None,
    page: int,
    page_size: int,
) -> tuple[list[Load], int]:
    vehicles = _get_driver_active_vehicles(db, driver.id)
    if not vehicles:
        return [], 0

    now = utcnow_naive()
    stmt = select(Load).where(
        Load.status == LoadStatus.AVAILABLE.value,
        or_(Load.expires_at.is_(None), Load.expires_at > now),
        _driver_eligibility_predicate(vehicles),
    )

    if vehicle_type:
        stmt = stmt.where(Load.required_vehicle_type == vehicle_type.strip().upper())
    if truck_size:
        stmt = stmt.where(Load.required_truck_size == truck_size.strip().upper())
    if min_capacity_kg is not None:
        stmt = stmt.where(Load.required_capacity_kg >= min_capacity_kg)
    if body_type:
        stmt = stmt.where(Load.required_body_type == body_type.strip().upper())
    if material:
        stmt = stmt.where(Load.material.ilike(f"%{material.strip()}%"))
    if pickup_date_from:
        stmt = stmt.where(Load.pickup_date >= pickup_date_from)
    if pickup_date_to:
        stmt = stmt.where(Load.pickup_date <= pickup_date_to)

    if source_city:
        src_sub = select(LoadLocation.load_id).where(
            LoadLocation.location_type == LocationType.SOURCE.value,
            LoadLocation.city.ilike(f"%{source_city.strip()}%"),
        )
        stmt = stmt.where(Load.id.in_(src_sub))

    if destination_city:
        dst_sub = select(LoadLocation.load_id).where(
            LoadLocation.location_type == LocationType.DESTINATION.value,
            LoadLocation.city.ilike(f"%{destination_city.strip()}%"),
        )
        stmt = stmt.where(Load.id.in_(dst_sub))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    items = list(
        db.execute(
            stmt.options(joinedload(Load.locations))
            .order_by(Load.pickup_date.asc(), Load.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    return items, total


def get_driver_eligible_load_or_404(db: Session, *, driver: User, load_id: int) -> Load:
    load = get_load_with_locations(db, load_id)
    now = utcnow_naive()
    if (
        load is None
        or load.status != LoadStatus.AVAILABLE.value
        or (load.expires_at is not None and load.expires_at <= now)
    ):
        raise NotFoundError("Available load not found")

    vehicles = _get_driver_active_vehicles(db, driver.id)
    if not any(_is_vehicle_eligible_for_load(v, load) for v in vehicles):
        raise ForbiddenError("Your registered vehicles do not meet this load's requirements")
    return load


def create_driver_enquiry(
    db: Session, *, driver: User, load_id: int, message: str | None
) -> DriverEnquiryOut:
    load = get_driver_eligible_load_or_404(db, driver=driver, load_id=load_id)
    if load.posted_by_user_id == driver.id:
        raise BadRequestError("You cannot enquire on your own load")

    existing_active = db.execute(
        select(LoadEnquiry).where(
            LoadEnquiry.load_id == load.id,
            LoadEnquiry.driver_user_id == driver.id,
            LoadEnquiry.status.in_([EnquiryStatus.PENDING.value, EnquiryStatus.ACCEPTED.value]),
        )
    ).scalar_one_or_none()
    if existing_active is not None:
        raise ConflictError("You already have an active enquiry for this load")

    enquiry = LoadEnquiry(
        load_id=load.id,
        driver_user_id=driver.id,
        message=message.strip() if message else None,
        status=EnquiryStatus.PENDING.value,
    )
    db.add(enquiry)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Duplicate active enquiry is not permitted") from exc

    create_notification(
        db,
        user_id=load.posted_by_user_id,
        type="LOAD_ENQUIRY_RECEIVED",
        title="New Driver Enquiry",
        message=f"Driver {driver.full_name} expressed interest in Load #{load.id}.",
        reference_type="load",
        reference_id=load.id,
    )
    log_audit_event(
        db,
        user_id=driver.id,
        action="LOAD_ENQUIRY_CREATED",
        entity_type="load_enquiry",
        entity_id=enquiry.id,
    )
    db.commit()
    db.refresh(enquiry)
    return DriverEnquiryOut(
        id=enquiry.id,
        load_id=enquiry.load_id,
        driver_user_id=enquiry.driver_user_id,
        message=enquiry.message,
        status=enquiry.status,
        created_at=enquiry.created_at,
        updated_at=enquiry.updated_at,
        load=LoadOut.from_orm_load(load),
    )


def list_driver_enquiries(
    db: Session, *, driver: User, page: int, page_size: int
) -> tuple[list[DriverEnquiryOut], int]:
    base_stmt = select(LoadEnquiry).where(LoadEnquiry.driver_user_id == driver.id)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    enquiries = list(
        db.execute(
            base_stmt.options(joinedload(LoadEnquiry.load).joinedload(Load.locations))
            .order_by(LoadEnquiry.created_at.desc(), LoadEnquiry.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    out = [
        DriverEnquiryOut(
            id=e.id,
            load_id=e.load_id,
            driver_user_id=e.driver_user_id,
            message=e.message,
            status=e.status,
            created_at=e.created_at,
            updated_at=e.updated_at,
            load=LoadOut.from_orm_load(e.load),
        )
        for e in enquiries
    ]
    return out, total


def withdraw_driver_enquiry(db: Session, *, driver: User, enquiry_id: int) -> LoadEnquiry:
    enquiry = get_enquiry_by_id(db, enquiry_id, for_update=True)
    if enquiry is None or enquiry.driver_user_id != driver.id:
        raise NotFoundError("Enquiry not found")
    if enquiry.status != EnquiryStatus.PENDING.value:
        raise BadRequestError("Only PENDING enquiries can be withdrawn")

    enquiry.status = EnquiryStatus.WITHDRAWN.value
    log_audit_event(
        db,
        user_id=driver.id,
        action="LOAD_ENQUIRY_WITHDRAWN",
        entity_type="load_enquiry",
        entity_id=enquiry.id,
    )
    db.commit()
    db.refresh(enquiry)
    return enquiry


def list_provider_load_enquiries(
    db: Session, *, provider: User, load_id: int, page: int, page_size: int
) -> tuple[list[ProviderEnquiryOut], int]:
    """List enquiries ONLY for the provider's own load, revealing relevant driver info."""
    load = get_owned_load_or_404(db, provider, load_id)
    base_stmt = select(LoadEnquiry).where(LoadEnquiry.load_id == load.id)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    enquiries = list(
        db.execute(
            base_stmt.options(joinedload(LoadEnquiry.driver).joinedload(User.driver_profile))
            .order_by(LoadEnquiry.created_at.desc(), LoadEnquiry.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )

    results: list[ProviderEnquiryOut] = []
    for enq in enquiries:
        vehicles = _get_driver_active_vehicles(db, enq.driver_user_id)
        profile: DriverProfile | None = enq.driver.driver_profile
        driver_info = ProviderEnquiryDriverInfo(
            user_id=enq.driver.id,
            full_name=enq.driver.full_name,
            phone=enq.driver.phone,
            experience_years=profile.experience_years if profile else None,
            vehicles=[
                DriverVehicleSnippet(
                    vehicle_number=v.vehicle_number,
                    vehicle_type=v.vehicle_type,
                    truck_size=v.truck_size,
                    capacity_kg=v.capacity_kg,
                    body_type=v.body_type,
                )
                for v in vehicles
            ],
        )
        results.append(
            ProviderEnquiryOut(
                id=enq.id,
                load_id=enq.load_id,
                driver_user_id=enq.driver_user_id,
                message=enq.message,
                status=enq.status,
                created_at=enq.created_at,
                updated_at=enq.updated_at,
                driver=driver_info,
            )
        )
    return results, total


def decide_provider_enquiry(
    db: Session, *, provider: User, enquiry_id: int, accept: bool
) -> LoadEnquiry:
    enquiry = get_enquiry_by_id(db, enquiry_id, for_update=True)
    if enquiry is None:
        raise NotFoundError("Enquiry not found")

    load = get_owned_load_or_404(db, provider, enquiry.load_id)
    if enquiry.status != EnquiryStatus.PENDING.value:
        raise BadRequestError("Only PENDING enquiries can be accepted or rejected")

    enquiry.status = EnquiryStatus.ACCEPTED.value if accept else EnquiryStatus.REJECTED.value
    action = "LOAD_ENQUIRY_ACCEPTED" if accept else "LOAD_ENQUIRY_REJECTED"
    create_notification(
        db,
        user_id=enquiry.driver_user_id,
        type=action,
        title="Enquiry Accepted" if accept else "Enquiry Rejected",
        message=(
            f"Your enquiry for Load #{load.id} was "
            f"{'accepted' if accept else 'rejected'}."
        ),
        reference_type="load",
        reference_id=load.id,
    )
    log_audit_event(
        db,
        user_id=provider.id,
        action=action,
        entity_type="load_enquiry",
        entity_id=enquiry.id,
    )
    db.commit()
    db.refresh(enquiry)
    return enquiry


def assign_driver_to_load(
    db: Session, *, provider: User, load_id: int, driver_user_id: int
) -> LoadAssignment:
    load = get_owned_load_or_404(db, provider, load_id, for_update=True)
    if load.status != LoadStatus.AVAILABLE.value:
        raise BadRequestError("Only AVAILABLE loads can be assigned to a driver")

    enquiry = db.execute(
        select(LoadEnquiry)
        .where(
            LoadEnquiry.load_id == load.id,
            LoadEnquiry.driver_user_id == driver_user_id,
            LoadEnquiry.status.in_([EnquiryStatus.PENDING.value, EnquiryStatus.ACCEPTED.value]),
        )
        .with_for_update()
    ).scalar_one_or_none()
    if enquiry is None:
        raise BadRequestError(
            "Driver must have an active PENDING or ACCEPTED enquiry on this load before assignment"
        )

    enquiry.status = EnquiryStatus.ACCEPTED.value
    other_pending = db.execute(
        select(LoadEnquiry).where(
            LoadEnquiry.load_id == load.id,
            LoadEnquiry.driver_user_id != driver_user_id,
            LoadEnquiry.status == EnquiryStatus.PENDING.value,
        )
    ).scalars()
    for other in other_pending:
        other.status = EnquiryStatus.REJECTED.value
        create_notification(
            db,
            user_id=other.driver_user_id,
            type="LOAD_ASSIGNED_TO_OTHER",
            title="Load Assigned",
            message=f"Load #{load.id} has been assigned to another driver.",
            reference_type="load",
            reference_id=load.id,
        )

    assignment = LoadAssignment(
        load_id=load.id,
        driver_user_id=driver_user_id,
        assigned_by_user_id=provider.id,
        status=AssignmentStatus.ASSIGNED.value,
        assigned_at=utcnow_naive(),
    )
    db.add(assignment)
    load.status = LoadStatus.ASSIGNED.value

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("This load already has an active assignment") from exc

    create_notification(
        db,
        user_id=driver_user_id,
        type="LOAD_ASSIGNED",
        title="Load Assigned to You",
        message=f"Load #{load.id} ({load.material}) has been assigned to you.",
        reference_type="load",
        reference_id=load.id,
    )
    log_audit_event(
        db,
        user_id=provider.id,
        action="LOAD_ASSIGNED",
        entity_type="load_assignment",
        entity_id=assignment.id,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def list_driver_assignments(
    db: Session, *, driver: User, page: int, page_size: int
) -> tuple[list[LoadAssignmentOut], int]:
    base_stmt = select(LoadAssignment).where(LoadAssignment.driver_user_id == driver.id)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    assignments = list(
        db.execute(
            base_stmt.options(joinedload(LoadAssignment.load).joinedload(Load.locations))
            .order_by(LoadAssignment.assigned_at.desc(), LoadAssignment.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    out = [
        LoadAssignmentOut(
            id=a.id,
            load_id=a.load_id,
            driver_user_id=a.driver_user_id,
            assigned_by_user_id=a.assigned_by_user_id,
            status=a.status,
            assigned_at=a.assigned_at,
            completed_at=a.completed_at,
            load=LoadOut.from_orm_load(a.load) if a.load else None,
        )
        for a in assignments
    ]
    return out, total


def update_driver_assignment_status(
    db: Session,
    *,
    driver: User,
    assignment_id: int,
    target_status: AssignmentStatus,
) -> LoadAssignment:
    assignment = get_assignment_by_id(db, assignment_id, for_update=True)
    if assignment is None or assignment.driver_user_id != driver.id:
        raise NotFoundError("Assignment not found")

    current = AssignmentStatus(assignment.status)
    allowed: dict[AssignmentStatus, set[AssignmentStatus]] = {
        AssignmentStatus.ASSIGNED: {AssignmentStatus.IN_TRANSIT},
        AssignmentStatus.IN_TRANSIT: {AssignmentStatus.DELIVERED},
    }
    if target_status not in allowed.get(current, set()):
        raise BadRequestError(
            f"Invalid assignment status transition from {current.value} to {target_status.value}"
        )

    load = get_load_with_locations(db, assignment.load_id, for_update=True)
    assert load is not None
    assignment.status = target_status.value
    load.status = (
        LoadStatus.IN_TRANSIT.value
        if target_status == AssignmentStatus.IN_TRANSIT
        else LoadStatus.DELIVERED.value
    )

    create_notification(
        db,
        user_id=load.posted_by_user_id,
        type=f"LOAD_{load.status}",
        title=f"Load {load.status.replace('_', ' ').title()}",
        message=f"Driver updated Load #{load.id} to {load.status}.",
        reference_type="load",
        reference_id=load.id,
    )
    log_audit_event(
        db,
        user_id=driver.id,
        action=f"ASSIGNMENT_STATUS_{target_status.value}",
        entity_type="load_assignment",
        entity_id=assignment.id,
    )
    db.commit()
    db.refresh(assignment)
    return assignment
