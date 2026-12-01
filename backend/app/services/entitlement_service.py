"""Reusable subscription entitlement and mock payment service."""

import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import PaymentStatus, SubscriptionStatus
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.db.base import utcnow_naive
from app.models.subscription import Payment, Subscription, SubscriptionPlan
from app.schemas.auth import EntitlementOut
from app.services.audit_service import log_audit_event
from app.services.notification_service import create_notification


def get_latest_subscription(db: Session, user_id: int) -> Subscription | None:
    return (
        db.execute(
            select(Subscription)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.id.desc())
        )
        .scalars()
        .first()
    )


def evaluate_user_entitlement(db: Session, user_id: int) -> EntitlementOut:
    """Evaluate active trial/subscription entitlement deterministically using UTC clock."""
    now = utcnow_naive()
    subs = list(
        db.execute(
            select(Subscription)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.id.desc())
        )
        .scalars()
        .all()
    )
    trial_used = any(s.trial_used for s in subs)

    for sub in subs:
        if sub.status in (SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIAL.value):
            if sub.end_date >= now:
                return EntitlementOut(
                    has_active_access=True,
                    status=sub.status,
                    trial_used=trial_used,
                    expires_at=sub.end_date,
                    plan_name=sub.plan.name if sub.plan else "15-Day Trial",
                )
            sub.status = SubscriptionStatus.EXPIRED.value
            db.flush()

    latest = subs[0] if subs else None
    return EntitlementOut(
        has_active_access=False,
        status=latest.status if latest else "NONE",
        trial_used=trial_used,
        expires_at=latest.end_date if latest else None,
        plan_name=latest.plan.name if latest and latest.plan else None,
    )


def list_active_plans(db: Session) -> list[SubscriptionPlan]:
    return list(
        db.execute(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active.is_(True))
            .order_by(SubscriptionPlan.duration_days.asc())
        )
        .scalars()
        .all()
    )


def start_free_trial(db: Session, user_id: int) -> Subscription:
    """Activate a 15-day free trial if the user has never used a trial."""
    existing_trial = db.execute(
        select(Subscription).where(
            Subscription.user_id == user_id, Subscription.trial_used.is_(True)
        )
    ).first()
    if existing_trial is not None:
        raise ConflictError("Free trial has already been used for this account")

    now = utcnow_naive()
    settings = get_settings()
    sub = Subscription(
        user_id=user_id,
        plan_id=None,
        start_date=now,
        end_date=now + timedelta(days=settings.trial_days),
        status=SubscriptionStatus.TRIAL.value,
        trial_used=True,
    )
    db.add(sub)
    db.flush()
    log_audit_event(
        db,
        user_id=user_id,
        action="SUBSCRIPTION_TRIAL_STARTED",
        entity_type="subscription",
        entity_id=sub.id,
    )
    create_notification(
        db,
        user_id=user_id,
        type="SUBSCRIPTION_TRIAL_STARTED",
        title="15-Day Trial Activated",
        message=f"Your {settings.trial_days}-day trial is active.",
        reference_type="subscription",
        reference_id=sub.id,
    )
    db.commit()
    db.refresh(sub)
    return sub


