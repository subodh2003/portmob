"""KYC case and KYC document ORM models."""

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DocumentVerificationStatus, KycStatus
from app.db.base import Base, TimestampMixin, UTCDateTimeCol, utcnow_naive


class KycCase(Base, TimestampMixin):
    __tablename__ = "kyc_cases"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=KycStatus.NOT_STARTED.value
    )
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTimeCol, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTimeCol, nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", foreign_keys=[user_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id])
    documents: Mapped[list["KycDocument"]] = relationship(
        back_populates="kyc_case", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_kyc_cases_user_status", "user_id", "status"),
        Index("ix_kyc_cases_status", "status"),
    )


class KycDocument(Base):
    __tablename__ = "kyc_documents"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    kyc_case_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("kyc_cases.id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    private_file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DocumentVerificationStatus.PENDING.value
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeCol, default=utcnow_naive, nullable=False
    )

    kyc_case: Mapped["KycCase"] = relationship(back_populates="documents")

    __table_args__ = (Index("ix_kyc_documents_case", "kyc_case_id"),)
