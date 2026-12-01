# PortMob — Transport Load Marketplace (Local MVP)

> **Local Development MVP Only** — Not approved for production deployment, real financial transactions, or collecting real Aadhaar/identity documents.

PortMob connects Indian load providers (**Agent**, **Transporter**, **Business**, **Logistics Company**) with **Drivers** who have suitable vehicles.

## Key Capabilities & Privacy Guarantees

- **Strict Provider Isolation**: Providers can create, view, edit, and cancel only their own loads (or authorized organization loads). Providers can never browse another provider's private loads.
- **No Driver Directory**: Providers cannot search or list drivers. A driver initiates contact by expressing interest (`load_enquiries`), after which the provider can view that driver's relevant enquiry details.
- **Role-Based Access Control**: Enforced server-side across FastAPI dependencies and service guards for `DRIVER`, `AGENT`, `TRANSPORTER`, `BUSINESS`, `LOGISTICS_COMPANY`, and `ADMIN`.
- **Deterministic Eligibility**: Matches drivers to loads using `vehicle_type`, `truck_size`, `capacity_kg`, and `body_type`.
- **KYC & Subscriptions**: Role-aware KYC workflow with private local file storage (no public serving), 15-day trial, configurable plan durations (1, 4, 8, 12 months), and a local mock payment flow.
- **Flutter Material 3 Client**: Mobile-first client with Marathi default UI and English language toggle, Riverpod, Dio, `go_router`, and `flutter_secure_storage`.

## Repository Structure

```text
portmob/
├── backend/         # FastAPI + SQLAlchemy 2 + Alembic + PyMySQL + pytest
├── mobile/          # Flutter Material 3 client (Marathi default + English)
├── docs/            # Architecture, schema (ER diagram), API docs, local setup
├── .github/         # CI workflow for backend tests and Flutter analyze/test
├── .gitignore
└── README.md
```

## Documentation

- [Architecture & Decisions](docs/architecture.md)
- [Database Schema & ER Diagram](docs/database-schema.md)
- [API Documentation](docs/api-documentation.md)
- [Local Development Setup](docs/development-setup.md)

## Quick Start (Local Development)

### 1. MySQL 8 Setup

Create the local MySQL database and user (see [docs/development-setup.md](docs/development-setup.md) for details):

```sql
CREATE DATABASE portmob_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'portmob_user'@'localhost' IDENTIFIED BY 'portmob_dev_password';
GRANT ALL PRIVILEGES ON portmob_dev.* TO 'portmob_user'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with a random JWT_SECRET_KEY and your MySQL credentials
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Backend Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

### 4. Flutter Client

Configure `API_BASE_URL` via `--dart-define`:

- **Chrome / Web**: `http://127.0.0.1:8000`
- **Android Emulator**: `http://10.0.2.2:8000`
- **Physical Android Device (same LAN)**: `http://<YOUR_PC_LAN_IP>:8000`

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000
```
