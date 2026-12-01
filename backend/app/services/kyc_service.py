"""Role-aware KYC workflow and private KYC document authorization service."""

from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    DocumentVerificationStatus,
    KycStatus,
    RoleName,
)
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.db.base import utcnow_naive
from app.models.identity import User
from app.models.kyc import KycCase, KycDocument
from app.schemas.kyc import KycCaseOut, KycDocumentOut, KycReviewIn
from app.services.audit_service import log_audit_event
from app.services.notification_service import create_notification
from app.services.storage_service import resolve_private_file_path, save_private_upload

ROLE_KYC_REQUIREMENTS: dict[str, list[str]] = {
    RoleName.DRIVER.value: ["DRIVING_LICENSE_DUMMY", "DRIVER_ID_DUMMY"],
    RoleName.AGENT.value: ["BUSINESS_REG_DUMMY", "AUTHORIZED_ID_DUMMY"],
    RoleName.TRANSPORTER.value: ["TRANSPORT_LICENSE_DUMMY", "AUTHORIZED_ID_DUMMY"],
    RoleName.BUSINESS.value: ["GST_CERT_DUMMY", "AUTHORIZED_ID_DUMMY"],
    RoleName.LOGISTICS_COMPANY.value: ["COMPANY_INCORP_DUMMY", "AUTHORIZED_ID_DUMMY"],
}


def required_kyc_documents_for_user(user: User) -> list[str]:
    required: list[str] = []
    seen: set[str] = set()
    for role in sorted(user.role_names):
        for doc_type in ROLE_KYC_REQUIREMENTS.get(role, []):
            if doc_type not in seen:
                seen.add(doc_type)
                required.append(doc_type)
    return required


def get_or_create_kyc_case(db: Session, user: User) -> KycCase:
    kyc_case = (
        db.execute(
            select(KycCase)
            .options(joinedload(KycCase.documents))
            .where(KycCase.user_id == user.id)
            .order_by(KycCase.id.desc())
        )
        .unique()
        .scalar_one_or_none()
    )
    if kyc_case is None:
        kyc_case = KycCase(user_id=user.id, status=KycStatus.NOT_STARTED.value)
        db.add(kyc_case)
        db.commit()
        db.refresh(kyc_case)
    return kyc_case


def to_kyc_case_out(kyc_case: KycCase, user: User) -> KycCaseOut:
    return KycCaseOut(
        id=kyc_case.id,
        user_id=kyc_case.user_id,
        status=kyc_case.status,
        submitted_at=kyc_case.submitted_at,
        reviewed_at=kyc_case.reviewed_at,
        reviewed_by_user_id=kyc_case.reviewed_by_user_id,
        rejection_reason=kyc_case.rejection_reason,
        created_at=kyc_case.created_at,
        updated_at=kyc_case.updated_at,
        documents=[KycDocumentOut.model_validate(d) for d in kyc_case.documents],
        required_document_types=required_kyc_documents_for_user(user),
    )


