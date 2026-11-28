"""Tests for Authentication Routes: POST /auth/login, POST /auth/refresh, and GET /auth/me."""

from starlette.testclient import TestClient

from backend.app.core.security import DEMO_USERS, UserRole, create_access_token
from backend.app.main import app

client = TestClient(app)


def test_login_success_all_demo_roles():
    """Verify all 4 demo users can log in and receive valid access and refresh tokens."""
    for email, user_data in DEMO_USERS.items():
        resp = client.post(
            "/auth/login",
            json={"email": email, "password": user_data["password"]},
        )
        assert resp.status_code == 200, f"Failed for {email}: {resp.text}"
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0
        assert data["user"]["email"] == email
        assert data["user"]["role"] == user_data["role"].value
        assert data["user"]["name"] == user_data["name"]

        # Also test via /api/v1/auth/login alias
        alias_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": user_data["password"]},
        )
        assert alias_resp.status_code == 200


def test_login_invalid_password_returns_401():
    """Verify incorrect password raises 401 with standard error structure."""
    resp = client.post(
        "/auth/login",
        json={"email": "admin@techopscorp.com", "password": "wrong_password"},
    )
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.json()["detail"]


def test_login_nonexistent_email_returns_401():
    """Verify non-existent email raises 401."""
    resp = client.post(
        "/auth/login",
        json={"email": "nobody@techopscorp.com", "password": "demo_password"},
    )
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.json()["detail"]


def test_login_form_urlencoded_compatibility():
    """Verify OAuth2 password grant form-encoded submission works for OpenAPI Swagger UI."""
    resp = client.post(
        "/auth/login",
        data={"username": "operator@techopscorp.com", "password": "demo_password"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == UserRole.OPERATOR.value
    assert "access_token" in data


def test_refresh_token_lifecycle():
    """Verify valid refresh token issues a new access token."""
    # 1. Login to get refresh token
    login_resp = client.post(
        "/auth/login",
        json={"email": "sdr@techopscorp.com", "password": "demo_password"},
    )
    assert login_resp.status_code == 200
    refresh_token = login_resp.json()["refresh_token"]

    # 2. Refresh
    refresh_resp = client.post(
        "/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    data = refresh_resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "sdr@techopscorp.com"

    # Also test via /api/v1/auth/refresh alias
    alias_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert alias_resp.status_code == 200


def test_refresh_token_with_invalid_or_access_token():
    """Verify invalid refresh tokens or access tokens passed as refresh tokens return 401."""
    # Invalid token string
    resp = client.post(
        "/auth/refresh",
        json={"refresh_token": "malformed.jwt.token"},
    )
    assert resp.status_code == 401

    # Pass an access token where refresh token is expected
    access_token = create_access_token(
        subject="sub-123",
        email="viewer@techopscorp.com",
        role=UserRole.VIEWER,
    )
    resp = client.post(
        "/auth/refresh",
        json={"refresh_token": access_token},
    )
    assert resp.status_code == 401
    assert "Invalid token type" in resp.json()["detail"]


def test_get_current_user_profile():
    """Verify /auth/me returns authenticated user identity and role."""
    # 1. Unauthenticated request -> 401
    unauth_resp = client.get("/auth/me")
    assert unauth_resp.status_code == 401

    # 2. Authenticated request -> 200
    login_resp = client.post(
        "/auth/login",
        json={"email": "admin@techopscorp.com", "password": "demo_password"},
    )
    token = login_resp.json()["access_token"]

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    profile = resp.json()
    assert profile["email"] == "admin@techopscorp.com"
    assert profile["role"] == "admin"
    assert profile["name"] == "Platform Administrator"
