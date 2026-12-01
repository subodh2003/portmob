"""Re-export all ORM models for metadata registration and imports."""

from app.models.driver import (
    DriverProfile,
    DriverVehicleAssignment,
    Vehicle,
    VehicleDocument,
)
from app.models.identity import Organization, OrganizationMember, Role, User, UserRole
from app.models.kyc import KycCase, KycDocument
from app.models.load import Load, LoadAssignment, LoadEnquiry, LoadLocation
from app.models.subscription import Payment, Subscription, SubscriptionPlan
from app.models.system import AuditLog, Notification

__all__ = [
    "AuditLog",
    "DriverProfile",
    "DriverVehicleAssignment",
    "KycCase",
    "KycDocument",
    "Load",
    "LoadAssignment",
    "LoadEnquiry",
    "LoadLocation",
    "Notification",
    "Organization",
    "OrganizationMember",
    "Payment",
    "Role",
    "Subscription",
    "SubscriptionPlan",
    "User",
    "UserRole",
    "Vehicle",
    "VehicleDocument",
]
