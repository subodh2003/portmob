"""Authentication and role onboarding routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import CurrentUser
from app.schemas.auth import (
    OnboardingRolesIn,
    PasswordLoginIn,
    PasswordRegisterIn,
    RequestOtpIn,
    RequestOtpOut,
    TokenOut,
    UserMeOut,
    VerifyOtpIn,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/request-otp", response_model=RequestOtpOut)
def request_otp(payload: RequestOtpIn) -> RequestOtpOut:
    return auth_service.request_otp(payload.phone)


@router.post("/verify-otp", response_model=TokenOut)
def verify_otp(payload: VerifyOtpIn, db: Annotated[Session, Depends(get_db)]) -> TokenOut:
    return auth_service.verify_otp_and_login(
        db, raw_phone=payload.phone, otp=payload.otp, full_name=payload.full_name
    )


@router.post("/register-password", response_model=TokenOut, status_code=201)
def register_password(
    payload: PasswordRegisterIn, db: Annotated[Session, Depends(get_db)]
) -> TokenOut:
    return auth_service.register_with_password(
        db,
        raw_phone=payload.phone,
        password=payload.password,
        full_name=payload.full_name,
        email=payload.email,
    )


@router.post("/login-password", response_model=TokenOut)
def login_password(
    payload: PasswordLoginIn, db: Annotated[Session, Depends(get_db)]
) -> TokenOut:
    return auth_service.login_with_password(
        db, raw_phone=payload.phone, password=payload.password
    )


@router.get("/me", response_model=UserMeOut)
def get_me(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> UserMeOut:
    return auth_service.build_user_me(db, current_user)


@router.post("/onboarding/roles", response_model=TokenOut)
def onboarding_roles(
    payload: OnboardingRolesIn,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TokenOut:
    return auth_service.complete_onboarding_roles(
        db,
        user=current_user,
        roles=payload.roles,
        full_name=payload.full_name,
        email=payload.email,
    )
