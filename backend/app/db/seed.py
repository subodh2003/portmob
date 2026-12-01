"""Idempotent local development seed script using synthetic demo data only."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import (
    AccountStatus,
    LoadStatus,
    LocationType,
    MembershipStatus,
    OrganizationRole,
    OrganizationType,
    RecordStatus,
    RoleName,
    SubscriptionStatus,
    VehicleStatus,
)
from app.core.security import hash_password
from app.db.base import utcnow_naive
from app.db.session import SessionLocal
from app.models import (
    DriverProfile,
    DriverVehicleAssignment,
    Load,
    LoadLocation,
    Organization,
    OrganizationMember,
    Role,
    Subscription,
    SubscriptionPlan,
    User,
    UserRole,
    Vehicle,
)


def seed_reference_data(db: Session) -> None:
    """Seed the 6 canonical roles and configurable subscription plan durations."""
    for role_name in RoleName:
        exists = db.execute(select(Role).where(Role.name == role_name.value)).scalar_one_or_none()
        if exists is None:
            db.add(Role(name=role_name.value))

    plan_specs = [
        ("1 Month Plan", 30),
        ("4 Months Plan", 120),
        ("8 Months Plan", 240),
        ("12 Months Plan", 365),
    ]
    for name, days in plan_specs:
        plan = db.execute(
            select(SubscriptionPlan).where(SubscriptionPlan.name == name)
        ).scalar_one_or_none()
        if plan is None:
            db.add(
                SubscriptionPlan(
                    name=name,
                    duration_days=days,
                    price=None,  # Pricing intentionally unconfigured until finalized
                    is_active=True,
                )
            )
    db.flush()


def _get_or_create_user(
    db: Session,
    *,
    phone: str,
    full_name: str,
    password: str,
    roles: list[RoleName],
) -> User:
    user = db.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
    if user is None:
        user = User(
            phone=phone,
            full_name=full_name,
            password_hash=hash_password(password),
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(user)
        db.flush()

    role_objs = db.execute(
        select(Role).where(Role.name.in_([r.value for r in roles]))
    ).scalars().all()
    existing_ids = {
        ur.role_id
        for ur in db.execute(select(UserRole).where(UserRole.user_id == user.id)).scalars().all()
    }
    for role in role_objs:
        if role.id not in existing_ids:
            db.add(UserRole(user_id=user.id, role_id=role.id))
    db.flush()
    return user


def seed_demo_data(db: Session) -> None:
    """Seed synthetic demo users, organizations, vehicles, and loads."""
    seed_reference_data(db)

    admin = _get_or_create_user(
        db,
        phone="+919000000001",
        full_name="Demo Admin",
        password="DevAdmin@123",
        roles=[RoleName.ADMIN],
    )
    driver = _get_or_create_user(
        db,
        phone="+919000000002",
        full_name="Ramesh Shinde (Demo Driver)",
        password="DevDriver@123",
        roles=[RoleName.DRIVER],
    )
    transporter = _get_or_create_user(
        db,
        phone="+919000000003",
        full_name="Suresh Patil (Demo Transporter)",
        password="DevProvider@123",
        roles=[RoleName.TRANSPORTER],
    )
    logistics_owner = _get_or_create_user(
        db,
        phone="+919000000004",
        full_name="Meera Deshmukh (Demo Logistics)",
        password="DevLogistics@123",
        roles=[RoleName.LOGISTICS_COMPANY],
    )
    _get_or_create_user(
        db,
        phone="+919000000005",
        full_name="Vikram Joshi (Demo Agent)",
        password="DevAgent@123",
        roles=[RoleName.AGENT],
    )
    _get_or_create_user(
        db,
        phone="+919000000006",
        full_name="Anand Kulkarni (Demo Business)",
        password="DevBusiness@123",
        roles=[RoleName.BUSINESS],
    )

    if db.execute(
        select(DriverProfile).where(DriverProfile.user_id == driver.id)
    ).scalar_one_or_none() is None:
        db.add(
            DriverProfile(
                user_id=driver.id,
                experience_years=6,
                address="Market Yard, Pune, Maharashtra",
                status=RecordStatus.ACTIVE.value,
            )
        )

    vehicle = db.execute(
        select(Vehicle).where(Vehicle.vehicle_number == "MH12DE0001")
    ).scalar_one_or_none()
    if vehicle is None:
        vehicle = Vehicle(
            owner_user_id=driver.id,
            organization_id=None,
            vehicle_number="MH12DE0001",
            vehicle_type="CONTAINER",
            truck_size="32FT_SXL",
            capacity_kg=9000,
            body_type="CLOSED",
            make="Tata",
            model="LPT 1618",
            status=VehicleStatus.ACTIVE.value,
        )
        db.add(vehicle)
        db.flush()
        db.add(
            DriverVehicleAssignment(
                driver_user_id=driver.id,
                vehicle_id=vehicle.id,
                is_primary=True,
                status=RecordStatus.ACTIVE.value,
            )
        )

    org = db.execute(
        select(Organization).where(Organization.name == "Sahyadri Demo Logistics Pvt Ltd")
    ).scalar_one_or_none()
    if org is None:
        org = Organization(
            name="Sahyadri Demo Logistics Pvt Ltd",
            organization_type=OrganizationType.LOGISTICS_COMPANY.value,
            business_address="Chakan MIDC Phase II, Pune, Maharashtra",
            status=RecordStatus.ACTIVE.value,
        )
        db.add(org)
        db.flush()
        db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=logistics_owner.id,
                organization_role=OrganizationRole.OWNER.value,
                status=MembershipStatus.ACTIVE.value,
            )
        )

    # Seed 15-day trial for demo driver and transporter if not present
    now = utcnow_naive()
    for user in (driver, transporter, admin):
        existing_sub = db.execute(
            select(Subscription).where(Subscription.user_id == user.id)
        ).first()
        if existing_sub is None:
            db.add(
                Subscription(
                    user_id=user.id,
                    plan_id=None,
                    start_date=now,
                    end_date=now + timedelta(days=15),
                    status=SubscriptionStatus.TRIAL.value,
                    trial_used=True,
                )
            )

    existing_loads = db.execute(select(Load.id)).first()
    if existing_loads is None:
        load1 = Load(
            posted_by_user_id=transporter.id,
            organization_id=None,
            required_vehicle_type="CONTAINER",
            required_truck_size="32FT_SXL",
            required_capacity_kg=8000,
            required_body_type="CLOSED",
            material="Auto Spare Parts",
            pickup_date=date.today() + timedelta(days=2),
            freight_amount=Decimal("24500.00"),
            currency="INR",
            notes="Loading at Pimpri industrial estate.",
            status=LoadStatus.AVAILABLE.value,
        )
        db.add(load1)
        db.flush()
        db.add_all(
            [
                LoadLocation(
                    load_id=load1.id,
                    location_type=LocationType.SOURCE.value,
                    address="Sector 7, Bhosari MIDC",
                    city="Pune",
                    state="Maharashtra",
                    postal_code="411026",
                ),
                LoadLocation(
                    load_id=load1.id,
                    location_type=LocationType.DESTINATION.value,
                    address="MIDC Waluj",
                    city="Chhatrapati Sambhajinagar",
                    state="Maharashtra",
                    postal_code="431136",
                ),
            ]
        )

        load2 = Load(
            posted_by_user_id=logistics_owner.id,
            organization_id=org.id,
            required_vehicle_type="CONTAINER",
            required_truck_size="32FT_SXL",
            required_capacity_kg=9000,
            required_body_type="CLOSED",
            material="Packaged FMCG Goods",
            pickup_date=date.today() + timedelta(days=3),
            freight_amount=Decimal("18000.00"),
            currency="INR",
            notes="Morning dock slot 09:00.",
            status=LoadStatus.AVAILABLE.value,
        )
        db.add(load2)
        db.flush()
        db.add_all(
            [
                LoadLocation(
                    load_id=load2.id,
                    location_type=LocationType.SOURCE.value,
                    address="Chakan MIDC Phase II",
                    city="Pune",
                    state="Maharashtra",
                    postal_code="410501",
                ),
                LoadLocation(
                    load_id=load2.id,
                    location_type=LocationType.DESTINATION.value,
                    address="Taloja MIDC",
                    city="Navi Mumbai",
                    state="Maharashtra",
                    postal_code="410208",
                ),
            ]
        )

    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed_demo_data(db)
    print("Seed completed successfully.")


if __name__ == "__main__":
    main()
