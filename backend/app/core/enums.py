"""Domain enumerations shared across models, schemas, and services."""

from enum import StrEnum


class RoleName(StrEnum):
    DRIVER = "DRIVER"
    AGENT = "AGENT"
    TRANSPORTER = "TRANSPORTER"
    BUSINESS = "BUSINESS"
    LOGISTICS_COMPANY = "LOGISTICS_COMPANY"
    ADMIN = "ADMIN"


PROVIDER_ROLES: frozenset[RoleName] = frozenset(
    {
        RoleName.AGENT,
        RoleName.TRANSPORTER,
        RoleName.BUSINESS,
        RoleName.LOGISTICS_COMPANY,
    }
)

SELF_ONBOARDABLE_ROLES: frozenset[RoleName] = frozenset(
    {
        RoleName.DRIVER,
        RoleName.AGENT,
        RoleName.TRANSPORTER,
        RoleName.BUSINESS,
        RoleName.LOGISTICS_COMPANY,
    }
)


class AccountStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    INACTIVE = "INACTIVE"


class OrganizationType(StrEnum):
    AGENT = "AGENT"
    TRANSPORTER = "TRANSPORTER"
    BUSINESS = "BUSINESS"
    LOGISTICS_COMPANY = "LOGISTICS_COMPANY"


class OrganizationRole(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"


class MembershipStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INVITED = "INVITED"
    REMOVED = "REMOVED"


class RecordStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class VehicleStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    MAINTENANCE = "MAINTENANCE"


class LocationType(StrEnum):
    SOURCE = "SOURCE"
    DESTINATION = "DESTINATION"


class LoadStatus(StrEnum):
    DRAFT = "DRAFT"
    AVAILABLE = "AVAILABLE"
    ASSIGNED = "ASSIGNED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class EnquiryStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


class AssignmentStatus(StrEnum):
    ASSIGNED = "ASSIGNED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class KycStatus(StrEnum):
    NOT_STARTED = "NOT_STARTED"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    REUPLOAD_REQUIRED = "REUPLOAD_REQUIRED"


class DocumentVerificationStatus(StrEnum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    REUPLOAD_REQUIRED = "REUPLOAD_REQUIRED"


class SubscriptionStatus(StrEnum):
    TRIAL = "TRIAL"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    PENDING_PAYMENT = "PENDING_PAYMENT"


class PaymentStatus(StrEnum):
    CREATED = "CREATED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
