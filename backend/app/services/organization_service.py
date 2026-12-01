"""Organization creation and employee membership management."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AccountStatus,
    MembershipStatus,
    OrganizationRole,
    RecordStatus,
)
from app.core.exceptions import ConflictError
from app.core.security import normalize_indian_phone
from app.models.identity import Organization, OrganizationMember, User
from app.permissions.dependencies import verify_org_membership
from app.repositories.user_repository import get_user_by_phone
from app.schemas.organization import (
    OrganizationCreateIn,
    OrganizationMemberAddIn,
    OrganizationMemberOut,
)
from app.services.audit_service import log_audit_event


def create_organization(
    db: Session, *, owner: User, payload: OrganizationCreateIn
) -> Organization:
    org = Organization(
        name=payload.name.strip(),
        organization_type=payload.organization_type.value,
        business_address=payload.business_address.strip(),
        status=RecordStatus.ACTIVE.value,
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=owner.id,
        organization_role=OrganizationRole.OWNER.value,
        status=MembershipStatus.ACTIVE.value,
    )
    db.add(membership)
    log_audit_event(
        db,
        user_id=owner.id,
        action="ORGANIZATION_CREATED",
        entity_type="organization",
        entity_id=org.id,
    )
    db.commit()
    db.refresh(org)
    return org


def list_user_organizations(db: Session, *, user_id: int) -> list[Organization]:
    stmt = (
        select(Organization)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.status == MembershipStatus.ACTIVE.value,
        )
        .order_by(Organization.id.desc())
    )
    return list(db.execute(stmt).scalars().all())


def list_organization_members(
    db: Session, *, actor_user_id: int, organization_id: int
) -> list[OrganizationMemberOut]:
    verify_org_membership(db, actor_user_id, organization_id)
    stmt = (
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user))
        .where(OrganizationMember.organization_id == organization_id)
        .order_by(OrganizationMember.id.asc())
    )
    members = db.execute(stmt).scalars().all()
    return [
        OrganizationMemberOut(
            id=m.id,
            organization_id=m.organization_id,
            user_id=m.user_id,
            full_name=m.user.full_name,
            phone=m.user.phone,
            organization_role=m.organization_role,
            status=m.status,
            created_at=m.created_at,
        )
        for m in members
    ]


def add_organization_member(
    db: Session,
    *,
    actor_user_id: int,
    organization_id: int,
    payload: OrganizationMemberAddIn,
) -> OrganizationMemberOut:
    verify_org_membership(
        db,
        actor_user_id,
        organization_id,
        allowed_org_roles=frozenset({OrganizationRole.OWNER, OrganizationRole.ADMIN}),
    )
    phone = normalize_indian_phone(payload.phone)
    target_user = get_user_by_phone(db, phone)
    if target_user is None:
        target_user = User(
            phone=phone,
            full_name=(
                payload.full_name.strip() if payload.full_name else f"Member {phone[-4:]}"
            ),
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(target_user)
        db.flush()

    existing = db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == target_user.id,
        )
    ).scalar_one_or_none()

    if existing is not None:
        if existing.status == MembershipStatus.ACTIVE.value:
            raise ConflictError("User is already an active member of this organization")
        existing.status = MembershipStatus.ACTIVE.value
        existing.organization_role = payload.organization_role.value
        member = existing
    else:
        member = OrganizationMember(
            organization_id=organization_id,
            user_id=target_user.id,
            organization_role=payload.organization_role.value,
            status=MembershipStatus.ACTIVE.value,
        )
        db.add(member)
        db.flush()

    log_audit_event(
        db,
        user_id=actor_user_id,
        action="ORGANIZATION_MEMBER_ADDED",
        entity_type="organization_member",
        entity_id=member.id,
    )
    db.commit()
    db.refresh(member)
    return OrganizationMemberOut(
        id=member.id,
        organization_id=member.organization_id,
        user_id=target_user.id,
        full_name=target_user.full_name,
        phone=target_user.phone,
        organization_role=member.organization_role,
        status=member.status,
        created_at=member.created_at,
    )
