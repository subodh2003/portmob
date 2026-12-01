"""Initial PortMob schema across identity, drivers, loads, KYC, subscriptions, and logs.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DATETIME_COL = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("account_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("phone"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_account_status", "users", ["account_status"])

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "user_roles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
    )
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"])

    op.create_table(
        "organizations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("organization_type", sa.String(length=32), nullable=False),
        sa.Column("business_address", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_organizations_type_status", "organizations", ["organization_type", "status"]
    )

    op.create_table(
        "organization_members",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("organization_role", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_org_member_org_user"),
    )
    op.create_index("ix_org_members_user_status", "organization_members", ["user_id", "status"])

    op.create_table(
        "driver_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("experience_years", sa.Integer(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "vehicles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("owner_user_id", sa.BigInteger(), nullable=True),
        sa.Column("organization_id", sa.BigInteger(), nullable=True),
        sa.Column("vehicle_number", sa.String(length=32), nullable=False),
        sa.Column("vehicle_type", sa.String(length=64), nullable=False),
        sa.Column("truck_size", sa.String(length=32), nullable=False),
        sa.Column("capacity_kg", sa.Integer(), nullable=False),
        sa.Column("body_type", sa.String(length=64), nullable=False),
        sa.Column("make", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vehicle_number"),
    )
    op.create_index(
        "ix_vehicles_specs",
        "vehicles",
        ["vehicle_type", "truck_size", "body_type", "capacity_kg"],
    )
    op.create_index("ix_vehicles_owner_user", "vehicles", ["owner_user_id"])
    op.create_index("ix_vehicles_org", "vehicles", ["organization_id"])

    op.create_table(
        "driver_vehicle_assignments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("driver_user_id", sa.BigInteger(), nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["driver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("driver_user_id", "vehicle_id", name="uq_driver_vehicle_pair"),
    )
    op.create_index(
        "ix_driver_vehicle_driver_status",
        "driver_vehicle_assignments",
        ["driver_user_id", "status"],
    )

    op.create_table(
        "vehicle_documents",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("private_file_path", sa.String(length=512), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vehicle_documents_vehicle", "vehicle_documents", ["vehicle_id"])

    op.create_table(
        "loads",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("posted_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=True),
        sa.Column("required_vehicle_type", sa.String(length=64), nullable=False),
        sa.Column("required_truck_size", sa.String(length=32), nullable=False),
        sa.Column("required_capacity_kg", sa.Integer(), nullable=False),
        sa.Column("required_body_type", sa.String(length=64), nullable=False),
        sa.Column("material", sa.String(length=150), nullable=False),
        sa.Column("pickup_date", sa.Date(), nullable=False),
        sa.Column("freight_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("expires_at", DATETIME_COL, nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["posted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_loads_status_pickup", "loads", ["status", "pickup_date"])
    op.create_index("ix_loads_provider_status", "loads", ["posted_by_user_id", "status"])
    op.create_index("ix_loads_org_status", "loads", ["organization_id", "status"])
    op.create_index(
        "ix_loads_vehicle_reqs",
        "loads",
        [
            "required_vehicle_type",
            "required_truck_size",
            "required_body_type",
            "required_capacity_kg",
        ],
    )

    op.create_table(
        "load_locations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("load_id", sa.BigInteger(), nullable=False),
        sa.Column("location_type", sa.String(length=16), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("postal_code", sa.String(length=16), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("external_place_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["load_id"], ["loads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("load_id", "location_type", name="uq_load_location_type"),
    )
    op.create_index(
        "ix_load_locations_type_city_state",
        "load_locations",
        ["location_type", "city", "state"],
    )

    op.create_table(
        "load_enquiries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("load_id", sa.BigInteger(), nullable=False),
        sa.Column("driver_user_id", sa.BigInteger(), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "active_flag",
            sa.Integer(),
            sa.Computed("IF(status IN ('PENDING', 'ACCEPTED'), 1, NULL)", persisted=True),
            nullable=True,
        ),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["load_id"], ["loads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["driver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "load_id",
            "driver_user_id",
            "active_flag",
            name="uq_load_enquiry_active_driver",
        ),
    )
    op.create_index("ix_load_enquiries_load_status", "load_enquiries", ["load_id", "status"])
    op.create_index(
        "ix_load_enquiries_driver_status", "load_enquiries", ["driver_user_id", "status"]
    )

    op.create_table(
        "load_assignments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("load_id", sa.BigInteger(), nullable=False),
        sa.Column("driver_user_id", sa.BigInteger(), nullable=False),
        sa.Column("assigned_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "active_flag",
            sa.Integer(),
            sa.Computed(
                "IF(status IN ('ASSIGNED', 'IN_TRANSIT', 'DELIVERED'), 1, NULL)",
                persisted=True,
            ),
            nullable=True,
        ),
        sa.Column("assigned_at", DATETIME_COL, nullable=False),
        sa.Column("completed_at", DATETIME_COL, nullable=True),
        sa.ForeignKeyConstraint(["load_id"], ["loads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["driver_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("load_id", "active_flag", name="uq_load_assignment_active"),
    )
    op.create_index(
        "ix_load_assignments_driver_status", "load_assignments", ["driver_user_id", "status"]
    )
    op.create_index("ix_load_assignments_load_status", "load_assignments", ["load_id", "status"])

    op.create_table(
        "kyc_cases",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("submitted_at", DATETIME_COL, nullable=True),
        sa.Column("reviewed_at", DATETIME_COL, nullable=True),
        sa.Column("reviewed_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kyc_cases_user_status", "kyc_cases", ["user_id", "status"])
    op.create_index("ix_kyc_cases_status", "kyc_cases", ["status"])

    op.create_table(
        "kyc_documents",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("kyc_case_id", sa.BigInteger(), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("private_file_path", sa.String(length=512), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["kyc_case_id"], ["kyc_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kyc_documents_case", "kyc_documents", ["kyc_case_id"])

    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=True),
        sa.Column("start_date", DATETIME_COL, nullable=False),
        sa.Column("end_date", DATETIME_COL, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("trial_used", sa.Boolean(), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.Column("updated_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["subscription_plans.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_subscriptions_user_status_end", "subscriptions", ["user_id", "status", "end_date"]
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("subscription_id", sa.BigInteger(), nullable=False),
        sa.Column("gateway", sa.String(length=32), nullable=False),
        sa.Column("gateway_order_id", sa.String(length=128), nullable=False),
        sa.Column("gateway_payment_id", sa.String(length=128), nullable=True),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("paid_at", DATETIME_COL, nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gateway_order_id"),
    )
    op.create_index("ix_payments_user_status", "payments", ["user_id", "status"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("reference_type", sa.String(length=64), nullable=True),
        sa.Column("reference_id", sa.BigInteger(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_notifications_user_read_created",
        "notifications",
        ["user_id", "is_read", "created_at"],
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", DATETIME_COL, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])
    op.create_index("ix_audit_logs_user_created", "audit_logs", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_logs_user_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_notifications_user_read_created", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_payments_user_status", table_name="payments")
    op.drop_table("payments")

    op.drop_index("ix_subscriptions_user_status_end", table_name="subscriptions")
    op.drop_table("subscriptions")

    op.drop_table("subscription_plans")

    op.drop_index("ix_kyc_documents_case", table_name="kyc_documents")
    op.drop_table("kyc_documents")

    op.drop_index("ix_kyc_cases_status", table_name="kyc_cases")
    op.drop_index("ix_kyc_cases_user_status", table_name="kyc_cases")
    op.drop_table("kyc_cases")

    op.drop_index("ix_load_assignments_load_status", table_name="load_assignments")
    op.drop_index("ix_load_assignments_driver_status", table_name="load_assignments")
    op.drop_table("load_assignments")

    op.drop_index("ix_load_enquiries_driver_status", table_name="load_enquiries")
    op.drop_index("ix_load_enquiries_load_status", table_name="load_enquiries")
    op.drop_table("load_enquiries")

    op.drop_index("ix_load_locations_type_city_state", table_name="load_locations")
    op.drop_table("load_locations")

    op.drop_index("ix_loads_vehicle_reqs", table_name="loads")
    op.drop_index("ix_loads_org_status", table_name="loads")
    op.drop_index("ix_loads_provider_status", table_name="loads")
    op.drop_index("ix_loads_status_pickup", table_name="loads")
    op.drop_table("loads")

    op.drop_index("ix_vehicle_documents_vehicle", table_name="vehicle_documents")
    op.drop_table("vehicle_documents")

    op.drop_index("ix_driver_vehicle_driver_status", table_name="driver_vehicle_assignments")
    op.drop_table("driver_vehicle_assignments")

    op.drop_index("ix_vehicles_org", table_name="vehicles")
    op.drop_index("ix_vehicles_owner_user", table_name="vehicles")
    op.drop_index("ix_vehicles_specs", table_name="vehicles")
    op.drop_table("vehicles")

    op.drop_table("driver_profiles")

    op.drop_index("ix_org_members_user_status", table_name="organization_members")
    op.drop_table("organization_members")

    op.drop_index("ix_organizations_type_status", table_name="organizations")
    op.drop_table("organizations")

    op.drop_index("ix_user_roles_role_id", table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_table("roles")

    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_table("users")
