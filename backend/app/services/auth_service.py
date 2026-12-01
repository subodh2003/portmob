"""Authentication, OTP (dev-only mock), password login, and onboarding service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import (
    SELF_ONBOARDABLE_ROLES,
    AccountStatus,
    KycStatus,
    RoleName,
)
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    normalize_indian_phone,
    verify_password,
)
from app.models.identity import User, UserRole
from app.models.kyc import KycCase
from app.repositories.user_repository import (
    get_or_create_roles,
    get_user_by_id,
    get_user_by_phone,
)
from app.schemas.auth import (
    OrganizationSummaryOut,
    RequestOtpOut,
    TokenOut,
    UserMeOut,
)
from app.services.audit_service import log_audit_event
from app.services.entitlement_service import evaluate_user_entitlement


def build_user_me(db: Session, user: User) -> UserMeOut:
    """Assemble UserMeOut including roles, active orgs, KYC status, and entitlement."""
    orgs: list[OrganizationSummaryOut] = []
    for membership in user.organization_memberships:
        if membership.organization is not None:
            orgs.append(
                OrganizationSummaryOut(
                    id=membership.organization.id,
                    name=membership.organization.name,
                    organization_type=membership.organization.organization_type,
                    organization_role=membership.organization_role,
                    status=membership.status,
                )
            )

    kyc_case = db.execute(
        select(KycCase).where(KycCase.user_id == user.id).order_by(KycCase.id.desc())
    ).scalar_one_or_none()
    kyc_status = kyc_case.status if kyc_case else KycStatus.NOT_STARTED.value
    entitlement = evaluate_user_entitlement(db, user.id)

    return UserMeOut(
        id=user.id,
        phone=user.phone,
        email=user.email,
        full_name=user.full_name,
        account_status=user.account_status,
        roles=sorted(user.role_names),
        organizations=orgs,
        kyc_status=kyc_status,
        entitlement=entitlement,
        created_at=user.created_at,
    )


def _issue_token_response(db: Session, user: User) -> TokenOut:
    settings = get_settings()
    roles = sorted(user.role_names)
    token = create_access_token(user_id=user.id, roles=roles)
    return TokenOut(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=build_user_me(db, user),
    )


def request_otp(raw_phone: str) -> RequestOtpOut:
    """Request OTP; in development mode returns a dev hint without SMS integration."""
    phone = normalize_indian_phone(raw_phone)
    settings = get_settings()
    if not settings.is_dev_mock_otp_allowed:
        raise BadRequestError(
            "OTP delivery gateway is not configured in non-development environments"
        )
    return RequestOtpOut(
        phone=phone,
        message="Development OTP issued locally (no SMS sent)",
        dev_hint=f"Use dev OTP {settings.dev_mock_otp}",
    )


def verify_otp_and_login(
    db: Session,
    *,
    raw_phone: str,
    otp: str,
    full_name: str | None = None,
) -> TokenOut:
    """Verify development-only mock OTP and return JWT access token."""
    settings = get_settings()
    if not settings.is_dev_mock_otp_allowed:
        raise BadRequestError("Mock OTP authentication is disabled outside development mode")

    if otp.strip() != settings.dev_mock_otp:
        raise UnauthorizedError("Invalid OTP")

    phone = normalize_indian_phone(raw_phone)
    user = get_user_by_phone(db, phone)
    if user is None:
        user = User(
            phone=phone,
            full_name=(full_name.strip() if full_name else f"User {phone[-4:]}"),
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(user)
        db.flush()
        log_audit_event(
            db,
            user_id=user.id,
            action="USER_CREATED_OTP",
            entity_type="user",
            entity_id=user.id,
        )
        db.commit()
        user = get_user_by_id(db, user.id)
        assert user is not None
    elif user.account_status != AccountStatus.ACTIVE.value:
        raise ForbiddenError("User account is not active")

    log_audit_event(
        db,
        user_id=user.id,
        action="USER_LOGIN_OTP",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return _issue_token_response(db, user)


def register_with_password(
    db: Session,
    *,
    raw_phone: str,
    password: str,
    full_name: str,
    email: str | None,
) -> TokenOut:
    phone = normalize_indian_phone(raw_phone)
    if get_user_by_phone(db, phone) is not None:
        raise ConflictError("An account with this phone number already exists")

    if email:
        existing_email = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing_email is not None:
            raise ConflictError("An account with this email already exists")

    user = User(
        phone=phone,
        email=email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        account_status=AccountStatus.ACTIVE.value,
    )
    db.add(user)
    db.flush()
    log_audit_event(
        db,
        user_id=user.id,
        action="USER_REGISTERED_PASSWORD",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    loaded = get_user_by_id(db, user.id)
    assert loaded is not None
    return _issue_token_response(db, loaded)


def login_with_password(db: Session, *, raw_phone: str, password: str) -> TokenOut:
    phone = normalize_indian_phone(raw_phone)
    user = get_user_by_phone(db, phone)
    if user is None or not user.password_hash:
        raise UnauthorizedError("Invalid phone number or password")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid phone number or password")
    if user.account_status != AccountStatus.ACTIVE.value:
        raise ForbiddenError("User account is not active")

    loaded = get_user_by_id(db, user.id)
    assert loaded is not None
    log_audit_event(
        db,
        user_id=loaded.id,
        action="USER_LOGIN_PASSWORD",
        entity_type="user",
        entity_id=loaded.id,
    )
    db.commit()
    return _issue_token_response(db, loaded)


def complete_onboarding_roles(
    db: Session,
    *,
    user: User,
    roles: list[RoleName],
    full_name: str | None,
    email: str | None,
) -> TokenOut:
    """Allow an authenticated user to select self-onboardable roles (never ADMIN)."""
    for role in roles:
        if role not in SELF_ONBOARDABLE_ROLES:
            raise ForbiddenError("Requested role cannot be self-assigned")

    if full_name:
        user.full_name = full_name.strip()
    if email:
        existing_email = db.execute(
            select(User).where(User.email == email, User.id != user.id)
        ).scalar_one_or_none()
        if existing_email is not None:
            raise ConflictError("Email is already in use")
        user.email = email

    role_records = get_or_create_roles(db, roles)
    existing_role_ids = {ur.role_id for ur in user.user_roles}
    for role_record in role_records:
        if role_record.id not in existing_role_ids:
            db.add(UserRole(user_id=user.id, role_id=role_record.id))

    log_audit_event(
        db,
        user_id=user.id,
        action="USER_ROLES_ONBOARDED",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    refreshed = get_user_by_id(db, user.id)
    assert refreshed is not None
    return _issue_token_response(db, refreshed)
