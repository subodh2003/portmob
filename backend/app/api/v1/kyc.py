"""Role-aware KYC routes and authorized private document downloads."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import CurrentUser
from app.schemas.kyc import KycCaseOut, KycDocumentOut
from app.services import kyc_service

router = APIRouter(prefix="/kyc", tags=["kyc"])


@router.get("/me", response_model=KycCaseOut)
def get_my_kyc(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> KycCaseOut:
    case = kyc_service.get_or_create_kyc_case(db, current_user)
    return kyc_service.to_kyc_case_out(case, current_user)


@router.post("/documents", response_model=KycDocumentOut, status_code=201)
async def upload_my_kyc_document(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    document_type: str = Form(min_length=2, max_length=64),
    file: UploadFile = File(...),
) -> KycDocumentOut:
    doc = await kyc_service.upload_kyc_document(
        db, user=current_user, document_type=document_type, file=file
    )
    return KycDocumentOut.model_validate(doc)


@router.post("/submit", response_model=KycCaseOut)
def submit_my_kyc(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> KycCaseOut:
    case = kyc_service.submit_kyc_case(db, user=current_user)
    return kyc_service.to_kyc_case_out(case, current_user)


@router.get("/documents/{doc_id}/download")
def download_kyc_document(
    doc_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    file_path = kyc_service.get_authorized_kyc_document_path(
        db, actor=current_user, doc_id=doc_id
    )
    return FileResponse(path=file_path, filename=file_path.name)
