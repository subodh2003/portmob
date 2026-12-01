"""User, role, and organization queries."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import MembershipStatus, RoleName
from app.models.identity import Organization, OrganizationMember, Role, User, UserRole


def get_user_by_id(db: Session, user_id: int) -> User | None:
    stmt = (
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.organization_memberships).joinedload(OrganizationMember.organization),
        )
        .where(User.id == user_id)
    )
    return db.execute(stmt).unique().scalar_one_or_none()


def get_user_by_phone(db: Session, phone: str) -> User | None:
    stmt = (
        select(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .where(User.phone == phone)
    )
    return db.execute(stmt).unique().scalar_one_or_none()


def get_or_create_roles(db: Session, role_names: list[RoleName]) -> list[Role]:
    existing = db.execute(
        select(Role).where(Role.name.in_([r.value for r in role_names]))
    ).scalars().all()
    existing_map = {r.name: r for r in existing}
    result: list[Role] = []
    for role_name in role_names:
        role = existing_map.get(role_name.value)
        if role is None:
            role = Role(name=role_name.value)
            db.add(role)
            db.flush()
            existing_map[role_name.value] = role
        result.append(role)
    return result


def get_active_org_membership(
    db: Session, user_id: int, organization_id: int
) -> OrganizationMember | None:
    stmt = (
        select(OrganizationMember)
        .join(Organization, Organization.id == OrganizationMember.organization_id)
        .where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.status == MembershipStatus.ACTIVE.value,
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def get_user_active_org_ids(db: Session, user_id: int) -> list[int]:
    stmt = select(OrganizationMember.organization_id).where(
        OrganizationMember.user_id == user_id,
        OrganizationMember.status == MembershipStatus.ACTIVE.value,
    )
    return list(db.execute(stmt).scalars().all())
