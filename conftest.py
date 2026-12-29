"""
conftest.py — Shared fixtures for GreasyNuts ERP integration tests.

Session-scoped fixtures ensure:
  - Login happens exactly once per test run.
  - If the API is not reachable, every test is skipped gracefully.

Note on token isolation:
  The backend generates deterministic JWTs (same user + same expiry second →
  same token). test_auth.py::TestLogout logs in as admin and blacklists that
  token, which would also blacklist the session token if they're identical.
  To avoid this, the session fixture registers a dedicated throwaway test user
  and uses their token for all tests. This user is unique per test run via uuid.

Note on registration:
  POST /api/auth/register requires a signed-in caller (anonymous registration
  is rejected with 401, and only admins may create admin users). The session
  fixture therefore logs in as the seeded admin first and registers the
  session user with that admin's token.

Configuration (environment overrides):
  BASE_URL / API_URL  — API base, default http://127.0.0.1:5000/api
  ADMIN_EMAIL         — seeded admin, default admin@smartexpress.com
                        (the admin created by backend scripts/seed_data.py)
  ADMIN_PASSWORD      — default Admin123!
"""

import os
import uuid
import pytest
import requests

BASE_URL = os.getenv("BASE_URL") or os.getenv("API_URL") or "http://127.0.0.1:5000/api"
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@smartexpress.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin123!")

# --------------------------------------------------------------------------- #
# Connectivity guard                                                           #
# --------------------------------------------------------------------------- #

def _api_is_up() -> bool:
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=3)
        return r.status_code == 200
    except Exception:
        return False


API_AVAILABLE = _api_is_up()


# --------------------------------------------------------------------------- #
# Fixtures                                                                     #
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="session")
def base_url() -> str:
    return BASE_URL


@pytest.fixture(scope="session")
def api_available() -> bool:
    return API_AVAILABLE


@pytest.fixture(scope="session")
def auth_token(api_available) -> str:
    """
    Log in as the seeded admin, use that token to register a fresh admin-role
    test user unique to this session, log in as that user and return their
    JWT. Using a unique user guarantees the token is never identical to one
    blacklisted by test_auth.py::TestLogout.
    """
    if not api_available:
        pytest.skip("API is not running — skipping all integration tests")

    # Registration requires an authenticated admin caller
    admin_login = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=10,
    )
    assert admin_login.status_code == 200, (
        f"Seeded admin login failed ({ADMIN_EMAIL}): {admin_login.text}"
    )
    admin_token = admin_login.json()["data"]["access_token"]

    # Register a unique session user
    session_id = uuid.uuid4().hex[:8]
    email = f"session_{session_id}@greasynuts-test.com"
    password = "SessionPass1!"

    reg = requests.post(
        f"{BASE_URL}/auth/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Session",
            "last_name": "Tester",
            "role": "admin",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
        timeout=10,
    )
    assert reg.status_code == 201, f"Session user registration failed: {reg.text}"

    login = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": email, "password": password},
        timeout=10,
    )
    assert login.status_code == 200, f"Session user login failed: {login.text}"

    token = login.json()["data"]["access_token"]
    assert token, "Login response did not include an access_token"
    return token


@pytest.fixture(scope="session")
def auth_headers(auth_token) -> dict:
    return {"Authorization": f"Bearer {auth_token}"}


# --------------------------------------------------------------------------- #
# Shared skip marker                                                           #
# --------------------------------------------------------------------------- #

skip_if_api_down = pytest.mark.skipif(
    not API_AVAILABLE,
    reason="API is not running — skipping integration test",
)
