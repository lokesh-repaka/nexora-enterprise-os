"""Tests for Core Security, JWT Token Lifecycle, Password Hashing, and RBAC Guards."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
import pytest
from fastapi import Depends, FastAPI, status
from fastapi.testclient import TestClient

from backend.app.core.security import (
    DEMO_USERS,
    TokenPayload,
    UserRole,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    get_optional_current_user,
    hash_password,
    require_admin,
    require_operator,
    require_role,
    require_sdr,
    require_viewer,
    verify_password,
)


def test_password_hashing_and_verification():
    """Verify bcrypt hash generation, validation, and rejection of invalid passwords."""
    raw = "demo_password"
    hashed = hash_password(raw)

    assert hashed != raw
    assert hashed.startswith("$2b$")
    assert verify_password(raw, hashed) is True
    assert verify_password("wrong_password", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(raw, "malformed-hash-string") is False


def test_demo_users_structure_and_roles():
    """Verify DEMO_USERS dictionary conforms to CLAUDE.md §2 specification."""
    expected_users = {
        "admin@techopscorp.com": UserRole.ADMIN,
        "operator@techopscorp.com": UserRole.OPERATOR,
        "sdr@techopscorp.com": UserRole.SDR,
        "viewer@techopscorp.com": UserRole.VIEWER,
    }
    for email, expected_role in expected_users.items():
        assert email in DEMO_USERS
        user = DEMO_USERS[email]
        assert user["role"] == expected_role
        assert user["password"] == "demo_password"
        assert "id" in user


def test_jwt_access_and_refresh_token_lifecycle():
    """Test token creation, claim structure, and successful decoding."""
    token = create_access_token(
        subject="user-123",
        email="operator@techopscorp.com",
        role=UserRole.OPERATOR,
        extra_claims={"tenant_id": "tenant-xyz"},
    )
    payload = decode_token(token, expected_type="access")

    assert payload.sub == "user-123"
    assert payload.email == "operator@techopscorp.com"
    assert payload.role == UserRole.OPERATOR
    assert payload.token_type == "access"
    assert payload.exp > datetime.now(timezone.utc)
    assert payload.jti is not None

    # Refresh token
    refresh = create_refresh_token(
        subject="user-123",
        email="operator@techopscorp.com",
        role=UserRole.OPERATOR,
    )
    refresh_payload = decode_token(refresh, expected_type="refresh")
    assert refresh_payload.token_type == "refresh"


def test_jwt_expiration_handling():
    """Verify expired tokens raise 401 with descriptive message."""
    expired_token = create_access_token(
        subject="user-123",
        email="admin@techopscorp.com",
        role=UserRole.ADMIN,
        expires_delta=timedelta(seconds=-10),  # In the past
    )
    with pytest.raises(Exception) as exc_info:
        decode_token(expired_token)
    assert "Token has expired" in str(exc_info.value)
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


def test_jwt_invalid_signature_and_malformed_tokens():
    """Verify invalid signatures and tampering raise 401."""
    token = create_access_token(
        subject="user-123",
        email="admin@techopscorp.com",
        role=UserRole.ADMIN,
    )
    # Tamper token
    tampered = token[:-4] + "abcd"
    with pytest.raises(Exception) as exc_info:
        decode_token(tampered)
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED

    # Token signed with different key
    wrong_key_token = jwt.encode(
        {
            "sub": "123",
            "email": "a@b.com",
            "role": "admin",
            "exp": 9999999999,
            "iat": 1000,
        },
        "wrong-secret-key-32-bytes-minimum!",
        algorithm="HS256",
    )
    with pytest.raises(Exception) as exc_info:
        decode_token(wrong_key_token)
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED

    # Wrong token type expected
    with pytest.raises(Exception) as exc_info:
        decode_token(token, expected_type="refresh")
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Invalid token type" in str(exc_info.value)


# Test FastAPI integration with RBAC endpoints
app = FastAPI()


@app.get("/api/public")
async def public_route(
    user: Annotated[TokenPayload | None, Depends(get_optional_current_user)] = None,
):
    return {"authenticated": user is not None, "user": user.email if user else None}


@app.get("/api/viewer-only", dependencies=[Depends(require_viewer)])
async def viewer_route(user: Annotated[TokenPayload, Depends(get_current_user)]):
    return {"status": "ok", "role": user.role.value}


@app.get("/api/sdr-only", dependencies=[Depends(require_sdr)])
async def sdr_route(user: Annotated[TokenPayload, Depends(get_current_user)]):
    return {"status": "ok", "role": user.role.value}


@app.get("/api/operator-only", dependencies=[Depends(require_operator)])
async def operator_route(user: Annotated[TokenPayload, Depends(get_current_user)]):
    return {"status": "ok", "role": user.role.value}


@app.get("/api/admin-only", dependencies=[Depends(require_admin)])
async def admin_route(user: Annotated[TokenPayload, Depends(get_current_user)]):
    return {"status": "ok", "role": user.role.value}


@app.post(
    "/api/v1/approvals/approve",
    dependencies=[Depends(require_role(UserRole.OPERATOR, UserRole.ADMIN))],
)
async def approval_endpoint(user: Annotated[TokenPayload, Depends(get_current_user)]):
    """Canonical F20 proof endpoint: operator and admin only."""
    return {"approved": True, "actor": user.email}


@app.get(
    "/api/strict-sdr", dependencies=[Depends(require_role(UserRole.SDR, strict=True))]
)
async def strict_sdr_route(user: Annotated[TokenPayload, Depends(get_current_user)]):
    return {"status": "strict_sdr"}


client = TestClient(app)


def get_auth_headers(
    role: UserRole, email: str = "test@techopscorp.com"
) -> dict[str, str]:
    token = create_access_token(subject="sub-test", email=email, role=role)
    return {"Authorization": f"Bearer {token}"}


def test_public_route_with_and_without_token():
    """Verify optional authentication dependency."""
    # Unauthenticated
    resp = client.get("/api/public")
    assert resp.status_code == 200
    assert resp.json() == {"authenticated": False, "user": None}

    # Authenticated
    headers = get_auth_headers(UserRole.VIEWER, email="viewer@techopscorp.com")
    resp = client.get("/api/public", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == {"authenticated": True, "user": "viewer@techopscorp.com"}


def test_missing_and_malformed_auth_headers():
    """Verify endpoints with require_role enforce 401 when token is missing or malformed."""
    resp = client.get("/api/viewer-only")
    assert resp.status_code == 401
    assert "Authentication credentials were not provided" in resp.json()["detail"]

    resp = client.get(
        "/api/viewer-only", headers={"Authorization": "Bearer invalid.token.payload"}
    )
    assert resp.status_code == 401


def test_viewer_hierarchy_allows_all_authenticated_roles():
    """All 4 roles inherit viewer permissions according to ROLE_HIERARCHY."""
    for role in [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR, UserRole.ADMIN]:
        headers = get_auth_headers(role)
        resp = client.get("/api/viewer-only", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["role"] == role.value


def test_sdr_role_boundaries():
    """SDR allows SDR and Admin, blocks Operator and Viewer."""
    # SDR allowed
    resp = client.get("/api/sdr-only", headers=get_auth_headers(UserRole.SDR))
    assert resp.status_code == 200

    # Admin allowed (superset)
    resp = client.get("/api/sdr-only", headers=get_auth_headers(UserRole.ADMIN))
    assert resp.status_code == 200

    # Operator blocked
    resp = client.get("/api/sdr-only", headers=get_auth_headers(UserRole.OPERATOR))
    assert resp.status_code == 403
    assert "Operation not permitted" in resp.json()["detail"]

    # Viewer blocked
    resp = client.get("/api/sdr-only", headers=get_auth_headers(UserRole.VIEWER))
    assert resp.status_code == 403


def test_operator_role_boundaries():
    """Operator allows Operator and Admin, blocks SDR and Viewer."""
    # Operator allowed
    resp = client.get("/api/operator-only", headers=get_auth_headers(UserRole.OPERATOR))
    assert resp.status_code == 200

    # Admin allowed
    resp = client.get("/api/operator-only", headers=get_auth_headers(UserRole.ADMIN))
    assert resp.status_code == 200

    # SDR blocked
    resp = client.get("/api/operator-only", headers=get_auth_headers(UserRole.SDR))
    assert resp.status_code == 403

    # Viewer blocked
    resp = client.get("/api/operator-only", headers=get_auth_headers(UserRole.VIEWER))
    assert resp.status_code == 403


def test_admin_role_boundaries():
    """Admin endpoint strictly blocks Operator, SDR, and Viewer."""
    # Admin allowed
    resp = client.get("/api/admin-only", headers=get_auth_headers(UserRole.ADMIN))
    assert resp.status_code == 200

    # Others blocked with 403
    for non_admin in [UserRole.OPERATOR, UserRole.SDR, UserRole.VIEWER]:
        resp = client.get("/api/admin-only", headers=get_auth_headers(non_admin))
        assert resp.status_code == 403
        assert "Operation not permitted" in resp.json()["detail"]


def test_f20_approval_gate_rbac_proof():
    """F20 proof: operator and admin can approve, SDR gets 403."""
    # Admin approved
    admin_headers = get_auth_headers(UserRole.ADMIN, "admin@techopscorp.com")
    resp = client.post("/api/v1/approvals/approve", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json() == {"approved": True, "actor": "admin@techopscorp.com"}

    # Operator approved
    ops_headers = get_auth_headers(UserRole.OPERATOR, "operator@techopscorp.com")
    resp = client.post("/api/v1/approvals/approve", headers=ops_headers)
    assert resp.status_code == 200
    assert resp.json() == {"approved": True, "actor": "operator@techopscorp.com"}

    # SDR gets 403
    sdr_headers = get_auth_headers(UserRole.SDR, "sdr@techopscorp.com")
    resp = client.post("/api/v1/approvals/approve", headers=sdr_headers)
    assert resp.status_code == 403
    assert "Operation not permitted" in resp.json()["detail"]

    # Viewer gets 403
    viewer_headers = get_auth_headers(UserRole.VIEWER, "viewer@techopscorp.com")
    resp = client.post("/api/v1/approvals/approve", headers=viewer_headers)
    assert resp.status_code == 403


def test_strict_role_check():
    """Strict mode disables role hierarchy escalation."""
    # SDR allowed
    resp = client.get("/api/strict-sdr", headers=get_auth_headers(UserRole.SDR))
    assert resp.status_code == 200

    # Admin blocked under strict check
    resp = client.get("/api/strict-sdr", headers=get_auth_headers(UserRole.ADMIN))
    assert resp.status_code == 403
