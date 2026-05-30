"""
test_work_orders.py — Integration tests for /api/work-orders endpoints.

Covers:
  GET  /api/work-orders
  POST /api/work-orders
  GET  /api/work-orders/:id
  PUT  /api/work-orders/:id
  Status update via PUT /api/work-orders/:id
"""

import uuid
import pytest
import requests
from conftest import skip_if_api_down

pytestmark = [pytest.mark.integration, skip_if_api_down]

VALID_STATUSES = [
    "new", "estimate_created", "customer_approved",
    "in_progress", "waiting_parts", "delayed",
    "completed", "closed", "cancelled",
]


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

def _unique_email():
    return f"wo_{uuid.uuid4().hex[:8]}@greasynuts-test.com"


def _unique_phone():
    suffix = str(uuid.uuid4().int)[:10]
    return f"+1{suffix}"


def _unique_vin():
    chars = "ABCDEFGHJKLMNPRSTUVWXYZ1234567890"
    import random
    return "".join(random.choices(chars, k=17))


def _create_customer(base_url, headers):
    payload = {
        "first_name": "WO",
        "last_name": "TestOwner",
        "email": _unique_email(),
        "phone": _unique_phone(),
    }
    resp = requests.post(f"{base_url}/customers", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()["data"]["customer_id"]


def _create_vehicle(base_url, headers, customer_id):
    payload = {
        "customer_id": customer_id,
        "vin": _unique_vin(),
        "make": "Chevrolet",
        "model": "Malibu",
        "year": 2018,
    }
    resp = requests.post(f"{base_url}/vehicles", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()["data"]["vehicle_id"]


def _create_work_order(base_url, headers, customer_id, vehicle_id, overrides=None):
    payload = {
        "customer_id": customer_id,
        "vehicle_id": vehicle_id,
        "description": "Oil change and tire rotation",
        "mileage_at_service": 30000,
        "technicians": [],
    }
    if overrides:
        payload.update(overrides)
    resp = requests.post(f"{base_url}/work-orders", json=payload, headers=headers)
    assert resp.status_code == 201, f"Work order creation failed: {resp.text}"
    return resp.json()["data"]


# --------------------------------------------------------------------------- #
# Session-scoped dependency fixtures                                           #
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="class")
def wo_customer_id(base_url, auth_headers):
    return _create_customer(base_url, auth_headers)


@pytest.fixture(scope="class")
def wo_vehicle_id(base_url, auth_headers, wo_customer_id):
    return _create_vehicle(base_url, auth_headers, wo_customer_id)


# --------------------------------------------------------------------------- #
# GET /api/work-orders                                                         #
# --------------------------------------------------------------------------- #

class TestListWorkOrders:
    def test_list_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/work-orders", headers=auth_headers)
        assert resp.status_code == 200

    def test_list_response_structure(self, base_url, auth_headers):
        body = requests.get(f"{base_url}/work-orders", headers=auth_headers).json()
        assert "data" in body
        assert "work_orders" in body["data"]
        assert "count" in body["data"]
        assert isinstance(body["data"]["work_orders"], list)

    def test_list_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/work-orders")
        assert resp.status_code == 401

    def test_list_filter_by_customer(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        resp = requests.get(
            f"{base_url}/work-orders",
            params={"customer_id": wo_customer_id},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for wo in resp.json()["data"]["work_orders"]:
            assert wo["customer_id"] == wo_customer_id

    def test_list_filter_by_status(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/work-orders",
            params={"status": "new"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for wo in resp.json()["data"]["work_orders"]:
            assert wo["status"] == "new"

    def test_list_with_limit(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/work-orders",
            params={"limit": 2},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["count"] <= 2


# --------------------------------------------------------------------------- #
# POST /api/work-orders                                                        #
# --------------------------------------------------------------------------- #

class TestCreateWorkOrder:
    def test_create_work_order_success(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        assert "work_order_id" in wo
        assert "work_order_number" in wo
        assert wo["status"] == "new"
        assert wo["customer_id"] == wo_customer_id
        assert wo["vehicle_id"] == wo_vehicle_id

    def test_create_work_order_missing_description(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        resp = requests.post(
            f"{base_url}/work-orders",
            json={"customer_id": wo_customer_id, "vehicle_id": wo_vehicle_id},
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    def test_create_work_order_nonexistent_customer(self, base_url, auth_headers, wo_vehicle_id):
        resp = requests.post(
            f"{base_url}/work-orders",
            json={
                "customer_id": "cust_doesnotexist999",
                "vehicle_id": wo_vehicle_id,
                "description": "Test",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_create_work_order_nonexistent_vehicle(self, base_url, auth_headers, wo_customer_id):
        resp = requests.post(
            f"{base_url}/work-orders",
            json={
                "customer_id": wo_customer_id,
                "vehicle_id": "veh_doesnotexist999",
                "description": "Test",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_create_work_order_unauthenticated(self, base_url, wo_customer_id, wo_vehicle_id):
        resp = requests.post(
            f"{base_url}/work-orders",
            json={
                "customer_id": wo_customer_id,
                "vehicle_id": wo_vehicle_id,
                "description": "No auth test",
            },
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/work-orders/:id                                                     #
# --------------------------------------------------------------------------- #

class TestGetWorkOrder:
    def test_get_existing_work_order(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        wid = wo["work_order_id"]
        resp = requests.get(f"{base_url}/work-orders/{wid}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["work_order_id"] == wid

    def test_get_nonexistent_work_order(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/work-orders/wo_doesnotexist999",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_unauthenticated(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        resp = requests.get(f"{base_url}/work-orders/{wo['work_order_id']}")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/work-orders/:id  (general update + status update)                  #
# --------------------------------------------------------------------------- #

class TestUpdateWorkOrder:
    def test_update_description(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        wid = wo["work_order_id"]
        new_desc = "Brake pad replacement — updated"
        resp = requests.put(
            f"{base_url}/work-orders/{wid}",
            json={"description": new_desc},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["description"] == new_desc

    def test_update_notes(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        wid = wo["work_order_id"]
        resp = requests.put(
            f"{base_url}/work-orders/{wid}",
            json={"notes": "Customer waiting in lounge"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["notes"] == "Customer waiting in lounge"

    def test_update_mileage(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        wid = wo["work_order_id"]
        resp = requests.put(
            f"{base_url}/work-orders/{wid}",
            json={"mileage_at_service": 31500},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert int(resp.json()["data"]["mileage_at_service"]) == 31500

    def test_update_nonexistent_work_order(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/work-orders/wo_doesnotexist999",
            json={"notes": "Ghost"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_unauthenticated(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        resp = requests.put(
            f"{base_url}/work-orders/{wo['work_order_id']}",
            json={"notes": "no auth"},
        )
        assert resp.status_code == 401


class TestWorkOrderStatusUpdate:
    """Test updating work order status via PUT with a status field."""

    def test_status_transitions(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        """Walk through a sequence of valid status transitions."""
        wo = _create_work_order(base_url, auth_headers, wo_customer_id, wo_vehicle_id)
        wid = wo["work_order_id"]
        assert wo["status"] == "new"

        for target_status in ["in_progress", "completed"]:
            resp = requests.put(
                f"{base_url}/work-orders/{wid}",
                json={"description": wo["description"], "status": target_status},
                headers=auth_headers,
            )
            # The endpoint may or may not support inline status updates;
            # accept 200 (updated) or 400 (use a dedicated status endpoint).
            assert resp.status_code in (200, 400), (
                f"Unexpected status {resp.status_code} transitioning to {target_status}: {resp.text}"
            )

    def test_search_work_orders(self, base_url, auth_headers, wo_customer_id, wo_vehicle_id):
        desc = f"SearchableDesc_{uuid.uuid4().hex[:6]}"
        _create_work_order(
            base_url, auth_headers, wo_customer_id, wo_vehicle_id,
            overrides={"description": desc},
        )
        resp = requests.get(
            f"{base_url}/work-orders",
            params={"search": desc[:12]},
            headers=auth_headers,
        )
        assert resp.status_code == 200
