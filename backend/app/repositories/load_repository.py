"""Load, enquiry, and assignment queries."""

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.load import Load, LoadAssignment, LoadEnquiry
from app.repositories.user_repository import get_user_active_org_ids


def get_load_with_locations(db: Session, load_id: int, for_update: bool = False) -> Load | None:
    stmt = select(Load).options(joinedload(Load.locations)).where(Load.id == load_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).unique().scalar_one_or_none()


def is_user_authorized_for_load(db: Session, user_id: int, load: Load) -> bool:
    """Return True only if user posted the load or belongs actively to its organization."""
    if load.posted_by_user_id == user_id:
        return True
    if load.organization_id is not None:
        org_ids = get_user_active_org_ids(db, user_id)
        return load.organization_id in org_ids
    return False


def provider_loads_filter(db: Session, user_id: int):
    """Build SQLAlchemy ownership predicate for a provider user."""
    org_ids = get_user_active_org_ids(db, user_id)
    if org_ids:
        return or_(
            Load.posted_by_user_id == user_id,
            and_(Load.organization_id.is_not(None), Load.organization_id.in_(org_ids)),
        )
    return Load.posted_by_user_id == user_id


def get_enquiry_by_id(db: Session, enquiry_id: int, for_update: bool = False) -> LoadEnquiry | None:
    stmt = select(LoadEnquiry).where(LoadEnquiry.id == enquiry_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_assignment_by_id(
    db: Session, assignment_id: int, for_update: bool = False
) -> LoadAssignment | None:
    stmt = select(LoadAssignment).where(LoadAssignment.id == assignment_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()
