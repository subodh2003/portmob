"""KYC workflow, upload validation, subscription trial, and mock payment tests."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import RoleName
from app.models import Role, SubscriptionPlan, UserRole
from tests.conftest import auth_headers, login_via_otp


def _make_admin(client: TestClient, db_session: Session) -> str:
    token, admin_id = login_via_otp(client, "9300000001", "Admin Reviewer", ["TRANSPORTER"])
    admin_role = db_session.execute(
        select(Role).where(Role.name == RoleName.ADMIN.value)
    ).scalar_one()
    db_session.add(UserRole(user_id=admin_id, role_id=admin_role.id))
    db_session.commit()
    return token


def test_kyc_upload_validation_submission_and_admin_review(
    client: TestClient, db_session: Session
) -> None:
    driver_token, _ = login_via_otp(client, "9300000002", "Driver KYC Flow", ["DRIVER"])
    admin_token = _make_admin(client, db_session)

    # Reject executable / unsupported file extension
    bad_ext = client.post(
        "/api/v1/kyc/documents",
        headers=auth_headers(driver_token),
        data={"document_type": "DRIVING_LICENSE_DUMMY"},
        files={"file": ("malware.sh", b"#!/bin/sh\necho hi", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Reject spoofed PDF bytes
    spoofed = client.post(
        "/api/v1/kyc/documents",
        headers=auth_headers(driver_token),
        data={"document_type": "DRIVING_LICENSE_DUMMY"},
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
    )
    assert spoofed.status_code == 400

    # Valid dummy PNG upload
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    up = client.post(
        "/api/v1/kyc/documents",
        headers=auth_headers(driver_token),
        data={"document_type": "DRIVING_LICENSE_DUMMY"},
        files={"file": ("dummy.png", png_bytes, "image/png")},
    )
    assert up.status_code == 201

    sub = client.post("/api/v1/kyc/submit", headers=auth_headers(driver_token))
    assert sub.status_code == 200
    assert sub.json()["status"] == "SUBMITTED"
    case_id = sub.json()["id"]

    # Driver cannot call admin review endpoint
    assert (
        client.post(
            f"/api/v1/admin/kyc/{case_id}/review",
            headers=auth_headers(driver_token),
            json={"status": "VERIFIED"},
        ).status_code
        == 403
    )

    # Admin verifies KYC
    rev = client.post(
        f"/api/v1/admin/kyc/{case_id}/review",
        headers=auth_headers(admin_token),
        json={"status": "VERIFIED"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "VERIFIED"


def test_subscription_trial_and_mock_payment_flow(
    client: TestClient, db_session: Session
) -> None:
    user_token, user_id = login_via_otp(client, "9300000003", "Sub User", ["TRANSPORTER"])
    admin_token = _make_admin(client, db_session)

    # Initially no active access
    ent0 = client.get("/api/v1/subscriptions/me", headers=auth_headers(user_token)).json()
    assert ent0["has_active_access"] is False

    # Activate 15-day trial once; second call returns 409
    t1 = client.post("/api/v1/subscriptions/trial", headers=auth_headers(user_token))
    assert t1.status_code == 201
    t2 = client.post("/api/v1/subscriptions/trial", headers=auth_headers(user_token))
    assert t2.status_code == 409

    ent1 = client.get("/api/v1/subscriptions/me", headers=auth_headers(user_token)).json()
    assert ent1["has_active_access"] is True
    assert ent1["status"] == "TRIAL"

    # Seeded plans exist (1, 4, 8, 12 months) without invented prices
    plans = client.get("/api/v1/subscriptions/plans").json()
    assert [p["duration_days"] for p in plans] == [30, 120, 240, 365]
    assert plans[0]["price"] is None

    # Unpriced plan checkout fails cleanly until price is configured
    unpriced = client.post(
        "/api/v1/subscriptions/checkout",
        headers=auth_headers(user_token),
        json={"plan_id": plans[0]["id"]},
    )
    assert unpriced.status_code == 400

    # Configure a test price on plan 1 in DB and verify mock payment failure + success
    plan_obj = db_session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.id == plans[0]["id"])
    ).scalar_one()
    plan_obj.price = Decimal("999.00")
    db_session.commit()

    co_fail = client.post(
        "/api/v1/subscriptions/checkout",
        headers=auth_headers(user_token),
        json={"plan_id": plan_obj.id},
    )
    assert co_fail.status_code == 201
    fail_order_id = co_fail.json()["gateway_order_id"]

    ver_fail = client.post(
        f"/api/v1/subscriptions/payments/{fail_order_id}/mock-verify",
        headers=auth_headers(user_token),
        json={"outcome": "FAILED"},
    )
    assert ver_fail.status_code == 200
    assert ver_fail.json()["status"] == "FAILED"

    co_ok = client.post(
        "/api/v1/subscriptions/checkout",
        headers=auth_headers(user_token),
        json={"plan_id": plan_obj.id},
    )
    ok_order_id = co_ok.json()["gateway_order_id"]
    ver_ok = client.post(
        f"/api/v1/subscriptions/payments/{ok_order_id}/mock-verify",
        headers=auth_headers(user_token),
        json={"outcome": "SUCCEEDED"},
    )
    assert ver_ok.status_code == 200
    assert ver_ok.json()["status"] == "SUCCEEDED"

    ent2 = client.get("/api/v1/subscriptions/me", headers=auth_headers(user_token)).json()
    assert ent2["has_active_access"] is True
    assert ent2["status"] == "ACTIVE"

    # Dev admin override can simulate EXPIRED state
    exp = client.post(
        f"/api/v1/admin/subscriptions/users/{user_id}/dev-override",
        headers=auth_headers(admin_token),
        json={"status": "EXPIRED", "days_offset": -2},
    )
    assert exp.status_code == 200
    ent3 = client.get("/api/v1/subscriptions/me", headers=auth_headers(user_token)).json()
    assert ent3["has_active_access"] is False
