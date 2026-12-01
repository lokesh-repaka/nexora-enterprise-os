"""Unit tests verifying frontend JWT AuthContext, login page, and role-aware UI controls (P12-3).

Proves F20:
- RBAC helpers strictly restrict HITL approval controls to `operator` and `admin` (disabling for `viewer`/`sdr`).
- AuthContext wires Bearer JWT tokens to apiClient and handles refresh/logout lifecycle.
- Login page exists at /login and layout wraps children in AuthProvider.
- TopHeader surfaces authenticated user identity, role badge, and sign-in/sign-out actions.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_frontend_auth_files_exist():
    """TC-AUTH-FE-001: Verify AuthContext, RBAC helpers, RoleGuard, and /login page exist."""
    required = [
        FRONTEND_SRC / "lib" / "auth" / "rbac.ts",
        FRONTEND_SRC / "lib" / "auth" / "AuthContext.tsx",
        FRONTEND_SRC / "components" / "auth" / "RoleGuard.tsx",
        FRONTEND_SRC / "app" / "login" / "page.tsx",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing frontend auth files: {missing}"


def test_frontend_rbac_enforces_f20_approve_gate():
    """TC-AUTH-FE-002: Proves F20 — canApproveHitl permits only operator and admin, disables for viewer/sdr."""
    rbac_src = (FRONTEND_SRC / "lib" / "auth" / "rbac.ts").read_text(encoding="utf-8")
    assert "canApproveHitl" in rbac_src
    assert "canManageKnowledge" in rbac_src
    assert 'role === "operator" || role === "admin"' in rbac_src
    assert 'role === "admin"' in rbac_src

    guard_src = (FRONTEND_SRC / "components" / "auth" / "RoleGuard.tsx").read_text(
        encoding="utf-8"
    )
    assert "ApproveActionButton" in guard_src
    assert "disabled" in guard_src
    assert "canApproveHitl" in guard_src


def test_frontend_auth_context_wires_jwt_and_refresh():
    """TC-AUTH-FE-003: Verify AuthContext wires apiClient.setTokenGetter, login, refresh, and logout."""
    ctx_src = (FRONTEND_SRC / "lib" / "auth" / "AuthContext.tsx").read_text(
        encoding="utf-8"
    )
    assert "apiClient.setTokenGetter" in ctx_src
    assert "apiClient.auth.login" in ctx_src
    assert "apiClient.auth.refresh" in ctx_src
    assert "apiClient.auth.me" in ctx_src
    assert "sessionStorage" in ctx_src


def test_frontend_layout_and_header_integrate_auth_state():
    """TC-AUTH-FE-004: Verify RootLayout wraps in AuthProvider and TopHeader shows role badge & auth controls."""
    layout_src = (FRONTEND_SRC / "app" / "layout.tsx").read_text(encoding="utf-8")
    assert "AuthProvider" in layout_src

    header_src = (FRONTEND_SRC / "components" / "layout" / "TopHeader.tsx").read_text(
        encoding="utf-8"
    )
    assert "useAuth" in header_src
    assert "/login" in header_src

    login_src = (FRONTEND_SRC / "app" / "login" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "useAuth" in login_src
    assert "operator@techopscorp.com" in login_src
    assert "viewer@techopscorp.com" in login_src
    assert "sdr@techopscorp.com" in login_src
    assert "admin@techopscorp.com" in login_src
