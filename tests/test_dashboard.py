"""
test_dashboard.py — Integration tests for /api/dashboard and /api/health endpoints.

Covers:
  GET /api/health
  GET /api/dashboard/overview
  GET /api/dashboard/executive
  GET /api/dashboard/kpis
  GET /api/dashboard/charts
  GET /api/dashboard/alerts
  GET /api/dashboard/activity
  GET /api/dashboard/jobs-snapshot
  GET /api/dashboard/supply-issues
  GET /api/dashboard/search
"""

import pytest
import requests
from conftest import skip_if_api_down

pytestmark = [pytest.mark.integration, skip_if_api_down]


# --------------------------------------------------------------------------- #
# GET /api/health                                                              #
# --------------------------------------------------------------------------- #

class TestHealthEndpoint:
    def test_health_returns_200(self, base_url):
        resp = requests.get(f"{base_url}/health")
        assert resp.status_code == 200

    def test_health_response_body(self, base_url):
        body = requests.get(f"{base_url}/health").json()
        assert body.get("status") == "ok"
        assert "message" in body

    def test_health_is_json(self, base_url):
        resp = requests.get(f"{base_url}/health")
        assert resp.headers["Content-Type"].startswith("application/json")

    def test_health_no_auth_required(self, base_url):
        """Health check must be publicly accessible."""
        resp = requests.get(f"{base_url}/health")
        assert resp.status_code == 200


# --------------------------------------------------------------------------- #
# GET /api/dashboard/overview                                                  #
# --------------------------------------------------------------------------- #

class TestDashboardOverview:
    def test_overview_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/overview", headers=auth_headers)
        assert resp.status_code == 200

    def test_overview_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/overview", headers=auth_headers
        ).json()
        assert "data" in body
        data = body["data"]
        for key in ("alerts", "jobs", "supply_issues", "generated_at"):
            assert key in data, f"Missing key in overview: {key}"

    def test_overview_alerts_is_list(self, base_url, auth_headers):
        data = requests.get(
            f"{base_url}/dashboard/overview", headers=auth_headers
        ).json()["data"]
        assert isinstance(data["alerts"], list)

    def test_overview_jobs_is_list(self, base_url, auth_headers):
        data = requests.get(
            f"{base_url}/dashboard/overview", headers=auth_headers
        ).json()["data"]
        assert isinstance(data["jobs"], list)

    def test_overview_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/overview")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/executive                                                 #
# --------------------------------------------------------------------------- #

class TestExecutiveDashboard:
    def test_executive_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/executive", headers=auth_headers)
        assert resp.status_code == 200

    def test_executive_has_kpis_and_charts(self, base_url, auth_headers):
        data = requests.get(
            f"{base_url}/dashboard/executive", headers=auth_headers
        ).json()["data"]
        assert "kpis" in data
        assert "charts" in data

    def test_executive_preset_week(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/executive",
            params={"preset": "week"},
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_executive_preset_month(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/executive",
            params={"preset": "month"},
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_executive_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/executive")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/kpis                                                      #
# --------------------------------------------------------------------------- #

class TestDashboardKPIs:
    def test_kpis_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/kpis", headers=auth_headers)
        assert resp.status_code == 200

    def test_kpis_response_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/kpis", headers=auth_headers
        ).json()
        assert "data" in body
        assert "kpis" in body["data"]
        assert isinstance(body["data"]["kpis"], list)

    def test_kpis_inventory_type(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/kpis",
            params={"type": "inventory"},
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_kpis_invalid_type(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/kpis",
            params={"type": "nonexistent"},
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    def test_kpis_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/kpis")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/charts                                                    #
# --------------------------------------------------------------------------- #

class TestDashboardCharts:
    def test_charts_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/charts", headers=auth_headers)
        assert resp.status_code == 200

    def test_charts_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/charts", headers=auth_headers
        ).json()
        assert "data" in body
        assert "charts" in body["data"]
        assert isinstance(body["data"]["charts"], list)

    def test_charts_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/charts")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/alerts                                                    #
# --------------------------------------------------------------------------- #

class TestDashboardAlerts:
    def test_alerts_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/alerts", headers=auth_headers)
        assert resp.status_code == 200

    def test_alerts_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/alerts", headers=auth_headers
        ).json()
        assert "data" in body
        assert "alerts" in body["data"]
        assert "count" in body["data"]

    def test_alerts_filter_by_severity(self, base_url, auth_headers):
        for severity in ("critical", "warning"):
            resp = requests.get(
                f"{base_url}/dashboard/alerts",
                params={"severity": severity},
                headers=auth_headers,
            )
            assert resp.status_code == 200
            for alert in resp.json()["data"]["alerts"]:
                assert alert["severity"] == severity

    def test_alerts_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/alerts")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/activity                                                  #
# --------------------------------------------------------------------------- #

class TestDashboardActivity:
    def test_activity_returns_200(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/dashboard/activity", headers=auth_headers)
        assert resp.status_code == 200

    def test_activity_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/activity", headers=auth_headers
        ).json()
        assert "data" in body
        assert "activities" in body["data"]
        assert isinstance(body["data"]["activities"], list)

    def test_activity_with_limit(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/activity",
            params={"limit": 3},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert len(resp.json()["data"]["activities"]) <= 3

    def test_activity_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/activity")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/jobs-snapshot                                             #
# --------------------------------------------------------------------------- #

class TestJobsSnapshot:
    def test_jobs_snapshot_returns_200(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/jobs-snapshot", headers=auth_headers
        )
        assert resp.status_code == 200

    def test_jobs_snapshot_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/jobs-snapshot", headers=auth_headers
        ).json()
        assert "data" in body
        assert "jobs" in body["data"]
        assert "count" in body["data"]

    def test_jobs_snapshot_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/jobs-snapshot")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/supply-issues                                             #
# --------------------------------------------------------------------------- #

class TestSupplyIssues:
    def test_supply_issues_returns_200(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/supply-issues", headers=auth_headers
        )
        assert resp.status_code == 200

    def test_supply_issues_structure(self, base_url, auth_headers):
        body = requests.get(
            f"{base_url}/dashboard/supply-issues", headers=auth_headers
        ).json()
        assert "data" in body
        assert "supply_issues" in body["data"]
        assert "count" in body["data"]

    def test_supply_issues_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/dashboard/supply-issues")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# GET /api/dashboard/search                                                    #
# --------------------------------------------------------------------------- #

class TestDashboardSearch:
    def test_search_returns_results(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/search",
            params={"q": "test"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "results" in body["data"]
        assert "count" in body["data"]

    def test_search_missing_query(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/search",
            headers=auth_headers,
        )
        assert resp.status_code == 400

    def test_search_empty_query(self, base_url, auth_headers):
        resp = requests.get(
            f"{base_url}/dashboard/search",
            params={"q": ""},
            headers=auth_headers,
        )
        assert resp.status_code == 400

    def test_search_unauthenticated(self, base_url):
        resp = requests.get(
            f"{base_url}/dashboard/search",
            params={"q": "test"},
        )
        assert resp.status_code == 401
