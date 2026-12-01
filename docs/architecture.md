# PortMob Architecture & Design Decisions

> **Scope**: Local development MVP only. Not approved for production deployment, real payment processing, or real Aadhaar/identity document collection.

## 1. System Overview

PortMob is a two-sided Indian transport load marketplace designed around strict information-asymmetry and privacy rules:

- **Load Providers** (`AGENT`, `TRANSPORTER`, `BUSINESS`, `LOGISTICS_COMPANY`) publish loads either individually or on behalf of an organization.
- **Drivers** (`DRIVER`) register vehicles, browse eligible available loads across all providers, and express interest (`load_enquiries`) in loads matching their vehicle specifications.
- **Admins** (`ADMIN`) review KYC submissions, inspect platform users/loads/subscriptions, and view audit logs.

## 2. Layered Backend Architecture (`backend/app/`)

```text
app/
├── api/            # FastAPI routers (HTTP request/response, status codes, pagination)
├── core/           # Settings (Pydantic v2), JWT/password security, logging, exceptions
├── db/             # SQLAlchemy 2.x engine/session, base metadata, local seed script
├── models/         # ORM models (MySQL 8 tables, FKs, constraints, indexes)
├── schemas/        # Pydantic v2 request/response DTOs and input validation
├── repositories/   # Parameterized SQLAlchemy data access helpers
├── services/       # Business rules, state machines, eligibility, entitlements, storage
├── permissions/    # Reusable auth/RBAC/ownership/org/KYC/subscription dependencies
└── main.py         # FastAPI application entrypoint
```

### Architectural Decisions

1. **Strict Separation of Driver vs. Provider Endpoints**
   - Provider endpoints live under `/api/v1/provider/...` and always scope queries by `posted_by_user_id` or `organization_id` membership.
   - Driver endpoints live under `/api/v1/driver/...` and filter loads by `status == 'AVAILABLE'` (and not expired) plus deterministic vehicle eligibility.
   - **No driver directory or driver-search endpoint exists anywhere in the API.** Provider visibility into driver details is exclusively through `/api/v1/provider/loads/{load_id}/enquiries`, after a driver submits an enquiry for that provider's load.
   - Non-existent vs. unauthorized private resources return consistent `404` / `403` responses without leaking another provider's load existence.

2. **Server-Side State Machines**
   - Load lifecycle: `DRAFT -> AVAILABLE -> ASSIGNED -> IN_TRANSIT -> DELIVERED -> COMPLETED`, and `AVAILABLE -> CANCELLED` (plus `DRAFT -> CANCELLED` if cancelled before publishing).
   - Enquiry lifecycle: `PENDING -> ACCEPTED | REJECTED | WITHDRAWN`.
   - KYC lifecycle: `NOT_STARTED -> SUBMITTED -> UNDER_REVIEW -> VERIFIED | REJECTED | REUPLOAD_REQUIRED`.
   - Transitions are validated exclusively in service layer functions inside database transactions (`SELECT ... FOR UPDATE` where contention is possible).

3. **Deterministic Eligibility Engine (No ML)**
   - A driver is eligible for a load if they have at least one `ACTIVE` assigned vehicle matching:
     - `vehicle_type == load.required_vehicle_type`
     - `body_type == load.required_body_type`
     - `truck_size == load.required_truck_size`
     - `capacity_kg >= load.required_capacity_kg`
   - Eligibility is evaluated deterministically both in load browsing and before creating an enquiry/assignment.

4. **UTC Storage & INR Precision**
   - All `DATETIME(6)` columns store naive/UTC timestamps consistently; API responses emit ISO-8601 UTC (`Z`). The Flutter client converts timestamps to local device time (`IST`).
   - All monetary values (`freight_amount`, `subscription_plans.price`, `payments.amount`) use `DECIMAL(12, 2)` / `DECIMAL(10, 2)` with `currency = 'INR'`.

5. **Private Local Document Storage**
   - KYC and vehicle documents are written to `PRIVATE_STORAGE_DIR` (outside any static-served route).
   - Uploads validate MIME/extension allowlist (`.jpg`, `.jpeg`, `.png`, `.pdf`), file magic header bytes, and `MAX_UPLOAD_SIZE_BYTES`.
   - Filenames are replaced with UUID-based safe paths resolved via `Path.resolve()` boundary checks to eliminate path traversal.
   - Downloads are served strictly via authenticated FastAPI `FileResponse` endpoints after verifying document ownership or `ADMIN` role.

6. **Development-Only Mock OTP & Mock Payments**
   - Mock OTP (`123456`) is accepted **only** when `APP_ENV == "development"` and `ENABLE_DEV_MOCK_OTP == True`.
   - Password hashing uses `argon2` via `pwdlib` (with secure random salt) alongside short-lived HS256 JWT access tokens.
   - Subscriptions support a 15-day trial and mock gateway orders (`MOCK_GATEWAY`), verified server-side before activating entitlements.

7. **Deferred External Integrations**
   - Maps/geocoding, SMS gateways, Firebase push notifications, and real payment gateways are intentionally deferred behind modular service interfaces (`NotificationService`, `PaymentGateway`, `LocationData`).
   - Load events generate in-app `notifications` records.

## 3. Flutter Mobile Architecture (`mobile/`)

- **Material 3** responsive mobile-first UI.
- **State Management**: `flutter_riverpod` (`StateNotifier` / `AsyncNotifier` providers).
- **Networking**: `dio` with auth interceptor attaching `Authorization: Bearer <token>` and typed error mapping.
- **Routing**: `go_router` with role-aware redirects (Driver vs. Provider vs. Admin).
- **Token Storage**: `flutter_secure_storage` (with configurable fallback when running in environments without keyring support).
- **Localization**: Custom lightweight localization delegate defaulting to **Marathi (`mr`)** with runtime switching to **English (`en`)**.
