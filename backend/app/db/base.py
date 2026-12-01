"""SQLAlchemy 2.x declarative base and UTC timestamp helpers."""

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow_naive() -> datetime:
    """Return current UTC timestamp without tzinfo for MySQL DATETIME(6) storage."""
    return datetime.now(UTC).replace(tzinfo=None)


UTCDateTimeCol = DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


class Base(DeclarativeBase):
    """Declarative base for all PortMob ORM models."""


class TimestampMixin:
    """UTC created_at and updated_at columns."""

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol,
        default=utcnow_naive,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol,
        default=utcnow_naive,
        onupdate=utcnow_naive,
        nullable=False,
    )
