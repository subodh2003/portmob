"""Load lifecycle, duplicate enquiry prevention, assignments, and pagination tests."""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, login_via_otp


def _setup_provider_and_driver(client: TestClient):
    p_token, _ = login_via_otp(client, "9200000001", "Provider Lifecycle", ["TRANSPORTER"])
    d_token, d_id = login_via_otp(client, "9200000002", "Driver Lifecycle", ["DRIVER"])
    client.post(
        "/api/v1/driver/vehicles",
        headers=auth_headers(d_token),
        json={
            "vehicle_number": "MH12LC1001",
            "vehicle_type": "OPEN_TRUCK",
            "truck_size": "19FT",
            "capacity_kg": 7000,
            "body_type": "OPEN",
            "make": "Ashok Leyland",
            "model": "Ecomet",
            "is_primary": True,
        },
    )
    return p_token, d_token, d_id


def test_load_lifecycle_enquiry_and_assignment_flow(client: TestClient) -> None:
    p_token, d_token, d_id = _setup_provider_and_driver(client)

    # Create as DRAFT first
    create_res = client.post(
        "/api/v1/provider/loads",
        headers=auth_headers(p_token),
        json={
            "required_vehicle_type": "OPEN_TRUCK",
            "required_truck_size": "19FT",
            "required_capacity_kg": 6000,
            "required_body_type": "OPEN",
            "material": "Agricultural Grain",
            "pickup_date": (date.today() + timedelta(days=1)).isoformat(),
            "freight_amount": "15500.50",
            "currency": "INR",
            "publish_immediately": False,
            "source": {
                "address": "Market Yard",
                "city": "Latur",
                "state": "Maharashtra",
                "postal_code": "413512",
            },
            "destination": {
                "address": "APMC Vashi",
                "city": "Navi Mumbai",
                "state": "Maharashtra",
                "postal_code": "400703",
            },
        },
    )
    assert create_res.status_code == 201
    load_id = create_res.json()["id"]
    assert create_res.json()["status"] == "DRAFT"

    # Cannot complete a DRAFT load directly
    bad_complete = client.post(
        f"/api/v1/provider/loads/{load_id}/complete", headers=auth_headers(p_token)
    )
    assert bad_complete.status_code == 400

    # Publish DRAFT -> AVAILABLE
    pub = client.post(
        f"/api/v1/provider/loads/{load_id}/publish", headers=auth_headers(p_token)
    )
    assert pub.status_code == 200
    assert pub.json()["status"] == "AVAILABLE"

    # Driver expresses interest; duplicate active enquiry fails with 409
    enq1 = client.post(
        f"/api/v1/driver/loads/{load_id}/enquiries",
        headers=auth_headers(d_token),
        json={"message": "Can pick up tomorrow"},
    )
    assert enq1.status_code == 201
    enq1_id = enq1.json()["id"]

    dup = client.post(
        f"/api/v1/driver/loads/{load_id}/enquiries",
        headers=auth_headers(d_token),
        json={"message": "Duplicate"},
    )
    assert dup.status_code == 409

    # Withdraw and re-enquire works
    wd = client.post(
        f"/api/v1/driver/enquiries/{enq1_id}/withdraw", headers=auth_headers(d_token)
    )
    assert wd.status_code == 200
    enq2 = client.post(
        f"/api/v1/driver/loads/{load_id}/enquiries",
        headers=auth_headers(d_token),
        json={"message": "Re-enquiring"},
    )
    assert enq2.status_code == 201
    enq2_id = enq2.json()["id"]

    # Accept enquiry & assign driver
    acc = client.post(
        f"/api/v1/provider/enquiries/{enq2_id}/accept", headers=auth_headers(p_token)
    )
    assert acc.status_code == 200

    assign = client.post(
        f"/api/v1/provider/loads/{load_id}/assign",
        headers=auth_headers(p_token),
        json={"driver_user_id": d_id},
    )
    assert assign.status_code == 201
    assignment_id = assign.json()["id"]

    # Driver cannot jump directly to COMPLETED
    bad_driver_status = client.post(
        f"/api/v1/driver/assignments/{assignment_id}/status",
        headers=auth_headers(d_token),
        json={"status": "COMPLETED"},
    )
    assert bad_driver_status.status_code == 400

    # Driver progresses ASSIGNED -> IN_TRANSIT -> DELIVERED
    t1 = client.post(
        f"/api/v1/driver/assignments/{assignment_id}/status",
        headers=auth_headers(d_token),
        json={"status": "IN_TRANSIT"},
    )
    assert t1.status_code == 200
    t2 = client.post(
        f"/api/v1/driver/assignments/{assignment_id}/status",
        headers=auth_headers(d_token),
        json={"status": "DELIVERED"},
    )
    assert t2.status_code == 200

    # Provider marks DELIVERED -> COMPLETED
    comp = client.post(
        f"/api/v1/provider/loads/{load_id}/complete", headers=auth_headers(p_token)
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "COMPLETED"


def test_pagination_max_page_size_enforced(client: TestClient) -> None:
    p_token, _ = login_via_otp(client, "9200000010", "Pag Provider", ["AGENT"])
    res = client.get("/api/v1/provider/loads?page_size=100", headers=auth_headers(p_token))
    assert res.status_code == 422
