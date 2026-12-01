# Database Schema & Entity Relationships

All tables use **MySQL 8** (`InnoDB`, `utf8mb4_unicode_ci`), UTC timestamps (`DATETIME(6)`), and `DECIMAL` for INR currency amounts.

## Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    organizations ||--o{ organization_members : employs
    users ||--o{ organization_members : belongs_to

    users ||--o| driver_profiles : has
    users ||--o{ vehicles : owns
    organizations ||--o{ vehicles : owns
    users ||--o{ driver_vehicle_assignments : drives
    vehicles ||--o{ driver_vehicle_assignments : assigned_to
    vehicles ||--o{ vehicle_documents : has

    users ||--o{ loads : posts
    organizations ||--o{ loads : owns
    loads ||--|{ load_locations : has_source_dest
    loads ||--o{ load_enquiries : receives
    users ||--o{ load_enquiries : submits
    loads ||--o{ load_assignments : assigned_via
    users ||--o{ load_assignments : assigned_driver

    users ||--o{ kyc_cases : submits
    kyc_cases ||--o{ kyc_documents : contains

    subscription_plans ||--o{ subscriptions : defines
    users ||--o{ subscriptions : holds
    subscriptions ||--o{ payments : paid_by
    users ||--o{ payments : pays

    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
```

## Tables Summary

### 1. Identity & Roles
- **`users`**: `id`, `phone` (unique, normalized E.164), `email` (nullable, unique), `password_hash` (nullable), `full_name`, `account_status`, `created_at`, `updated_at`.
- **`roles`**: `id`, `name` (`DRIVER`, `AGENT`, `TRANSPORTER`, `BUSINESS`, `LOGISTICS_COMPANY`, `ADMIN`).
- **`user_roles`**: `id`, `user_id` (FK -> `users.id`), `role_id` (FK -> `roles.id`), `UNIQUE(user_id, role_id)`.

### 2. Organizations
- **`organizations`**: `id`, `name`, `organization_type`, `business_address`, `status`, `created_at`, `updated_at`.
- **`organization_members`**: `id`, `organization_id` (FK -> `organizations.id`), `user_id` (FK -> `users.id`), `organization_role` (`OWNER`, `ADMIN`, `OPERATOR`), `status`, `created_at`, `UNIQUE(organization_id, user_id)`.

### 3. Driver & Vehicle Information
- **`driver_profiles`**: `id`, `user_id` (FK -> `users.id`, `UNIQUE`), `experience_years`, `address`, `status`, `created_at`, `updated_at`.
- **`vehicles`**: `id`, `owner_user_id` (FK -> `users.id`, nullable), `organization_id` (FK -> `organizations.id`, nullable), `vehicle_number` (`UNIQUE`), `vehicle_type`, `truck_size`, `capacity_kg`, `body_type`, `make`, `model`, `status`, `created_at`, `updated_at`.
- **`driver_vehicle_assignments`**: `id`, `driver_user_id` (FK -> `users.id`), `vehicle_id` (FK -> `vehicles.id`), `is_primary`, `status`, `created_at`.
- **`vehicle_documents`**: `id`, `vehicle_id` (FK -> `vehicles.id`), `document_type`, `private_file_path`, `expiry_date`, `verification_status`, `created_at`.

### 4. Loads & Locations
- **`loads`**: `id`, `posted_by_user_id` (FK -> `users.id`), `organization_id` (FK -> `organizations.id`, nullable), `required_vehicle_type`, `required_truck_size`, `required_capacity_kg`, `required_body_type`, `material`, `pickup_date`, `freight_amount` (`DECIMAL(12,2)`), `currency` (`INR`), `notes`, `status`, `expires_at`, `created_at`, `updated_at`.
- **`load_locations`**: `id`, `load_id` (FK -> `loads.id`), `location_type` (`SOURCE` | `DESTINATION`), `address`, `city`, `state`, `postal_code`, `latitude` (`DECIMAL(9,6)`, nullable), `longitude` (`DECIMAL(9,6)`, nullable), `external_place_id` (nullable), `created_at`, `UNIQUE(load_id, location_type)`.

### 5. Enquiries & Assignments
- **`load_enquiries`**: `id`, `load_id` (FK -> `loads.id`), `driver_user_id` (FK -> `users.id`), `message`, `status` (`PENDING`, `ACCEPTED`, `REJECTED`, `WITHDRAWN`), `active_flag` (generated column `IF(status IN ('PENDING','ACCEPTED'), 1, NULL)`), `UNIQUE(load_id, driver_user_id, active_flag)`, `created_at`, `updated_at`.
- **`load_assignments`**: `id`, `load_id` (FK -> `loads.id`), `driver_user_id` (FK -> `users.id`), `assigned_by_user_id` (FK -> `users.id`), `status` (`ASSIGNED`, `IN_TRANSIT`, `DELIVERED`, `COMPLETED`, `CANCELLED`), `active_flag` (generated column `IF(status IN ('ASSIGNED','IN_TRANSIT'), 1, NULL)`), `UNIQUE(load_id, active_flag)`, `assigned_at`, `completed_at`.

### 6. KYC
- **`kyc_cases`**: `id`, `user_id` (FK -> `users.id`), `status` (`NOT_STARTED`, `SUBMITTED`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `REUPLOAD_REQUIRED`), `submitted_at`, `reviewed_at`, `reviewed_by_user_id` (FK -> `users.id`, nullable), `rejection_reason`, `created_at`, `updated_at`.
- **`kyc_documents`**: `id`, `kyc_case_id` (FK -> `kyc_cases.id`), `document_type`, `private_file_path`, `verification_status`, `rejection_reason`, `created_at`.

### 7. Subscriptions & Payments
- **`subscription_plans`**: `id`, `name` (`UNIQUE`), `duration_days`, `price` (`DECIMAL(10,2)`, nullable until finalized), `is_active`.
  - Seeded durations: 1 month (`30`), 4 months (`120`), 8 months (`240`), 12 months (`365`).
- **`subscriptions`**: `id`, `user_id` (FK -> `users.id`), `plan_id` (FK -> `subscription_plans.id`, nullable for trial), `start_date`, `end_date`, `status` (`TRIAL`, `ACTIVE`, `EXPIRED`, `CANCELLED`, `PENDING_PAYMENT`), `trial_used`, `created_at`, `updated_at`.
- **`payments`**: `id`, `user_id` (FK -> `users.id`), `subscription_id` (FK -> `subscriptions.id`), `gateway`, `gateway_order_id` (`UNIQUE`), `gateway_payment_id`, `amount` (`DECIMAL(10,2)`), `currency`, `status`, `paid_at`, `created_at`.

### 8. Notifications & Auditing
- **`notifications`**: `id`, `user_id` (FK -> `users.id`), `type`, `title`, `message`, `reference_type`, `reference_id`, `is_read`, `created_at`.
- **`audit_logs`**: `id`, `user_id` (FK -> `users.id`, nullable), `action`, `entity_type`, `entity_id`, `created_at`.

## Key Indexes

- `users`: `phone` (unique), `email` (unique), `account_status`
- `user_roles`: `(user_id, role_id)` (unique), `role_id`
- `organization_members`: `(organization_id, user_id)` (unique), `user_id`
- `loads`: `(status, pickup_date)`, `(posted_by_user_id, status)`, `(organization_id, status)`, `(required_vehicle_type, required_truck_size, required_body_type, required_capacity_kg)`
- `load_locations`: `(load_id, location_type)` (unique), `(location_type, city, state)`
- `load_enquiries`: `(load_id, status)`, `(driver_user_id, status)`
- `load_assignments`: `(driver_user_id, status)`, `(load_id, status)`
- `subscriptions`: `(user_id, status, end_date)`
- `notifications`: `(user_id, is_read, created_at)`
- `audit_logs`: `(entity_type, entity_id)`, `(user_id, created_at)`
