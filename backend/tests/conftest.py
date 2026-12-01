"""Pytest configuration and MySQL 8 test fixtures.

Tests intentionally require a real MySQL 8 database via TEST_DATABASE_URL
and never silently fall back to SQLite.
"""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.db.seed import seed_reference_data
from app.db.session import get_db
from app.main import create_app

DEFAULT_TEST_DB_URL = (
    "mysql+pymysql://portmob_user:portmob_dev_password@127.0.0.1:3306/portmob_test?charset=utf8mb4"
)


@pytest.fixture(scope="session")
def test_engine():
    test_db_url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB_URL)
    engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    with test_engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f"TRUNCATE TABLE `{table.name}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))

    session = TestingSessionLocal()
    try:
        seed_reference_data(session)
        session.commit()
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ENABLE_DEV_MOCK_OTP", "true")
    monkeypatch.setenv("DEV_MOCK_OTP", "123456")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("PRIVATE_STORAGE_DIR", str(tmp_path / "private_storage"))
    get_settings.cache_clear()

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login_via_otp(
    client: TestClient,
    phone: str,
    full_name: str,
    roles: list[str] | None = None,
) -> tuple[str, int]:
    resp = client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": phone, "otp": "123456", "full_name": full_name},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    token = data["access_token"]
    user_id = data["user"]["id"]
    if roles:
        onboard = client.post(
            "/api/v1/auth/onboarding/roles",
            headers=auth_headers(token),
            json={"roles": roles},
        )
        assert onboard.status_code == 200, onboard.text
        token = onboard.json()["access_token"]
    return token, user_id
