"""Subscription plans, subscriptions, and mock payments ORM models."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import PaymentStatus, SubscriptionStatus
from app.db.base import Base, TimestampMixin, UTCDateTimeCol, utcnow_naive


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=True
    )
    start_date: Mapped[datetime] = mapped_column(UTCDateTimeCol, nullable=False)
    end_date: Mapped[datetime] = mapped_column(UTCDateTimeCol, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SubscriptionStatus.TRIAL.value
    )
    trial_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user = relationship("User", foreign_keys=[user_id])
    plan = relationship("SubscriptionPlan", lazy="joined")
    payments: Mapped[list["Payment"]] = relationship(back_populates="subscription")

    __table_args__ = (Index("ix_subscriptions_user_status_end", "user_id", "status", "end_date"),)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    subscription_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False
    )
    gateway: Mapped[str] = mapped_column(String(32), nullable=False, default="MOCK_GATEWAY")
    gateway_order_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PaymentStatus.CREATED.value
    )
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTimeCol, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )

    subscription: Mapped["Subscription"] = relationship(back_populates="payments")

    __table_args__ = (Index("ix_payments_user_status", "user_id", "status"),)
