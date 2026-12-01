"""Provider-only endpoints: own/org load CRUD, enquiries received, and driver assignment.

CRITICAL PRIVACY RULE: Never add any driver directory or driver search endpoint here.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.deps import PaginationDep
from app.core.enums import LoadStatus
from app.db.session import get_db
from app.permissions.dependencies import RequireProvider, get_owned_load_or_404
from app.schemas.common import PaginatedResponse
from app.schemas.load import (
    AssignDriverIn,
    LoadAssignmentOut,
    LoadCreateIn,
    LoadOut,
    LoadUpdateIn,
    ProviderEnquiryOut,
)
from app.services import load_service

router = APIRouter(prefix="/provider", tags=["provider"])


@router.post("/loads", response_model=LoadOut, status_code=201)
def create_load(
    payload: LoadCreateIn,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.create_provider_load(db, provider=provider, payload=payload)
    return LoadOut.from_orm_load(load)


@router.get("/loads", response_model=PaginatedResponse[LoadOut])
def list_my_loads(
    provider: RequireProvider,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
    status: LoadStatus | None = Query(default=None),
) -> PaginatedResponse[LoadOut]:
    loads, total = load_service.list_provider_loads(
        db,
        provider=provider,
        status_filter=status,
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
def get_my_load(
    load_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = get_owned_load_or_404(db, provider, load_id)
    return LoadOut.from_orm_load(load)


@router.patch("/loads/{load_id}", response_model=LoadOut)
def edit_my_load(
    load_id: int,
    payload: LoadUpdateIn,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.update_provider_load(
        db, provider=provider, load_id=load_id, payload=payload
    )
    return LoadOut.from_orm_load(load)


@router.post("/loads/{load_id}/publish", response_model=LoadOut)
def publish_my_load(
    load_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.transition_provider_load_status(
        db, provider=provider, load_id=load_id, target_status=LoadStatus.AVAILABLE
    )
    return LoadOut.from_orm_load(load)


@router.post("/loads/{load_id}/cancel", response_model=LoadOut)
def cancel_my_load(
    load_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.transition_provider_load_status(
        db, provider=provider, load_id=load_id, target_status=LoadStatus.CANCELLED
    )
    return LoadOut.from_orm_load(load)


@router.post("/loads/{load_id}/complete", response_model=LoadOut)
def complete_my_load(
    load_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadOut:
    load = load_service.transition_provider_load_status(
        db, provider=provider, load_id=load_id, target_status=LoadStatus.COMPLETED
    )
    return LoadOut.from_orm_load(load)


@router.get("/loads/{load_id}/enquiries", response_model=PaginatedResponse[ProviderEnquiryOut])
def list_load_enquiries(
    load_id: int,
    provider: RequireProvider,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[ProviderEnquiryOut]:
    items, total = load_service.list_provider_load_enquiries(
        db,
        provider=provider,
        load_id=load_id,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=items, total=total, page=pagination.page, page_size=pagination.page_size
    )


@router.post("/enquiries/{enquiry_id}/accept")
def accept_enquiry(
    enquiry_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str | int]:
    enq = load_service.decide_provider_enquiry(
        db, provider=provider, enquiry_id=enquiry_id, accept=True
    )
    return {"id": enq.id, "status": enq.status}


@router.post("/enquiries/{enquiry_id}/reject")
def reject_enquiry(
    enquiry_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str | int]:
    enq = load_service.decide_provider_enquiry(
        db, provider=provider, enquiry_id=enquiry_id, accept=False
    )
    return {"id": enq.id, "status": enq.status}


@router.post("/loads/{load_id}/assign", response_model=LoadAssignmentOut, status_code=201)
def assign_driver(
    load_id: int,
    payload: AssignDriverIn,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> LoadAssignmentOut:
    assignment = load_service.assign_driver_to_load(
        db, provider=provider, load_id=load_id, driver_user_id=payload.driver_user_id
    )
    return LoadAssignmentOut.model_validate(assignment)
