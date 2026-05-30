"""
conftest.py — Shared fixtures for GreasyNuts ERP integration tests.

Session-scoped fixtures ensure:
  - Login happens exactly once per test run.
  - If the API is not reachable, every test is skipped gracefully.
"""

import pytest
import requests

BASE_URL = "http://127.0.0.1:5000/api"
ADMIN_EMAIL = "admin@greasynuts.com"
ADMIN_PASSWORD = "Admin123!"

# --------------------------------------------------------------------------- #
# Connectivity guard                                                           #
# --------------------------------------------------------------------------- #

def _api_is_up() -> bool:
    """Return True if the API health endpoint is reachable."""
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=3)
        return r.status_code == 200
    except requests.exceptions.ConnectionError:
        return False
    except Exception:
        return False


# Evaluated once at collection time — stored as a module-level flag so every
# skipif decorator can reference it cheaply.
API_AVAILABLE = _api_is_up()


# --------------------------------------------------------------------------- #
# Fixtures                                                                     #
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="session")
def base_url() -> str:
    """Return the API base URL."""
    return BASE_URL


@pytest.fixture(scope="session")
def api_available() -> bool:
    """Return whether the API is currently reachable."""
    return API_AVAILABLE


@pytest.fixture(scope="session")
def auth_token(api_available) -> str:
    """
    Log in once for the whole test session and return the JWT access token.
    Skips all tests that depend on it if the API is not running.
    """
    if not api_available:
        pytest.skip("API is not running — skipping all integration tests")

    resp = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=10,
    )
    assert resp.status_code == 200, (
        f"Login failed ({resp.status_code}): {resp.text}"
    )
    data = resp.json()
    token = data["data"]["access_token"]
    assert token, "Login response did not include an access_token"
    return token


@pytest.fixture(scope="session")
def auth_headers(auth_token) -> dict:
    """Return Authorization headers built from the session token."""
    return {"Authorization": f"Bearer {auth_token}"}


# --------------------------------------------------------------------------- #
# Shared skip marker                                                           #
# --------------------------------------------------------------------------- #

skip_if_api_down = pytest.mark.skipif(
    not API_AVAILABLE,
    reason="API is not running — skipping integration test",
)
