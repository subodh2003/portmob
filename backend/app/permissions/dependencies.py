"""Server-side RBAC, ownership, organization, KYC, and subscription checks."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import (
    PROVIDER_ROLES,
    AccountStatus,
    KycStatus,
    OrganizationRole,
    RoleName,
)
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.identity import OrganizationMember, User
from app.models.kyc import KycCase
from app.models.load import Load
from app.repositories.load_repository import get_load_with_locations, is_user_authorized_for_load
from app.repositories.user_repository import get_active_org_membership, get_user_by_id
from app.services.entitlement_service import evaluate_user_entitlement

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Authenticate Bearer JWT and verify the user account is ACTIVE."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing bearer authentication token")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise UnauthorizedError("Invalid token subject") from exc

    user = get_user_by_id(db, user_id)
    if user is None:
        raise UnauthorizedError("User account no longer exists")
    if user.account_status != AccountStatus.ACTIVE.value:
        raise ForbiddenError("Account is not active")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: RoleName) -> Callable[[User], User]:
    """Dependency factory enforcing that the current user holds at least one allowed role."""
    allowed_set = {r.value for r in allowed_roles}

    def _dependency(current_user: CurrentUser) -> User:
        user_roles = set(current_user.role_names)
        if not user_roles.intersection(allowed_set):
            raise ForbiddenError("Insufficient role permissions")
        return current_user

    return _dependency


RequireDriver = Annotated[User, Depends(require_roles(RoleName.DRIVER))]
RequireProvider = Annotated[User, Depends(require_roles(*PROVIDER_ROLES))]
RequireAdmin = Annotated[User, Depends(require_roles(RoleName.ADMIN))]


def verify_org_membership(
    db: Session,
    user_id: int,
    organization_id: int,
    allowed_org_roles: frozenset[OrganizationRole] | None = None,
) -> OrganizationMember:
    """Ensure the user is an ACTIVE member of the given organization."""
    membership = get_active_org_membership(db, user_id, organization_id)
    if membership is None:
        raise NotFoundError("Organization not found")
    if allowed_org_roles is not None and membership.organization_role not in {
        r.value for r in allowed_org_roles
    }:
        raise ForbiddenError("Organization role does not permit this operation")
    return membership


def get_owned_load_or_404(
    db: Session,
    user: User,
    load_id: int,
    for_update: bool = False,
) -> Load:
    """Return a load ONLY if owned by the provider or their organization.

    Returns 404 for both missing loads and loads belonging to other providers so
    private load IDs cannot be enumerated.
    """
    load = get_load_with_locations(db, load_id, for_update=for_update)
    if load is None or not is_user_authorized_for_load(db, user.id, load):
        raise NotFoundError("Load not found")
    return load


def require_kyc_verified(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> User:
    """Reusable guard verifying user has VERIFIED KYC status."""
    kyc_case = db.execute(
        select(KycCase).where(KycCase.user_id == current_user.id).order_by(KycCase.id.desc())
    ).scalar_one_or_none()
    if kyc_case is None or kyc_case.status != KycStatus.VERIFIED.value:
        raise ForbiddenError("Verified KYC is required for this action")
    return current_user


def require_active_entitlement(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Reusable guard verifying user has an active subscription or trial."""
    entitlement = evaluate_user_entitlement(db, current_user.id)
    if not entitlement.has_active_access:
        raise ForbiddenError("An active trial or subscription is required for this action")
    return current_user
