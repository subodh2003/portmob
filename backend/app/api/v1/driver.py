"""Driver-only endpoints: profile, vehicles, load discovery, enquiries, assignments."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.deps import PaginationDep
from app.core.enums import RoleName
from app.db.session import get_db
from app.permissions.dependencies import CurrentUser, RequireDriver, require_roles
from app.schemas.common import PaginatedResponse
from app.schemas.driver import (
    DriverProfileOut,
    DriverProfileUpsertIn,
    VehicleCreateIn,
    VehicleDocumentOut,
    VehicleOut,
)
from app.schemas.load import (
    AssignmentStatusUpdateIn,
    DriverEnquiryOut,
    EnquiryCreateIn,
    LoadAssignmentOut,
    LoadOut,
)
from app.services import driver_service, load_service

router = APIRouter(prefix="/driver", tags=["driver"])


@router.get("/profile", response_model=DriverProfileOut)
def get_profile(
    driver: RequireDriver, db: Annotated[Session, Depends(get_db)]
) -> DriverProfileOut:
    profile = driver_service.get_driver_profile(db, driver.id)
    return DriverProfileOut.model_validate(profile)


@router.put("/profile", response_model=DriverProfileOut)
def upsert_profile(
    payload: DriverProfileUpsertIn,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> DriverProfileOut:
    profile = driver_service.upsert_driver_profile(db, user_id=driver.id, payload=payload)
    return DriverProfileOut.model_validate(profile)


@router.get("/vehicles", response_model=list[VehicleOut])
def list_vehicles(
    driver: RequireDriver, db: Annotated[Session, Depends(get_db)]
) -> list[VehicleOut]:
    vehicles = driver_service.list_driver_vehicles(db, driver.id)
    return [VehicleOut.model_validate(v) for v in vehicles]


@router.post("/vehicles", response_model=VehicleOut, status_code=201)
def register_vehicle(
    payload: VehicleCreateIn,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> VehicleOut:
    vehicle = driver_service.register_driver_vehicle(db, driver=driver, payload=payload)
    return VehicleOut.model_validate(vehicle)


@router.post("/vehicles/{vehicle_id}/documents", response_model=VehicleDocumentOut, status_code=201)
async def upload_vehicle_document(
    vehicle_id: int,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
    document_type: str = Form(min_length=2, max_length=64),
    expiry_date: date | None = Form(default=None),
    file: UploadFile = File(...),
) -> VehicleDocumentOut:
    doc = await driver_service.upload_vehicle_document(
        db,
        driver=driver,
        vehicle_id=vehicle_id,
        document_type=document_type,
        expiry_date=expiry_date,
        file=file,
    )
    return VehicleDocumentOut.model_validate(doc)


@router.get("/vehicles/{vehicle_id}/documents/{doc_id}/download")
def download_vehicle_document(
    vehicle_id: int,
    doc_id: int,
    actor: Annotated[CurrentUser, Depends(require_roles(RoleName.DRIVER, RoleName.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    file_path = driver_service.get_authorized_vehicle_document_path(
        db, actor=actor, vehicle_id=vehicle_id, doc_id=doc_id
    )
    return FileResponse(path=file_path, filename=file_path.name)


@router.get("/loads", response_model=PaginatedResponse[LoadOut])
def browse_loads(
    driver: RequireDriver,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
    source_city: str | None = Query(default=None, max_length=100),
    destination_city: str | None = Query(default=None, max_length=100),
    vehicle_type: str | None = Query(default=None, max_length=64),
    truck_size: str | None = Query(default=None, max_length=32),
    min_capacity_kg: int | None = Query(default=None, gt=0),
    body_type: str | None = Query(default=None, max_length=64),
    material: str | None = Query(default=None, max_length=150),
    pickup_date_from: date | None = Query(default=None),
    pickup_date_to: date | None = Query(default=None),
) -> PaginatedResponse[LoadOut]:
    loads, total = load_service.browse_eligible_driver_loads(
        db,
        driver=driver,
        source_city=source_city,
        destination_city=destination_city,
        vehicle_type=vehicle_type,
        truck_size=truck_size,
        min_capacity_kg=min_capacity_kg,
        body_type=body_type,
        material=material,
        pickup_date_from=pickup_date_from,
        pickup_date_to=pickup_date_to,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[LoadOut.from_orm_load(item) for item in loads],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/loads/{load_id}", response_model=LoadOut)
def get_load_details(
    load_id: int,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.get_driver_eligible_load_or_404(db, driver=driver, load_id=load_id)
    return LoadOut.from_orm_load(load)


@router.post("/loads/{load_id}/enquiries", response_model=DriverEnquiryOut, status_code=201)
def express_interest(
    load_id: int,
    payload: EnquiryCreateIn,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> DriverEnquiryOut:
    return load_service.create_driver_enquiry(
        db, driver=driver, load_id=load_id, message=payload.message
    )


@router.get("/enquiries", response_model=PaginatedResponse[DriverEnquiryOut])
def list_my_enquiries(
    driver: RequireDriver,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[DriverEnquiryOut]:
    items, total = load_service.list_driver_enquiries(
        db, driver=driver, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=items, total=total, page=pagination.page, page_size=pagination.page_size
    )


@router.post("/enquiries/{enquiry_id}/withdraw")
def withdraw_enquiry(
    enquiry_id: int,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str | int]:
    enq = load_service.withdraw_driver_enquiry(db, driver=driver, enquiry_id=enquiry_id)
    return {"id": enq.id, "status": enq.status}


@router.get("/assignments", response_model=PaginatedResponse[LoadAssignmentOut])
def list_my_assignments(
    driver: RequireDriver,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[LoadAssignmentOut]:
    items, total = load_service.list_driver_assignments(
        db, driver=driver, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=items, total=total, page=pagination.page, page_size=pagination.page_size
    )


@router.post("/assignments/{assignment_id}/status", response_model=LoadAssignmentOut)
def update_assignment_status(
    assignment_id: int,
    payload: AssignmentStatusUpdateIn,
    driver: RequireDriver,
    db: Annotated[Session, Depends(get_db)],
) -> LoadAssignmentOut:
    assignment = load_service.update_driver_assignment_status(
        db, driver=driver, assignment_id=assignment_id, target_status=payload.status
    )
    return LoadAssignmentOut.model_validate(assignment)
