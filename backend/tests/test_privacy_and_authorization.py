"""Mandatory strict privacy and authorization scenario tests (Scenarios A-E)."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import RoleName
from app.models import Role, User, UserRole
from tests.conftest import auth_headers, login_via_otp


def _load_payload(material: str, source_city: str, dest_city: str, org_id: int | None = None):
    return {
        "organization_id": org_id,
        "required_vehicle_type": "CONTAINER",
        "required_truck_size": "32FT_SXL",
        "required_capacity_kg": 8000,
        "required_body_type": "CLOSED",
        "material": material,
        "pickup_date": (date.today() + timedelta(days=2)).isoformat(),
        "freight_amount": "25000.00",
        "currency": "INR",
        "publish_immediately": True,
        "source": {
            "address": "MIDC Sector 1",
            "city": source_city,
            "state": "Maharashtra",
            "postal_code": "411026",
        },
        "destination": {
            "address": "Industrial Area",
            "city": dest_city,
            "state": "Maharashtra",
            "postal_code": "400703",
        },
    }


def _register_driver_vehicle(client: TestClient, driver_token: str, number: str = "MH12AB1234"):
    resp = client.post(
        "/api/v1/driver/vehicles",
        headers=auth_headers(driver_token),
        json={
            "vehicle_number": number,
            "vehicle_type": "CONTAINER",
            "truck_size": "32FT_SXL",
            "capacity_kg": 9000,
            "body_type": "CLOSED",
            "make": "Tata",
            "model": "LPT 1618",
            "is_primary": True,
        },
    )
    assert resp.status_code == 201, resp.text


def test_scenario_a_provider_load_isolation(client: TestClient) -> None:
    provider_a_token, _ = login_via_otp(client, "9100000001", "Provider A", ["TRANSPORTER"])
    provider_b_token, _ = login_via_otp(client, "9100000002", "Provider B", ["AGENT"])

    res_a = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_a_token),
        json=_load_payload("Steel Coils", "Pune", "Navi Mumbai"),
    )
    assert res_a.status_code == 201
    load_a_id = res_a.json()["id"]

    res_b = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_b_token),
        json=_load_payload("Textile Bales", "Nashik", "Thane"),
    )
    assert res_b.status_code == 201
    load_b_id = res_b.json()["id"]

    # Provider A sees only Load A
    list_a = client.get("/api/v1/provider/loads", headers=auth_headers(provider_a_token))
    assert list_a.status_code == 200
    assert [item["id"] for item in list_a.json()["items"]] == [load_a_id]

    # Provider A cannot view, edit, or cancel Load B
    assert (
        client.get(
            f"/api/v1/provider/loads/{load_b_id}", headers=auth_headers(provider_a_token)
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/provider/loads/{load_b_id}",
            headers=auth_headers(provider_a_token),
            json={"material": "Tampered"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/provider/loads/{load_b_id}/cancel",
            headers=auth_headers(provider_a_token),
        ).status_code
        == 404
    )

    # Provider B cannot view, edit, or cancel Load A
    assert (
        client.get(
            f"/api/v1/provider/loads/{load_a_id}", headers=auth_headers(provider_b_token)
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/provider/loads/{load_a_id}",
            headers=auth_headers(provider_b_token),
            json={"material": "Tampered"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/provider/loads/{load_a_id}/cancel",
            headers=auth_headers(provider_b_token),
        ).status_code
        == 404
    )


def test_scenario_b_driver_sees_eligible_loads_across_providers(client: TestClient) -> None:
    provider_a_token, _ = login_via_otp(client, "9100000011", "Provider A", ["TRANSPORTER"])
    provider_b_token, _ = login_via_otp(client, "9100000012", "Provider B", ["BUSINESS"])
    driver_token, _ = login_via_otp(client, "9100000013", "Driver One", ["DRIVER"])
    _register_driver_vehicle(client, driver_token)

    load_a = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_a_token),
        json=_load_payload("Auto Parts", "Pune", "Mumbai"),
    ).json()["id"]
    load_b = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_b_token),
        json=_load_payload("Pharma Boxes", "Nagpur", "Pune"),
    ).json()["id"]

    # Create an ineligible load (different vehicle type)
    ineligible_payload = _load_payload("Sand", "Solapur", "Pune")
    ineligible_payload["required_vehicle_type"] = "TIPPER"
    ineligible_payload["required_body_type"] = "HYDRAULIC"
    load_ineligible = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_a_token),
        json=ineligible_payload,
    ).json()["id"]

    browse = client.get("/api/v1/driver/loads", headers=auth_headers(driver_token))
    assert browse.status_code == 200
    visible_ids = {item["id"] for item in browse.json()["items"]}
    assert load_a in visible_ids
    assert load_b in visible_ids
    assert load_ineligible not in visible_ids

    # Search filter by source city
    filtered = client.get(
        "/api/v1/driver/loads?source_city=Nagpur", headers=auth_headers(driver_token)
    )
    assert [item["id"] for item in filtered.json()["items"]] == [load_b]


def test_scenario_c_no_driver_directory_and_enquiry_gated_visibility(client: TestClient) -> None:
    # Verify OpenAPI exposes zero provider driver-directory/search routes
    openapi = client.get("/openapi.json").json()
    provider_paths = [p for p in openapi["paths"] if p.startswith("/api/v1/provider")]
    assert not any("driver" in p for p in provider_paths)

    provider_token, _ = login_via_otp(client, "9100000021", "Provider", ["LOGISTICS_COMPANY"])
    driver_token, driver_id = login_via_otp(client, "9100000022", "Driver Two", ["DRIVER"])
    _register_driver_vehicle(client, driver_token, "MH14XY9999")

    load_id = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_token),
        json=_load_payload("Electronics", "Pune", "Nashik"),
    ).json()["id"]

    # Before enquiry: 0 enquiries visible to provider
    enq_before = client.get(
        f"/api/v1/provider/loads/{load_id}/enquiries",
        headers=auth_headers(provider_token),
    )
    assert enq_before.status_code == 200
    assert enq_before.json()["items"] == []

    # Driver expresses interest
    enq_create = client.post(
        f"/api/v1/driver/loads/{load_id}/enquiries",
        headers=auth_headers(driver_token),
        json={"message": "Ready for tomorrow morning pickup"},
    )
    assert enq_create.status_code == 201

    # After enquiry: provider sees relevant driver details
    enq_after = client.get(
        f"/api/v1/provider/loads/{load_id}/enquiries",
        headers=auth_headers(provider_token),
    )
    assert enq_after.status_code == 200
    items = enq_after.json()["items"]
    assert len(items) == 1
    assert items[0]["driver"]["user_id"] == driver_id
    assert items[0]["driver"]["vehicles"][0]["vehicle_number"] == "MH14XY9999"


def test_scenario_d_enquiry_and_assignment_isolation(client: TestClient) -> None:
    provider_a_token, _ = login_via_otp(client, "9100000031", "Provider A", ["TRANSPORTER"])
    provider_b_token, _ = login_via_otp(client, "9100000032", "Provider B", ["TRANSPORTER"])
    driver_1_token, _ = login_via_otp(client, "9100000033", "Driver 1", ["DRIVER"])
    driver_2_token, _ = login_via_otp(client, "9100000034", "Driver 2", ["DRIVER"])
    _register_driver_vehicle(client, driver_1_token, "MH12AA1111")
    _register_driver_vehicle(client, driver_2_token, "MH12BB2222")

    load_a = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(provider_a_token),
        json=_load_payload("Cement Bags", "Solapur", "Pune"),
    ).json()["id"]

    enq_1 = client.post(
        f"/api/v1/driver/loads/{load_a}/enquiries",
        headers=auth_headers(driver_1_token),
        json={"message": "Driver 1 available"},
    ).json()["id"]

    # Driver 2 cannot see or withdraw Driver 1's enquiry
    d2_list = client.get("/api/v1/driver/enquiries", headers=auth_headers(driver_2_token)).json()
    assert d2_list["items"] == []
    assert (
        client.post(
            f"/api/v1/driver/enquiries/{enq_1}/withdraw",
            headers=auth_headers(driver_2_token),
        ).status_code
        == 404
    )

    # Provider B cannot view or accept Provider A's load enquiries
    assert (
        client.get(
            f"/api/v1/provider/loads/{load_a}/enquiries",
            headers=auth_headers(provider_b_token),
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/provider/enquiries/{enq_1}/accept",
            headers=auth_headers(provider_b_token),
        ).status_code
        == 404
    )


def test_scenario_e_kyc_document_authorization(
    client: TestClient, db_session: Session
) -> None:
    driver_token, _ = login_via_otp(client, "9100000041", "Driver KYC", ["DRIVER"])
    other_token, _ = login_via_otp(client, "9100000042", "Other User", ["TRANSPORTER"])
    admin_token, admin_id = login_via_otp(client, "9100000043", "Admin User", ["TRANSPORTER"])

    # Elevate admin_id cleanly in DB for test
    admin_role = db_session.execute(
        select(Role).where(Role.name == RoleName.ADMIN.value)
    ).scalar_one()
    db_session.add(UserRole(user_id=admin_id, role_id=admin_role.id))
    db_session.commit()
    assert db_session.execute(select(User).where(User.id == admin_id)).scalar_one()

    dummy_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    upload = client.post(
        "/api/v1/kyc/documents",
        headers=auth_headers(driver_token),
        data={"document_type": "DRIVING_LICENSE_DUMMY"},
        files={"file": ("dummy_license.pdf", dummy_pdf, "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]

    # Owner can download
    owner_dl = client.get(
        f"/api/v1/kyc/documents/{doc_id}/download", headers=auth_headers(driver_token)
    )
    assert owner_dl.status_code == 200
    assert owner_dl.content.startswith(b"%PDF-")

    # Other user is denied
    other_dl = client.get(
        f"/api/v1/kyc/documents/{doc_id}/download", headers=auth_headers(other_token)
    )
    assert other_dl.status_code == 403

    # Admin can download
    admin_dl = client.get(
        f"/api/v1/kyc/documents/{doc_id}/download", headers=auth_headers(admin_token)
    )
    assert admin_dl.status_code == 200
