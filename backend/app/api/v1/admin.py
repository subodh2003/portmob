"""Admin-only routes: user management, loads overview, KYC review, subscriptions, audit logs."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.v1.deps import PaginationDep
from app.core.enums import KycStatus, LoadStatus
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.identity import User, UserRole
from app.models.kyc import KycCase
from app.models.load import Load
from app.models.subscription import Subscription
from app.models.system import AuditLog
from app.permissions.dependencies import RequireAdmin
from app.repositories.user_repository import get_user_by_id
from app.schemas.admin import AdminUserOut, AdminUserStatusUpdateIn, AuditLogOut
from app.schemas.common import PaginatedResponse
from app.schemas.kyc import KycCaseOut, KycReviewIn
from app.schemas.load import LoadOut
from app.schemas.subscription import DevSubscriptionStateOverrideIn, SubscriptionOut
from app.services import entitlement_service, kyc_service
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=PaginatedResponse[AdminUserOut])
def list_users(
    _admin: RequireAdmin,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
    account_status: str | None = Query(default=None, max_length=32),
) -> PaginatedResponse[AdminUserOut]:
    base_stmt = select(User)
    if account_status:
        base_stmt = base_stmt.where(User.account_status == account_status)

    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    users = list(
        db.execute(
            base_stmt.options(joinedload(User.user_roles).joinedload(UserRole.role))
            .order_by(User.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    items = [
        AdminUserOut(
            id=u.id,
            phone=u.phone,
            email=u.email,
            full_name=u.full_name,
            account_status=u.account_status,
            roles=sorted(u.role_names),
            created_at=u.created_at,
        )
        for u in users
    ]
    return PaginatedResponse.build(
        items=items, total=total, page=pagination.page, page_size=pagination.page_size
    )


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
def update_user_status(
    user_id: int,
    payload: AdminUserStatusUpdateIn,
    admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserOut:
    user = get_user_by_id(db, user_id)
    if user is None:
        raise NotFoundError("User not found")
    user.account_status = payload.account_status.value
    log_audit_event(
        db,
        user_id=admin.id,
        action=f"ADMIN_USER_STATUS_{payload.account_status.value}",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return AdminUserOut(
        id=user.id,
        phone=user.phone,
        email=user.email,
        full_name=user.full_name,
        account_status=user.account_status,
        roles=sorted(user.role_names),
        created_at=user.created_at,
    )


@router.get("/loads", response_model=PaginatedResponse[LoadOut])
def list_all_loads(
    _admin: RequireAdmin,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
    status: LoadStatus | None = Query(default=None),
) -> PaginatedResponse[LoadOut]:
    base_stmt = select(Load)
    if status is not None:
        base_stmt = base_stmt.where(Load.status == status.value)

    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    loads = list(
        db.execute(
            base_stmt.options(joinedload(Load.locations))
            .order_by(Load.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    return PaginatedResponse.build(
        items=[LoadOut.from_orm_load(item) for item in loads],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/kyc", response_model=PaginatedResponse[KycCaseOut])
def list_kyc_cases(
    _admin: RequireAdmin,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
    status: KycStatus | None = Query(default=None),
) -> PaginatedResponse[KycCaseOut]:
    base_stmt = select(KycCase)
    if status is not None:
        base_stmt = base_stmt.where(KycCase.status == status.value)

    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    cases = list(
        db.execute(
            base_stmt.options(
                joinedload(KycCase.documents),
                joinedload(KycCase.user).joinedload(User.user_roles).joinedload(UserRole.role),
            )
            .order_by(KycCase.updated_at.desc(), KycCase.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    return PaginatedResponse.build(
        items=[kyc_service.to_kyc_case_out(c, c.user) for c in cases],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/kyc/{kyc_case_id}/review", response_model=KycCaseOut)
def review_kyc(
    kyc_case_id: int,
    payload: KycReviewIn,
    admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> KycCaseOut:
    case = kyc_service.review_kyc_case(
        db, admin=admin, kyc_case_id=kyc_case_id, payload=payload
    )
    target_user = get_user_by_id(db, case.user_id)
    assert target_user is not None
    return kyc_service.to_kyc_case_out(case, target_user)


@router.get("/subscriptions", response_model=PaginatedResponse[SubscriptionOut])
def list_subscriptions(
    _admin: RequireAdmin,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[SubscriptionOut]:
    base_stmt = select(Subscription)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    items = list(
        db.execute(
            base_stmt.order_by(Subscription.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
        )
        .scalars()
        .all()
    )
    return PaginatedResponse.build(
        items=[SubscriptionOut.model_validate(s) for s in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/subscriptions/users/{user_id}/dev-override", response_model=SubscriptionOut)
def dev_override_user_subscription(
    user_id: int,
    payload: DevSubscriptionStateOverrideIn,
    admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> SubscriptionOut:
    target = get_user_by_id(db, user_id)
    if target is None:
        raise NotFoundError("User not found")
    sub = entitlement_service.dev_override_subscription_state(
        db,
        admin_user_id=admin.id,
        target_user_id=user_id,
        status=payload.status,
        days_offset=payload.days_offset,
    )
    return SubscriptionOut.model_validate(sub)


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    _admin: RequireAdmin,
    pagination: PaginationDep,
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedResponse[AuditLogOut]:
    base_stmt = select(AuditLog)
    total = db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    logs = list(
        db.execute(
            base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
        )
        .scalars()
        .all()
    )
    return PaginatedResponse.build(
        items=[AuditLogOut.model_validate(entry) for entry in logs],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )
