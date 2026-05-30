"""
test_vehicles.py — Integration tests for /api/vehicles endpoints.

Covers:
  GET  /api/vehicles
  POST /api/vehicles
  GET  /api/vehicles/:id
  PUT  /api/vehicles/:id
  GET  /api/vehicles/:id/history
"""

import uuid
import pytest
import requests
from conftest import skip_if_api_down

pytestmark = [pytest.mark.integration, skip_if_api_down]


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

def _unique_email() -> str:
    return f"vcust_{uuid.uuid4().hex[:8]}@greasynuts-test.com"


def _unique_phone() -> str:
    suffix = str(uuid.uuid4().int)[:10]
    return f"+1{suffix}"


def _unique_vin() -> str:
    """Generate a valid-format 17-char VIN (no I, O, Q)."""
    chars = "ABCDEFGHJKLMNPRSTUVWXYZ1234567890"
    import random
    return "".join(random.choices(chars, k=17))


def _create_customer(base_url: str, headers: dict) -> str:
    """Create a customer and return its customer_id."""
    payload = {
        "first_name": "Veh",
        "last_name": "Owner",
        "email": _unique_email(),
        "phone": _unique_phone(),
    }
    resp = requests.post(f"{base_url}/customers", json=payload, headers=headers)
    assert resp.status_code == 201, f"Customer creation failed: {resp.text}"
    return resp.json()["data"]["customer_id"]


def _create_vehicle(base_url: str, headers: dict, customer_id: str, overrides: dict = None) -> dict:
    """Create a vehicle and return its data dict."""
    payload = {
        "customer_id": customer_id,
        "vin": _unique_vin(),
        "make": "Toyota",
        "model": "Camry",
        "year": 2020,
        "color": "Blue",
        "license_plate": f"TEST{uuid.uuid4().hex[:4].upper()}",
        "current_mileage": 15000,
    }
    if overrides:
        payload.update(overrides)
    resp = requests.post(f"{base_url}/vehicles", json=payload, headers=headers)
    assert resp.status_code == 201, f"Vehicle creation failed: {resp.text}"
    return resp.json()["data"]


# --------------------------------------------------------------------------- #
# Shared session-scoped fixtures for this module                               #
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="class")
def customer_id(base_url, auth_headers):
    return _create_customer(base_url, auth_headers)


# --------------------------------------------------------------------------- #
# GET /api/vehicles                                                            #
# --------------------------------------------------------------------------- #

