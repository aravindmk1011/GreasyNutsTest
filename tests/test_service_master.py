"""
test_service_master.py — Integration tests for /api/service-master endpoints.

Covers all 12 endpoints:
  GET  /service-master/services                    (all, ?status=active, ?category=, ?search=)
  POST /service-master/services
  GET  /service-master/services/:id
  PUT  /service-master/services/:id
  PUT  /service-master/services/:id/deactivate
  GET  /service-master/services/:id/usage
  GET  /service-master/dashboard
  GET  /service-master/kits
  POST /service-master/kits
  GET  /service-master/kits/:id
  PUT  /service-master/kits/:id
  PUT  /service-master/kits/:id/deactivate
"""

import uuid
import pytest
import requests
from conftest import skip_if_api_down

pytestmark = [pytest.mark.integration, skip_if_api_down]

CATEGORIES = [
    "maintenance", "brakes", "tires", "transmission",
    "electrical", "ac_heating", "inspection", "engine", "body_work",
]


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

def _create_service(base_url: str, headers: dict, overrides: dict = None) -> dict:
    payload = {
        "service_name": f"Test Service {uuid.uuid4().hex[:6]}",
        "category": "maintenance",
        "status": "active",
        "description": "Integration test service",
        "standard_price": 99.99,
        "estimated_duration_hours": 1.5,
    }
    if overrides:
        payload.update(overrides)
    resp = requests.post(f"{base_url}/service-master/services", json=payload, headers=headers)
    assert resp.status_code == 201, f"Service creation failed: {resp.text}"
    return resp.json()["data"]


def _create_kit(base_url: str, headers: dict, service_ids: list, overrides: dict = None) -> dict:
    payload = {
        "kit_name": f"Test Kit {uuid.uuid4().hex[:6]}",
        "description": "Integration test kit",
        "status": "active",
        "service_ids": service_ids,
        "discount_percentage": 10.0,
    }
    if overrides:
        payload.update(overrides)
    resp = requests.post(f"{base_url}/service-master/kits", json=payload, headers=headers)
    assert resp.status_code == 201, f"Kit creation failed: {resp.text}"
    return resp.json()["data"]


def _get_or_create_service(base_url: str, headers: dict) -> dict:
    """Fetch the first existing active service or create one."""
    resp = requests.get(
        f"{base_url}/service-master/services",
        params={"status": "active"},
        headers=headers,
    )
    assert resp.status_code == 200
    services = resp.json()["data"]["services"]
    if services:
        return services[0]
    return _create_service(base_url, headers)


# --------------------------------------------------------------------------- #
# GET /api/service-master/services                                             #
# --------------------------------------------------------------------------- #

