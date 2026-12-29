"""
test_auth.py — Integration tests for /api/auth endpoints.

Covers:
  POST /api/auth/login
  POST /api/auth/register
  POST /api/auth/logout
  GET  /api/auth/me
  POST /api/auth/refresh
"""

import uuid
import pytest
import requests
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, skip_if_api_down

pytestmark = [pytest.mark.integration, skip_if_api_down]


# --------------------------------------------------------------------------- #
# Helper                                                                       #
# --------------------------------------------------------------------------- #

def _unique_email() -> str:
    return f"testuser_{uuid.uuid4().hex[:8]}@greasynuts-test.com"


# --------------------------------------------------------------------------- #
# POST /api/auth/login                                                         #
# --------------------------------------------------------------------------- #

class TestLogin:
    def test_login_success(self, base_url):
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "access_token" in body["data"]
        assert body["data"]["token_type"] == "Bearer"
        assert "expires_in" in body["data"]
        assert "user" in body["data"]
        assert body["data"]["user"]["email"] == ADMIN_EMAIL

    def test_login_wrong_password(self, base_url):
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL, "password": "WrongPass99!"},
        )
        assert resp.status_code == 401

    def test_login_unknown_email(self, base_url):
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": "nobody@nowhere.com", "password": "SomePass1!"},
        )
        assert resp.status_code == 401

    def test_login_missing_fields(self, base_url):
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL},
        )
        assert resp.status_code in (400, 422)

    def test_login_returns_json(self, base_url):
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        assert resp.headers["Content-Type"].startswith("application/json")


# --------------------------------------------------------------------------- #
# POST /api/auth/register                                                      #
# --------------------------------------------------------------------------- #

class TestRegister:
    """Registration requires a signed-in caller; admins may create any role."""

    def test_register_new_user(self, base_url, auth_headers):
        email = _unique_email()
        payload = {
            "email": email,
            "password": "TestPass1!",
            "first_name": "Integration",
            "last_name": "Tester",
            "role": "customer",
            "phone": "+12025550123",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        body = resp.json()
        assert "data" in body
        assert body["data"]["email"] == email
        assert "user_id" in body["data"]

    def test_register_admin_by_admin(self, base_url, auth_headers):
        email = _unique_email()
        payload = {
            "email": email,
            "password": "TestPass1!",
            "first_name": "Second",
            "last_name": "Admin",
            "role": "admin",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        assert resp.json()["data"]["role"] == "admin"

    def test_register_anonymous_rejected(self, base_url):
        payload = {
            "email": _unique_email(),
            "password": "TestPass1!",
            "first_name": "Anon",
            "last_name": "User",
            "role": "technician",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload)
        assert resp.status_code == 401

    def test_register_anonymous_admin_rejected(self, base_url):
        payload = {
            "email": _unique_email(),
            "password": "TestPass1!",
            "first_name": "Anon",
            "last_name": "Admin",
            "role": "admin",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload)
        assert resp.status_code == 401

    def test_register_duplicate_email(self, base_url, auth_headers):
        """Registering with the admin email (already exists) → 409."""
        payload = {
            "email": ADMIN_EMAIL,
            "password": "TestPass1!",
            "first_name": "Dup",
            "last_name": "User",
            "role": "customer",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload, headers=auth_headers)
        assert resp.status_code == 409

    def test_register_weak_password(self, base_url, auth_headers):
        payload = {
            "email": _unique_email(),
            "password": "weak",
            "first_name": "Weak",
            "last_name": "Pass",
            "role": "customer",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload, headers=auth_headers)
        assert resp.status_code in (400, 422)

    def test_register_invalid_role(self, base_url, auth_headers):
        payload = {
            "email": _unique_email(),
            "password": "TestPass1!",
            "first_name": "Bad",
            "last_name": "Role",
            "role": "superuser",
        }
        resp = requests.post(f"{base_url}/auth/register", json=payload, headers=auth_headers)
        assert resp.status_code in (400, 422)

    def test_register_missing_required_fields(self, base_url, auth_headers):
        resp = requests.post(
            f"{base_url}/auth/register",
            json={"email": _unique_email()},
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)


# --------------------------------------------------------------------------- #
# GET /api/auth/me                                                             #
# --------------------------------------------------------------------------- #

class TestMe:
    def test_me_returns_current_user(self, base_url, auth_headers):
        resp = requests.get(f"{base_url}/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "@" in body["data"]["email"]  # session user email varies per run

    def test_me_unauthenticated(self, base_url):
        resp = requests.get(f"{base_url}/auth/me")
        assert resp.status_code == 401

    def test_me_invalid_token(self, base_url):
        resp = requests.get(
            f"{base_url}/auth/me",
            headers={"Authorization": "Bearer invalidtoken"},
        )
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# POST /api/auth/refresh                                                       #
# --------------------------------------------------------------------------- #

class TestRefresh:
    def test_refresh_returns_new_token(self, base_url):
        """Use a fresh login so refreshing doesn't invalidate the shared session token."""
        login = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        token = login.json()["data"]["access_token"]
        resp = requests.post(
            f"{base_url}/auth/refresh",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "access_token" in body["data"]

    def test_refresh_unauthenticated(self, base_url):
        resp = requests.post(f"{base_url}/auth/refresh")
        assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# POST /api/auth/logout                                                        #
# --------------------------------------------------------------------------- #

class TestLogout:
    def test_logout_success(self, base_url):
        """Login fresh so we can safely blacklist the token without breaking auth_headers."""
        resp = requests.post(
            f"{base_url}/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        assert resp.status_code == 200
        token = resp.json()["data"]["access_token"]

        logout_resp = requests.post(
            f"{base_url}/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert logout_resp.status_code == 200

    def test_logout_unauthenticated(self, base_url):
        resp = requests.post(f"{base_url}/auth/logout")
        assert resp.status_code == 401