def create_mock_checkout(db: Session, user_id: int, plan_id: int) -> Payment:
    """Create a pending subscription and mock payment order (server-side verified later)."""
    plan = db.execute(
        select(SubscriptionPlan).where(
            SubscriptionPlan.id == plan_id, SubscriptionPlan.is_active.is_(True)
        )
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError("Subscription plan not found")

    if plan.price is None:
        raise BadRequestError(
            "Subscription plan pricing is not configured yet for checkout"
        )

    now = utcnow_naive()
    trial_used = (
        db.execute(
            select(Subscription.id).where(
                Subscription.user_id == user_id, Subscription.trial_used.is_(True)
            )
        ).first()
        is not None
    )

    sub = Subscription(
        user_id=user_id,
        plan_id=plan.id,
        start_date=now,
        end_date=now,
        status=SubscriptionStatus.PENDING_PAYMENT.value,
        trial_used=trial_used,
    )
    db.add(sub)
    db.flush()

    payment = Payment(
        user_id=user_id,
        subscription_id=sub.id,
        gateway="MOCK_GATEWAY",
        gateway_order_id=f"mock_order_{uuid.uuid4().hex[:18]}",
        gateway_payment_id=None,
        amount=Decimal(plan.price),
        currency="INR",
        status=PaymentStatus.CREATED.value,
    )
    db.add(payment)
    db.flush()
    log_audit_event(
        db,
        user_id=user_id,
        action="PAYMENT_ORDER_CREATED",
        entity_type="payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def verify_mock_payment(
    db: Session,
    *,
    user_id: int,
    gateway_order_id: str,
    outcome: str,
) -> Payment:
    """Simulate server-side gateway verification; never trust client success alone."""
    settings = get_settings()
    if settings.app_env.lower() != "development":
        raise BadRequestError("Mock payment verification is available in development mode only")

    payment = db.execute(
        select(Payment)
        .where(Payment.gateway_order_id == gateway_order_id, Payment.user_id == user_id)
        .with_for_update()
    ).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("Payment order not found")
    if payment.status != PaymentStatus.CREATED.value:
        raise ConflictError("Payment order has already been processed")

    sub = db.execute(
        select(Subscription).where(Subscription.id == payment.subscription_id).with_for_update()
    ).scalar_one()

    now = utcnow_naive()
    if outcome == PaymentStatus.SUCCEEDED.value:
        if sub.plan is None:
            raise BadRequestError("Subscription plan missing")
        payment.status = PaymentStatus.SUCCEEDED.value
        payment.gateway_payment_id = f"mock_pay_{uuid.uuid4().hex[:18]}"
        payment.paid_at = now
        # Supersede any prior active or trial subscriptions for this user
        prior_active = db.execute(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.id != sub.id,
                Subscription.status.in_(
                    [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIAL.value]
                ),
            )
        ).scalars()
        for prev in prior_active:
            prev.status = SubscriptionStatus.CANCELLED.value
        sub.status = SubscriptionStatus.ACTIVE.value
        sub.start_date = now
        sub.end_date = now + timedelta(days=sub.plan.duration_days)
        create_notification(
            db,
            user_id=user_id,
            type="SUBSCRIPTION_ACTIVATED",
            title="Subscription Activated",
            message=f"Your {sub.plan.name} subscription is now active.",
            reference_type="subscription",
            reference_id=sub.id,
        )
    else:
        payment.status = PaymentStatus.FAILED.value
        sub.status = SubscriptionStatus.CANCELLED.value
        create_notification(
            db,
            user_id=user_id,
            type="PAYMENT_FAILED",
            title="Mock Payment Failed",
            message="Mock payment did not succeed. Your subscription was not activated.",
            reference_type="payment",
            reference_id=payment.id,
        )

    log_audit_event(
        db,
        user_id=user_id,
        action=f"MOCK_PAYMENT_{payment.status}",
        entity_type="payment",
        entity_id=payment.id,
    )
    db.commit()
    db.refresh(payment)
    return payment


def dev_override_subscription_state(
    db: Session,
    *,
    admin_user_id: int,
    target_user_id: int,
    status: SubscriptionStatus,
    days_offset: int,
) -> Subscription:
    """Development-only admin helper to test TRIAL, ACTIVE, and EXPIRED states."""
    settings = get_settings()
    if settings.app_env.lower() != "development":
        raise BadRequestError("State override is available only in development mode")

    now = utcnow_naive()
    end_date = now + timedelta(days=days_offset)
    start_date = min(now, end_date - timedelta(days=1))

    sub = get_latest_subscription(db, target_user_id)
    if sub is None:
        sub = Subscription(
            user_id=target_user_id,
            plan_id=None,
            start_date=start_date,
            end_date=end_date,
            status=status.value,
            trial_used=(status == SubscriptionStatus.TRIAL),
        )
        db.add(sub)
    else:
        other_subs = db.execute(
            select(Subscription).where(
                Subscription.user_id == target_user_id,
                Subscription.id != sub.id,
                Subscription.status.in_(
                    [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIAL.value]
                ),
            )
        ).scalars()
        for other in other_subs:
            other.status = (
                SubscriptionStatus.EXPIRED.value
                if status == SubscriptionStatus.EXPIRED
                else SubscriptionStatus.CANCELLED.value
            )
        sub.status = status.value
        sub.start_date = start_date
        sub.end_date = end_date
        if status == SubscriptionStatus.TRIAL:
            sub.trial_used = True

    db.flush()
    log_audit_event(
        db,
        user_id=admin_user_id,
        action=f"DEV_SUBSCRIPTION_OVERRIDE_{status.value}",
        entity_type="subscription",
        entity_id=sub.id,
    )
    db.commit()
    db.refresh(sub)
    return sub
