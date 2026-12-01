"""Subscription plans, trial, entitlement status, and mock payment routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import CurrentUser
from app.schemas.auth import EntitlementOut
from app.schemas.subscription import (
    CheckoutIn,
    MockPaymentVerifyIn,
    PaymentOut,
    SubscriptionOut,
    SubscriptionPlanOut,
)
from app.services import entitlement_service

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.get("/plans", response_model=list[SubscriptionPlanOut])
def list_plans(db: Annotated[Session, Depends(get_db)]) -> list[SubscriptionPlanOut]:
    plans = entitlement_service.list_active_plans(db)
    return [SubscriptionPlanOut.model_validate(p) for p in plans]


@router.get("/me", response_model=EntitlementOut)
def get_my_entitlement(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> EntitlementOut:
    return entitlement_service.evaluate_user_entitlement(db, current_user.id)


@router.post("/trial", response_model=SubscriptionOut, status_code=201)
def activate_trial(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> SubscriptionOut:
    sub = entitlement_service.start_free_trial(db, current_user.id)
    return SubscriptionOut.model_validate(sub)


@router.post("/checkout", response_model=PaymentOut, status_code=201)
def checkout_plan(
    payload: CheckoutIn,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> PaymentOut:
    payment = entitlement_service.create_mock_checkout(
        db, user_id=current_user.id, plan_id=payload.plan_id
    )
    return PaymentOut.model_validate(payment)


@router.post("/payments/{gateway_order_id}/mock-verify", response_model=PaymentOut)
def mock_verify_payment(
    gateway_order_id: str,
    payload: MockPaymentVerifyIn,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> PaymentOut:
    payment = entitlement_service.verify_mock_payment(
        db,
        user_id=current_user.id,
        gateway_order_id=gateway_order_id,
        outcome=payload.outcome,
    )
    return PaymentOut.model_validate(payment)