class TestListVehicles:
    def test_list_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/vehicles", headers=auth_headers)
        assert resp.status_code == 200

    def test_list_response_structure(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/vehicles", headers=auth_headers)
        body = resp.json()
        assert "data" in body
        assert "vehicles" in body["data"]
        assert "count" in body["data"]

    def test_list_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/vehicles")
        assert resp.status_code == 401

    def test_list_filter_by_customer(self, base_url, auth_headers, customer_id):
        _create_vehicle(base_url, auth_headers, customer_id)
        resp = requests.get(
            f"{base_url}/vehicles",
            params={"customer_id": customer_id},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        for v in body["data"]["vehicles"]:
            assert v["customer_id"] == customer_id

    def test_list_with_limit(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/vehicles",
            params={"limit": 3},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["count"] <= 3


# --------------------------------------------------------------------------- #
# POST /api/vehicles                                                           #
# --------------------------------------------------------------------------- #

class TestCreateVehicle:
    def test_create_vehicle_success(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        assert "vehicle_id" in vehicle
        assert vehicle["make"] == "Toyota"
        assert vehicle["customer_id"] == customer_id

    def test_create_vehicle_minimal(self, base_url, auth_headers, customer_id):
        """Only mandatory fields."""
        payload = {
            "customer_id": customer_id,
            "vin": _unique_vin(),
            "make": "Ford",
            "model": "F-150",
            "year": 2019,
        }
        resp = requests.post(f"{base_url}/vehicles", json=payload, headers=auth_headers)
        assert resp.status_code == 201

    def test_create_vehicle_duplicate_vin(self, base_url, auth_headers, customer_id):
        vin = _unique_vin()
        _create_vehicle(base_url, auth_headers, customer_id, {"vin": vin})
        resp = requests.post(
            f"{base_url}/vehicles",
            json={
                "customer_id": customer_id,
                "vin": vin,
                "make": "Honda",
                "model": "Civic",
                "year": 2021,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 409

    def test_create_vehicle_invalid_vin(self, base_url, auth_headers, customer_id):
        resp = requests.post(
            f"{base_url}/vehicles",
            json={
                "customer_id": customer_id,
                "vin": "TOOSHORT",
                "make": "Honda",
                "model": "Civic",
                "year": 2021,
            },
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    def test_create_vehicle_invalid_year(self, base_url, auth_headers, customer_id):
        resp = requests.post(
            f"{base_url}/vehicles",
            json={
                "customer_id": customer_id,
                "vin": _unique_vin(),
                "make": "Honda",
                "model": "Civic",
                "year": 1800,
            },
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    def test_create_vehicle_nonexistent_customer(self, base_url, auth_headers):
        resp = requests.post(
            f"{base_url}/vehicles",
            json={
                "customer_id": "cust_doesnotexist999",
                "vin": _unique_vin(),
                "make": "BMW",
                "model": "3 Series",
                "year": 2022,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_create_vehicle_unauthenticated(self, base_url, customer_id):
        resp = requests.post(
            f"{base_url}/vehicles",
            json={
                "customer_id": customer_id,
                "vin": _unique_vin(),
                "make": "Tesla",
                "model": "Model 3",
                "year": 2023,
            },
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/vehicles/:id                                                        #
# --------------------------------------------------------------------------- #

class TestGetVehicle:
    def test_get_existing_vehicle(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        vid = vehicle["vehicle_id"]
        resp = requests.get(f"{base_url}/vehicles/{vid}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["vehicle_id"] == vid

    def test_get_nonexistent_vehicle(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/vehicles/veh_doesnotexist999",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_unauthenticated(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        resp = requests.get(f"{base_url}/vehicles/{vehicle['vehicle_id']}")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/vehicles/:id                                                        #
# --------------------------------------------------------------------------- #

class TestUpdateVehicle:
    def test_update_vehicle_mileage(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        vid = vehicle["vehicle_id"]
        resp = requests.put(
            f"{base_url}/vehicles/{vid}",
            json={"current_mileage": 20000},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert int(resp.json()["data"]["current_mileage"]) == 20000

    def test_update_vehicle_color(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        vid = vehicle["vehicle_id"]
        resp = requests.put(
            f"{base_url}/vehicles/{vid}",
            json={"color": "Red"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["color"] == "Red"

    def test_update_nonexistent_vehicle(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/vehicles/veh_doesnotexist999",
            json={"color": "Green"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_unauthenticated(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        resp = requests.put(
            f"{base_url}/vehicles/{vehicle['vehicle_id']}",
            json={"color": "Purple"},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/vehicles/:id/history                                                #
# --------------------------------------------------------------------------- #

class TestVehicleHistory:
    def test_history_returns_200(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        vid = vehicle["vehicle_id"]
        resp = requests.get(f"{base_url}/vehicles/{vid}/history", headers=auth_headers)
        assert resp.status_code == 200

    def test_history_structure(self, base_url, auth_headers, customer_id):
        vehicle = _create_vehicle(base_url, auth_headers, customer_id)
        vid = vehicle["vehicle_id"]
        resp = requests.get(f"{base_url}/vehicles/{vid}/history", headers=auth_headers)
        body = resp.json()
        assert "data" in body
        assert "work_orders" in body["data"]
        assert isinstance(body["data"]["work_orders"], list)

    def test_history_nonexistent_vehicle(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/vehicles/veh_doesnotexist999/history",
            headers=auth_headers,
        )
        assert resp.status_code == 404
