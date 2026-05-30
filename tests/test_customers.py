"""
test_customers.py — Integration tests for /api/customers endpoints.

Covers:
  GET  /api/customers
  POST /api/customers
  GET  /api/customers/:id
  PUT  /api/customers/:id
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
    return f"cust_{uuid.uuid4().hex[:8]}@greasynuts-test.com"


def _unique_phone() -> str:
    # Generate a unique 10-digit number in the +1 range
    suffix = str(uuid.uuid4().int)[:10]
    return f"+1{suffix}"


def _create_customer(base_url: str, headers: dict, overrides: dict = None) -> dict:
    """Helper: create a customer and return its data dict."""
    payload = {
        "first_name": "Test",
        "last_name": "Customer",
        "email": _unique_email(),
        "phone": _unique_phone(),
        "requires_approval": False,
    }
    if overrides:
        payload.update(overrides)
    resp = requests.post(f"{base_url}/customers", json=payload, headers=headers)
    assert resp.status_code == 201, f"Failed to create customer: {resp.text}"
    return resp.json()["data"]


# --------------------------------------------------------------------------- #
# GET /api/customers                                                           #
# --------------------------------------------------------------------------- #

class TestListCustomers:
    def test_list_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/customers", headers=auth_headers)
        assert resp.status_code == 200

    def test_list_response_structure(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/customers", headers=auth_headers)
        body = resp.json()
        assert "data" in body
        assert "customers" in body["data"]
        assert isinstance(body["data"]["customers"], list)
        assert "count" in body["data"]

    def test_list_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/customers")
        assert resp.status_code == 401

    def test_list_with_search(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/customers",
            params={"search": "admin"},
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_list_with_limit(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/customers",
            params={"limit": 5},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["count"] <= 5


# --------------------------------------------------------------------------- #
# POST /api/customers                                                          #
# --------------------------------------------------------------------------- #

class TestCreateCustomer:
    def test_create_customer_success(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        assert "customer_id" in customer
        assert customer["first_name"] == "Test"

    def test_create_customer_with_address(self, base_url, auth_headers):
        payload = {
            "first_name": "Addr",
            "last_name": "Test",
            "email": _unique_email(),
            "phone": _unique_phone(),
            "address": {
                "street": "123 Test St",
                "city": "Springfield",
                "state": "IL",
                "zip_code": "62701",
            },
        }
        resp = requests.post(f"{base_url}/customers", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        assert resp.json()["data"]["address"]["city"] == "Springfield"

    def test_create_duplicate_email(self, base_url, auth_headers):
        email = _unique_email()
        phone1 = _unique_phone()
        phone2 = _unique_phone()
        _create_customer(base_url, auth_headers, {"email": email, "phone": phone1})
        resp = requests.post(
            f"{base_url}/customers",
            json={
                "first_name": "Dup",
                "last_name": "Email",
                "email": email,
                "phone": phone2,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 409

    def test_create_missing_required_fields(self, base_url, auth_headers):
        resp = requests.post(
            f"{base_url}/customers",
            json={"first_name": "Missing"},
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    def test_create_unauthenticated(self, base_url):
        payload = {
            "first_name": "Unauth",
            "last_name": "User",
            "email": _unique_email(),
            "phone": _unique_phone(),
        }
        resp = requests.post(f"{base_url}/customers", json=payload)
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/customers/:id                                                       #
# --------------------------------------------------------------------------- #

class TestGetCustomer:
    def test_get_existing_customer(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        cid = customer["customer_id"]
        resp = requests.get(f"{base_url}/customers/{cid}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["customer_id"] == cid

    def test_get_nonexistent_customer(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/customers/cust_doesnotexist999",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_unauthenticated(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        resp = requests.get(f"{base_url}/customers/{customer['customer_id']}")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/customers/:id                                                       #
# --------------------------------------------------------------------------- #

class TestUpdateCustomer:
    def test_update_customer_name(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        cid = customer["customer_id"]
        resp = requests.put(
            f"{base_url}/customers/{cid}",
            json={"first_name": "Updated"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["first_name"] == "Updated"

    def test_update_customer_notes(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        cid = customer["customer_id"]
        resp = requests.put(
            f"{base_url}/customers/{cid}",
            json={"notes": "VIP customer"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["notes"] == "VIP customer"

    def test_update_nonexistent_customer(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/customers/cust_doesnotexist999",
            json={"first_name": "Ghost"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_unauthenticated(self, base_url, auth_headers):
        customer = _create_customer(base_url, auth_headers)
        resp = requests.put(
            f"{base_url}/customers/{customer['customer_id']}",
            json={"first_name": "NoAuth"},
        )
        assert resp.status_code == 401
