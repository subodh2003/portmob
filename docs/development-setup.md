# Local Development Setup

## Prerequisites

- **Python 3.12+**
- **MySQL 8.0+**
- **Flutter SDK (3.24+ / Dart 3.5+)** for running the mobile/web client
- **Git**

> **Note**: This MVP runs strictly locally without paid hosting, SMS gateways, Google Maps, or live payment gateways.

## 1. MySQL 8 Setup

Start MySQL 8 locally and create the development database and user:

```sql
CREATE DATABASE portmob_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE portmob_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'portmob_user'@'localhost' IDENTIFIED BY 'portmob_dev_password';
CREATE USER 'portmob_user'@'127.0.0.1' IDENTIFIED BY 'portmob_dev_password';

GRANT ALL PRIVILEGES ON portmob_dev.* TO 'portmob_user'@'localhost';
GRANT ALL PRIVILEGES ON portmob_dev.* TO 'portmob_user'@'127.0.0.1';
GRANT ALL PRIVILEGES ON portmob_test.* TO 'portmob_user'@'localhost';
GRANT ALL PRIVILEGES ON portmob_test.* TO 'portmob_user'@'127.0.0.1';
FLUSH PRIVILEGES;
```

## 2. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set a random `JWT_SECRET_KEY` (at least 32 characters).

Run Alembic migrations and seed synthetic development data:

```bash
alembic upgrade head
python -m app.db.seed
```

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 3. Running Backend Tests

Tests run against MySQL (`portmob_test` by default via `TEST_DATABASE_URL`, or configured in `.env.test` / environment variable):

```bash
cd backend
source .venv/bin/activate
TEST_DATABASE_URL="mysql+pymysql://portmob_user:portmob_dev_password@127.0.0.1:3306/portmob_test?charset=utf8mb4" pytest -v
```

## 4. Flutter Client Setup

```bash
cd mobile
flutter pub get
```

### API Base URL Configuration

Never hardcode `localhost` in source files. Pass `API_BASE_URL` using `--dart-define`:

- **Chrome / Web**:
  ```bash
  flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8000
  ```
- **Android Emulator** (`10.0.2.2` maps to host loopback):
  ```bash
  flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
  ```
- **Physical Android Device on same Wi-Fi/LAN**:
  Find your PC LAN IP (e.g., `ip addr` -> `192.168.1.50`) and run:
  ```bash
  flutter run --dart-define=API_BASE_URL=http://192.168.1.50:8000
  ```
  Ensure the backend runs with `--host 0.0.0.0`.

### Flutter Static Analysis & Tests

```bash
cd mobile
flutter analyze
flutter test
```

## 5. Development Demo Credentials

Seeded synthetic accounts (development mode mock OTP: `123456`):

| Role | Phone | Password (if password login) |
|---|---|---|
| `ADMIN` | `+919000000001` | `DevAdmin@123` |
| `DRIVER` | `+919000000002` | `DevDriver@123` |
| `TRANSPORTER` | `+919000000003` | `DevProvider@123` |
| `LOGISTICS_COMPANY` | `+919000000004` | `DevLogistics@123` |
| `AGENT` | `+919000000005` | `DevAgent@123` |
| `BUSINESS` | `+919000000006` | `DevBusiness@123` |

> **Warning**: Seed data uses synthetic placeholder phone numbers and dummy documents only. Never store real Aadhaar numbers, identity scans, or production secrets in the repository.