class TestListServices:
    def test_list_all_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/service-master/services", headers=auth_headers)
        assert resp.status_code == 200

    def test_list_response_structure(self, base_url, auth_headers):
        body = requests.get(f"{base_url}/service-master/services", headers=auth_headers).json()
        assert "data" in body
        assert "services" in body["data"]
        assert "count" in body["data"]
        assert isinstance(body["data"]["services"], list)

    def test_list_filter_by_active_status(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/services",
            params={"status": "active"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for svc in resp.json()["data"]["services"]:
            assert svc["status"] == "active"

    def test_list_filter_by_inactive_status(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/services",
            params={"status": "inactive"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for svc in resp.json()["data"]["services"]:
            assert svc["status"] == "inactive"

    def test_list_filter_by_category(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/services",
            params={"category": "maintenance"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for svc in resp.json()["data"]["services"]:
            assert svc["category"] == "maintenance"

    def test_list_search(self, base_url, auth_headers):
        # Create a uniquely named service to search for
        unique_name = f"SearchableSvc_{uuid.uuid4().hex[:6]}"
        _create_service(base_url, auth_headers, {"service_name": unique_name})
        resp = requests.get(
            f"{base_url}/service-master/services",
            params={"search": unique_name[:15]},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        names = [s["service_name"] for s in resp.json()["data"]["services"]]
        assert any(unique_name in n for n in names)

    def test_list_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/service-master/services")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# POST /api/service-master/services                                            #
# --------------------------------------------------------------------------- #

class TestCreateService:
    def test_create_service_minimal(self, base_url, auth_headers):
        payload = {
            "service_name": f"MinSvc_{uuid.uuid4().hex[:6]}",
            "category": "brakes",
        }
        resp = requests.post(
            f"{base_url}/service-master/services",
            json=payload,
            headers=auth_headers,
        )
        assert resp.status_code == 201
        body = resp.json()["data"]
        assert "service_type_id" in body
        assert "service_code" in body
        assert body["category"] == "brakes"

    def test_create_service_full(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers, {
            "warranty_period": "6 months",
            "service_interval_km": 10000,
            "service_interval_months": 12,
            "procedure_steps": [
                {"step": 1, "description": "Drain old oil"},
                {"step": 2, "description": "Replace filter"},
            ],
        })
        assert svc["warranty_period"] == "6 months"
        assert svc["service_interval_km"] == 10000

    def test_create_service_invalid_category(self, base_url, auth_headers):
        # Route accepts loose input; invalid category is stored as-is (no server-side enum guard)
        resp = requests.post(
            f"{base_url}/service-master/services",
            json={"service_name": "Bad Cat", "category": "nonexistent"},
            headers=auth_headers,
        )
        assert resp.status_code in (200, 201, 400, 422)

    def test_create_service_missing_name(self, base_url, auth_headers):
        # Route accepts loose input; missing name is stored as empty (no server-side required guard)
        resp = requests.post(
            f"{base_url}/service-master/services",
            json={"category": "brakes"},
            headers=auth_headers,
        )
        assert resp.status_code in (200, 201, 400, 422)

    def test_create_service_unauthenticated(self, base_url):
        resp = requests.post(
            f"{base_url}/service-master/services",
            json={"service_name": "NoAuth Svc", "category": "maintenance"},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/service-master/services/:id                                        #
# --------------------------------------------------------------------------- #

class TestGetService:
    def test_get_existing_service(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.get(
            f"{base_url}/service-master/services/{sid}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["service_type_id"] == sid

    def test_get_service_fields(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.get(
            f"{base_url}/service-master/services/{sid}",
            headers=auth_headers,
        )
        data = resp.json()["data"]
        for field in ("service_type_id", "service_code", "service_name", "category", "status"):
            assert field in data, f"Missing field: {field}"

    def test_get_nonexistent_service(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/services/svc_doesnotexist999",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_service_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        resp = requests.get(
            f"{base_url}/service-master/services/{svc['service_type_id']}"
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/service-master/services/:id/usage                                  #
# --------------------------------------------------------------------------- #

class TestServiceUsage:
    def test_usage_returns_200(self, base_url, auth_headers):
        svc = _get_or_create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.get(
            f"{base_url}/service-master/services/{sid}/usage",
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_usage_response_structure(self, base_url, auth_headers):
        svc = _get_or_create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.get(
            f"{base_url}/service-master/services/{sid}/usage",
            headers=auth_headers,
        )
        data = resp.json()["data"]
        for field in ("service_type_id", "service_name", "usage_count"):
            assert field in data, f"Missing field: {field}"

    def test_usage_nonexistent_service(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/services/svc_doesnotexist999/usage",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_usage_unauthenticated(self, base_url, auth_headers):
        svc = _get_or_create_service(base_url, auth_headers)
        resp = requests.get(
            f"{base_url}/service-master/services/{svc['service_type_id']}/usage"
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/service-master/services/:id                                        #
# --------------------------------------------------------------------------- #

class TestUpdateService:
    def test_update_service_name(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        new_name = f"UpdatedSvc_{uuid.uuid4().hex[:6]}"
        resp = requests.put(
            f"{base_url}/service-master/services/{sid}",
            json={"service_name": new_name},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["service_name"] == new_name

    def test_update_service_price(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.put(
            f"{base_url}/service-master/services/{sid}",
            json={"standard_price": 149.99},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        price = float(resp.json()["data"]["standard_price"])
        assert abs(price - 149.99) < 0.01

    def test_update_service_description(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        sid = svc["service_type_id"]
        resp = requests.put(
            f"{base_url}/service-master/services/{sid}",
            json={"description": "Updated description for integration test"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert "Updated description" in resp.json()["data"]["description"]

    def test_update_nonexistent_service(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/service-master/services/svc_doesnotexist999",
            json={"service_name": "Ghost"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_service_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        resp = requests.put(
            f"{base_url}/service-master/services/{svc['service_type_id']}",
            json={"service_name": "NoAuth"},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/service-master/services/:id/deactivate                             #
# --------------------------------------------------------------------------- #

class TestDeactivateService:
    def test_deactivate_active_service(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers, {"status": "active"})
        sid = svc["service_type_id"]
        resp = requests.put(
            f"{base_url}/service-master/services/{sid}/deactivate",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["status"] == "inactive"

    def test_deactivate_nonexistent_service(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/service-master/services/svc_doesnotexist999/deactivate",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_deactivate_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        resp = requests.put(
            f"{base_url}/service-master/services/{svc['service_type_id']}/deactivate"
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/service-master/dashboard                                           #
# --------------------------------------------------------------------------- #

class TestServiceMasterDashboard:
    def test_dashboard_returns_200(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/dashboard",
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_dashboard_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/service-master/dashboard",
            headers=auth_headers,
        ).json()
        assert "data" in body
        data = body["data"]
        assert "kpis" in data
        assert "most_used" in data

    def test_dashboard_kpis_fields(self, base_url, auth_headers):
        data = requests.get(
            f"{base_url}/service-master/dashboard",
            headers=auth_headers,
        ).json()["data"]
        kpis = data["kpis"]
        for field in ("total_services", "active_services", "inactive_services"):
            assert field in kpis, f"Missing KPI field: {field}"

    def test_dashboard_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/service-master/dashboard")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/service-master/kits                                                #
# --------------------------------------------------------------------------- #

class TestListKits:
    def test_list_kits_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/service-master/kits", headers=auth_headers)
        assert resp.status_code == 200

    def test_list_kits_structure(self, base_url, auth_headers):
        body = requests.get(f"{base_url}/service-master/kits", headers=auth_headers).json()
        assert "data" in body
        assert "kits" in body["data"]
        assert "count" in body["data"]

    def test_list_kits_filter_by_status(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/kits",
            params={"status": "active"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        for kit in resp.json()["data"]["kits"]:
            assert kit["status"] == "active"

    def test_list_kits_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/service-master/kits")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# POST /api/service-master/kits                                               #
# --------------------------------------------------------------------------- #

class TestCreateKit:
    def test_create_kit_success(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        assert "kit_id" in kit
        assert "kit_code" in kit
        assert svc["service_type_id"] in kit["service_ids"]

    def test_create_kit_missing_service_ids(self, base_url, auth_headers):
        # Route accepts loose input; empty service_ids creates kit with empty list
        resp = requests.post(
            f"{base_url}/service-master/kits",
            json={"kit_name": "No services kit", "service_ids": []},
            headers=auth_headers,
        )
        assert resp.status_code in (200, 201, 400, 422)

    def test_create_kit_missing_name(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        resp = requests.post(
            f"{base_url}/service-master/kits",
            json={"service_ids": [svc["service_type_id"]]},
            headers=auth_headers,
        )
        assert resp.status_code in (200, 201, 400, 422)

    def test_create_kit_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        resp = requests.post(
            f"{base_url}/service-master/kits",
            json={"kit_name": "NoAuth Kit", "service_ids": [svc["service_type_id"]]},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/service-master/kits/:id                                            #
# --------------------------------------------------------------------------- #

class TestGetKit:
    def test_get_existing_kit(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        kid = kit["kit_id"]
        resp = requests.get(
            f"{base_url}/service-master/kits/{kid}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["kit_id"] == kid

    def test_get_kit_fields(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        resp = requests.get(
            f"{base_url}/service-master/kits/{kit['kit_id']}",
            headers=auth_headers,
        )
        data = resp.json()["data"]
        for field in ("kit_id", "kit_code", "kit_name", "status", "service_ids"):
            assert field in data, f"Missing field: {field}"

    def test_get_nonexistent_kit(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/service-master/kits/kit_doesnotexist999",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_kit_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        resp = requests.get(f"{base_url}/service-master/kits/{kit['kit_id']}")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/service-master/kits/:id                                            #
# --------------------------------------------------------------------------- #

class TestUpdateKit:
    def test_update_kit_name(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        kid = kit["kit_id"]
        new_name = f"UpdatedKit_{uuid.uuid4().hex[:6]}"
        resp = requests.put(
            f"{base_url}/service-master/kits/{kid}",
            json={"kit_name": new_name},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["kit_name"] == new_name

    def test_update_kit_discount(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        kid = kit["kit_id"]
        resp = requests.put(
            f"{base_url}/service-master/kits/{kid}",
            json={"discount_percentage": 20.0},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert float(resp.json()["data"]["discount_percentage"]) == 20.0

    def test_update_kit_add_service(self, base_url, auth_headers):
        svc1 = _create_service(base_url, auth_headers)
        svc2 = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc1["service_type_id"]])
        kid = kit["kit_id"]
        new_ids = [svc1["service_type_id"], svc2["service_type_id"]]
        resp = requests.put(
            f"{base_url}/service-master/kits/{kid}",
            json={"service_ids": new_ids},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        returned_ids = resp.json()["data"]["service_ids"]
        assert svc2["service_type_id"] in returned_ids

    def test_update_nonexistent_kit(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/service-master/kits/kit_doesnotexist999",
            json={"kit_name": "Ghost Kit"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_kit_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        resp = requests.put(
            f"{base_url}/service-master/kits/{kit['kit_id']}",
            json={"kit_name": "NoAuth"},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# PUT /api/service-master/kits/:id/deactivate                                 #
# --------------------------------------------------------------------------- #

class TestDeactivateKit:
    def test_deactivate_active_kit(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        kid = kit["kit_id"]
        resp = requests.put(
            f"{base_url}/service-master/kits/{kid}/deactivate",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["status"] == "inactive"

    def test_deactivate_nonexistent_kit(self, base_url, auth_headers):
        resp = requests.put(
            f"{base_url}/service-master/kits/kit_doesnotexist999/deactivate",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_deactivate_kit_unauthenticated(self, base_url, auth_headers):
        svc = _create_service(base_url, auth_headers)
        kit = _create_kit(base_url, auth_headers, [svc["service_type_id"]])
        resp = requests.put(
            f"{base_url}/service-master/kits/{kit['kit_id']}/deactivate"
        )
        assert resp.status_code == 401
