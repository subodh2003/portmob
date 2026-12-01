# PortMob API Documentation (v1)

Base URL (local): `http://127.0.0.1:8000/api/v1`

Interactive OpenAPI docs when running locally:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Authentication & Onboarding

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Database and service health check |
| `POST` | `/auth/request-otp` | Public | Request OTP for phone (dev mode uses mock `123456`) |
| `POST` | `/auth/verify-otp` | Public | Verify OTP and issue JWT access token |
| `POST` | `/auth/register-password` | Public | Optional phone + password registration |
| `POST` | `/auth/login-password` | Public | Login with phone + password |
| `GET` | `/auth/me` | Bearer | Current authenticated user, roles, organizations, entitlement |
| `POST` | `/auth/onboarding/roles` | Bearer | Select/add allowed initial roles & profile details |

## Driver Endpoints (`DRIVER` role required)

| Method | Path | Description |
|---|---|---|
| `GET` | `/driver/profile` | Get driver profile |
| `PUT` | `/driver/profile` | Create/update driver profile |
| `GET` | `/driver/vehicles` | List vehicles owned/assigned to driver |
| `POST` | `/driver/vehicles` | Register a vehicle and assign to driver |
| `POST` | `/driver/vehicles/{vehicle_id}/documents` | Upload private vehicle document |
| `GET` | `/driver/vehicles/{vehicle_id}/documents/{doc_id}/download` | Authorized download of vehicle document |
| `GET` | `/driver/loads` | Browse/search/filter eligible `AVAILABLE` loads (paginated, max 50) |
| `GET` | `/driver/loads/{load_id}` | View eligible load details |
| `POST` | `/driver/loads/{load_id}/enquiries` | Express interest in an eligible load |
| `GET` | `/driver/enquiries` | List driver's own enquiries (paginated) |
| `POST` | `/driver/enquiries/{enquiry_id}/withdraw` | Withdraw a `PENDING` enquiry |
| `GET` | `/driver/assignments` | List driver's own load assignments (paginated) |
| `POST` | `/driver/assignments/{assignment_id}/status` | Update transit/delivery progress (`IN_TRANSIT`, `DELIVERED`) |

## Provider Endpoints (`AGENT`, `TRANSPORTER`, `BUSINESS`, `LOGISTICS_COMPANY`)

| Method | Path | Description |
|---|---|---|
| `POST` | `/provider/loads` | Create a load (requires valid source & destination) |
| `GET` | `/provider/loads` | List ONLY loads owned by user or authorized org (paginated) |
| `GET` | `/provider/loads/{load_id}` | View own/org load details |
| `PATCH` | `/provider/loads/{load_id}` | Edit own/org load |
| `POST` | `/provider/loads/{load_id}/publish` | Transition `DRAFT -> AVAILABLE` |
| `POST` | `/provider/loads/{load_id}/cancel` | Transition `DRAFT`/`AVAILABLE -> CANCELLED` |
| `POST` | `/provider/loads/{load_id}/complete` | Transition `DELIVERED -> COMPLETED` |
| `GET` | `/provider/loads/{load_id}/enquiries` | List enquiries for own/org load (reveals relevant driver details) |
| `POST` | `/provider/enquiries/{enquiry_id}/accept` | Accept enquiry (`PENDING -> ACCEPTED`) |
| `POST` | `/provider/enquiries/{enquiry_id}/reject` | Reject enquiry (`PENDING -> REJECTED`) |
| `POST` | `/provider/loads/{load_id}/assign` | Assign load to an interested/accepted driver |
| `POST` | `/organizations` | Create organization & become `OWNER` |
| `GET` | `/organizations` | List user's organizations |
| `GET` | `/organizations/{org_id}/members` | List members of authorized org |
| `POST` | `/organizations/{org_id}/members` | Add employee (`ADMIN` or `OPERATOR`) |

> **Privacy Guarantee**: No `/provider/drivers` or driver search API exists.

## KYC, Subscriptions & Notifications

| Method | Path | Description |
|---|---|---|
| `GET` | `/kyc/me` | View own KYC case, documents, and role-specific requirements |
| `POST` | `/kyc/documents` | Upload private KYC document |
| `POST` | `/kyc/submit` | Submit KYC case for review |
| `GET` | `/kyc/documents/{doc_id}/download` | Authorized download (owner or `ADMIN` only) |
| `GET` | `/subscriptions/plans` | List active subscription plans |
| `GET` | `/subscriptions/me` | Get active trial/subscription status and entitlement |
| `POST` | `/subscriptions/trial` | Activate 15-day trial (if unused) |
| `POST` | `/subscriptions/checkout` | Create mock payment order for a plan |
| `POST` | `/subscriptions/payments/{order_id}/mock-verify` | Simulate mock payment success/failure server-side |
| `GET` | `/notifications` | List authenticated user's notifications (paginated) |
| `POST` | `/notifications/{notification_id}/read` | Mark notification read |

## Admin Endpoints (`ADMIN` role required)

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/users` | Paginated user list + status filter |
| `PATCH` | `/admin/users/{user_id}/status` | Activate/suspend user |
| `GET` | `/admin/loads` | Paginated platform loads overview |
| `GET` | `/admin/kyc` | List KYC cases for review |
| `POST` | `/admin/kyc/{kyc_case_id}/review` | Transition KYC (`UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `REUPLOAD_REQUIRED`) |
| `GET` | `/admin/subscriptions` | List subscriptions + dev helper to test active/expired/trial states |
| `GET` | `/admin/audit-logs` | Paginated audit log entries |
