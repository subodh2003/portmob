"""Subscription plans, subscriptions, and mock payment schemas."""

from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums import SubscriptionStatus
from app.schemas.common import OrmSchema, UTCDateTime


class SubscriptionPlanOut(OrmSchema):
    id: int
    name: str
    duration_days: int
    price: Decimal | None = None
    is_active: bool


class SubscriptionOut(OrmSchema):
    id: int
    user_id: int
    plan_id: int | None = None
    plan: SubscriptionPlanOut | None = None
    start_date: UTCDateTime
    end_date: UTCDateTime
    status: str
    trial_used: bool
    created_at: UTCDateTime
    updated_at: UTCDateTime


class CheckoutIn(BaseModel):
    plan_id: int


class PaymentOut(OrmSchema):
    id: int
    user_id: int
    subscription_id: int
    gateway: str
    gateway_order_id: str
    gateway_payment_id: str | None = None
    amount: Decimal
    currency: str
    status: str
    paid_at: UTCDateTime | None = None
    created_at: UTCDateTime


class MockPaymentVerifyIn(BaseModel):
    outcome: str = Field(pattern="^(SUCCEEDED|FAILED)$")


class DevSubscriptionStateOverrideIn(BaseModel):
    """Development-only admin helper to test TRIAL, ACTIVE, and EXPIRED states."""

    status: SubscriptionStatus
    days_offset: int = Field(default=15, ge=-365, le=365)