async def upload_kyc_document(
    db: Session,
    *,
    user: User,
    document_type: str,
    file: UploadFile,
) -> KycDocument:
    kyc_case = get_or_create_kyc_case(db, user)
    if kyc_case.status not in (
        KycStatus.NOT_STARTED.value,
        KycStatus.REUPLOAD_REQUIRED.value,
        KycStatus.REJECTED.value,
    ):
        raise BadRequestError("Documents can only be uploaded before submission or on reupload")

    rel_path = await save_private_upload(
        file, category="kyc_docs", owner_scope_id=kyc_case.id
    )
    doc = KycDocument(
        kyc_case_id=kyc_case.id,
        document_type=document_type.strip().upper(),
        private_file_path=rel_path,
        verification_status=DocumentVerificationStatus.PENDING.value,
    )
    db.add(doc)
    db.flush()
    log_audit_event(
        db,
        user_id=user.id,
        action="KYC_DOCUMENT_UPLOADED",
        entity_type="kyc_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def submit_kyc_case(db: Session, *, user: User) -> KycCase:
    kyc_case = get_or_create_kyc_case(db, user)
    if kyc_case.status not in (
        KycStatus.NOT_STARTED.value,
        KycStatus.REUPLOAD_REQUIRED.value,
        KycStatus.REJECTED.value,
    ):
        raise BadRequestError("KYC case cannot be submitted from its current status")

    if not kyc_case.documents:
        raise BadRequestError("Upload at least one KYC document before submitting")

    kyc_case.status = KycStatus.SUBMITTED.value
    kyc_case.submitted_at = utcnow_naive()
    kyc_case.rejection_reason = None

    log_audit_event(
        db,
        user_id=user.id,
        action="KYC_SUBMITTED",
        entity_type="kyc_case",
        entity_id=kyc_case.id,
    )
    db.commit()
    db.refresh(kyc_case)
    return kyc_case


def review_kyc_case(
    db: Session,
    *,
    admin: User,
    kyc_case_id: int,
    payload: KycReviewIn,
) -> KycCase:
    kyc_case = (
        db.execute(
            select(KycCase)
            .options(joinedload(KycCase.documents))
            .where(KycCase.id == kyc_case_id)
            .with_for_update()
        )
        .unique()
        .scalar_one_or_none()
    )
    if kyc_case is None:
        raise NotFoundError("KYC case not found")

    allowed_reviews: dict[KycStatus, set[KycStatus]] = {
        KycStatus.SUBMITTED: {
            KycStatus.UNDER_REVIEW,
            KycStatus.VERIFIED,
            KycStatus.REJECTED,
            KycStatus.REUPLOAD_REQUIRED,
        },
        KycStatus.UNDER_REVIEW: {
            KycStatus.VERIFIED,
            KycStatus.REJECTED,
            KycStatus.REUPLOAD_REQUIRED,
        },
    }
    current = KycStatus(kyc_case.status)
    if payload.status not in allowed_reviews.get(current, set()):
        raise BadRequestError(
            f"Invalid KYC review transition from {current.value} to {payload.status.value}"
        )

    if payload.status in (KycStatus.REJECTED, KycStatus.REUPLOAD_REQUIRED) and not (
        payload.rejection_reason and payload.rejection_reason.strip()
    ):
        raise BadRequestError("Rejection reason is required when rejecting or requesting reupload")

    kyc_case.status = payload.status.value
    kyc_case.reviewed_at = utcnow_naive()
    kyc_case.reviewed_by_user_id = admin.id
    kyc_case.rejection_reason = (
        payload.rejection_reason.strip() if payload.rejection_reason else None
    )

    if payload.status == KycStatus.VERIFIED:
        for doc in kyc_case.documents:
            doc.verification_status = DocumentVerificationStatus.VERIFIED.value
    elif payload.status in (KycStatus.REJECTED, KycStatus.REUPLOAD_REQUIRED):
        for doc in kyc_case.documents:
            doc.verification_status = payload.status.value
            doc.rejection_reason = kyc_case.rejection_reason

    create_notification(
        db,
        user_id=kyc_case.user_id,
        type=f"KYC_{payload.status.value}",
        title="KYC Status Updated",
        message=f"Your KYC status is now {payload.status.value}.",
        reference_type="kyc_case",
        reference_id=kyc_case.id,
    )
    log_audit_event(
        db,
        user_id=admin.id,
        action=f"KYC_REVIEW_{payload.status.value}",
        entity_type="kyc_case",
        entity_id=kyc_case.id,
    )
    db.commit()
    db.refresh(kyc_case)
    return kyc_case


def get_authorized_kyc_document_path(db: Session, *, actor: User, doc_id: int) -> Path:
    doc = db.execute(
        select(KycDocument)
        .options(joinedload(KycDocument.kyc_case))
        .where(KycDocument.id == doc_id)
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("KYC document not found")

    is_admin = RoleName.ADMIN.value in actor.role_names
    is_owner = doc.kyc_case.user_id == actor.id
    if not (is_admin or is_owner):
        raise ForbiddenError("You are not authorized to access this KYC document")

    return resolve_private_file_path(doc.private_file_path)
