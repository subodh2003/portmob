"""Organization management routes for provider companies."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import RequireProvider
from app.schemas.organization import (
    OrganizationCreateIn,
    OrganizationMemberAddIn,
    OrganizationMemberOut,
    OrganizationOut,
)
from app.services import organization_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationOut, status_code=201)
def create_org(
    payload: OrganizationCreateIn,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationOut:
    org = organization_service.create_organization(db, owner=provider, payload=payload)
    return OrganizationOut.model_validate(org)


@router.get("", response_model=list[OrganizationOut])
def list_my_orgs(
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> list[OrganizationOut]:
    orgs = organization_service.list_user_organizations(db, user_id=provider.id)
    return [OrganizationOut.model_validate(o) for o in orgs]


@router.get("/{organization_id}/members", response_model=list[OrganizationMemberOut])
def list_org_members(
    organization_id: int,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> list[OrganizationMemberOut]:
    return organization_service.list_organization_members(
        db, actor_user_id=provider.id, organization_id=organization_id
    )


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationMemberOut,
    status_code=201,
)
def add_org_member(
    organization_id: int,
    payload: OrganizationMemberAddIn,
    provider: RequireProvider,
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationMemberOut:
    return organization_service.add_organization_member(
        db,
        actor_user_id=provider.id,
        organization_id=organization_id,
        payload=payload,
    )
