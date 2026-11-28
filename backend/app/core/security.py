"""Core Security, JWT Authentication, and RBAC Module.

Enforces:
- Four-role RBAC model: viewer, sdr, operator, admin
- Password hashing and verification via direct bcrypt
- Signed JWT access and refresh token creation and verification
- Dependency-injected authentication (`get_current_user`)
- Deterministic RBAC guard (`require_role`) with role hierarchy and strict options
- Demo users specification per CLAUDE.md §2
"""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Annotated, Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field, ValidationError

from backend.app.core.config import get_settings


class UserRole(str, Enum):
    """Four canonical RBAC roles defined in CLAUDE.md §2."""

    ADMIN = "admin"
    OPERATOR = "operator"
    SDR = "sdr"
    VIEWER = "viewer"


# Role hierarchy mapping: lower roles are covered by higher roles where applicable.
# - admin: superset of all operational privileges
# - operator: can operate and view
# - sdr: can access sales lead dossiers and view
# - viewer: base read-only access
ROLE_HIERARCHY: dict[UserRole, set[UserRole]] = {
    UserRole.ADMIN: {UserRole.ADMIN, UserRole.OPERATOR, UserRole.SDR, UserRole.VIEWER},
    UserRole.OPERATOR: {UserRole.OPERATOR, UserRole.VIEWER},
    UserRole.SDR: {UserRole.SDR, UserRole.VIEWER},
    UserRole.VIEWER: {UserRole.VIEWER},
}

# Canonical demo credentials according to CLAUDE.md §2
DEMO_USERS: dict[str, dict[str, Any]] = {
    "admin@techopscorp.com": {
        "id": "00000000-0000-4000-a000-000000000001",
        "name": "Platform Administrator",
        "role": UserRole.ADMIN,
        "password": "demo_password",
    },
    "operator@techopscorp.com": {
        "id": "00000000-0000-4000-a000-000000000002",
        "name": "Operations Lead",
        "role": UserRole.OPERATOR,
        "password": "demo_password",
    },
    "sdr@techopscorp.com": {
        "id": "00000000-0000-4000-a000-000000000003",
        "name": "Sales Development Representative",
        "role": UserRole.SDR,
        "password": "demo_password",
    },
    "viewer@techopscorp.com": {
        "id": "00000000-0000-4000-a000-000000000004",
        "name": "Executive Observer",
        "role": UserRole.VIEWER,
        "password": "demo_password",
    },
}


class TokenPayload(BaseModel):
    """Validated claims extracted from an authentication token."""

    sub: str = Field(description="Subject identifier (e.g. user ID or email)")
    email: str = Field(description="User primary email address")
    role: UserRole = Field(description="Canonical RBAC role")
    exp: datetime = Field(description="Expiration timestamp in UTC")
    iat: datetime = Field(description="Issued-at timestamp in UTC")
    jti: str | None = Field(default=None, description="Unique JWT token ID")
    token_type: str = Field(
        default="access", description="Token type: access or refresh"
    )


def hash_password(password: str) -> str:
    """Hash a plaintext password with direct bcrypt and a fresh salt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Safely verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    email: str,
    role: UserRole | str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Generate a cryptographically signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    role_enum = UserRole(role) if isinstance(role, str) else role

    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "role": role_enum.value,
        "exp": int(expires.timestamp()),
        "iat": int(now.timestamp()),
        "jti": str(uuid.uuid4()),
        "token_type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def create_refresh_token(
    subject: str,
    email: str,
    role: UserRole | str,
    expires_delta: timedelta | None = None,
) -> str:
    """Generate a signed JWT refresh token with longer expiration."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + (expires_delta or timedelta(days=7))
    role_enum = UserRole(role) if isinstance(role, str) else role

    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "role": role_enum.value,
        "exp": int(expires.timestamp()),
        "iat": int(now.timestamp()),
        "jti": str(uuid.uuid4()),
        "token_type": "refresh",
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def decode_token(token: str, expected_type: str | None = "access") -> TokenPayload:
    """Decode and validate a JWT string into a typed TokenPayload.

    Raises:
        HTTPException(401): If token is expired, malformed, invalid signature, or wrong type.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )

        if expected_type and payload.get("token_type") != expected_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid token type: expected '{expected_type}'",
                headers={"WWW-Authenticate": "Bearer"},
            )

        role = UserRole(payload["role"])
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        iat = datetime.fromtimestamp(payload["iat"], tz=timezone.utc)

        return TokenPayload(
            sub=str(payload["sub"]),
            email=str(payload["email"]),
            role=role,
            exp=exp,
            iat=iat,
            jti=payload.get("jti"),
            token_type=payload.get("token_type", "access"),
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except (jwt.PyJWTError, ValidationError, KeyError, ValueError) as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {err!s}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login",
    auto_error=False,
)


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> TokenPayload:
    """FastAPI dependency to extract and validate the authenticated user from the Bearer header."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_token(token, expected_type="access")


async def get_optional_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> TokenPayload | None:
    """FastAPI dependency returning None when unauthenticated rather than 401."""
    if not token:
        return None
    try:
        return decode_token(token, expected_type="access")
    except HTTPException:
        return None


def require_role(
    *allowed_roles: UserRole | str,
    strict: bool = False,
) -> Callable[..., Any]:
    """Dependency factory enforcing RBAC on routes.

    Args:
        *allowed_roles: Roles permitted to execute the protected endpoint.
        strict: If True, only the exact roles in allowed_roles are permitted (hierarchy ignored).
                If False (default), role hierarchy is applied (e.g. admin covers operator/sdr/viewer).

    Returns:
        FastAPI dependency returning TokenPayload on authorization, raising 403 otherwise.
    """
    target_roles: set[UserRole] = set()
    for r in allowed_roles:
        target_roles.add(UserRole(r) if isinstance(r, str) else r)

    async def role_checker(
        current_user: Annotated[TokenPayload, Depends(get_current_user)],
    ) -> TokenPayload:
        if strict:
            is_allowed = current_user.role in target_roles
        else:
            user_privileges = ROLE_HIERARCHY.get(current_user.role, {current_user.role})
            is_allowed = any(target in user_privileges for target in target_roles)

        if not is_allowed:
            allowed_names = sorted([r.value for r in target_roles])
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Operation not permitted. Required role: {', '.join(allowed_names)}, "
                    f"current role: '{current_user.role.value}'"
                ),
            )
        return current_user

    return role_checker


# Convenient role-specific dependencies
require_admin = require_role(UserRole.ADMIN)
require_operator = require_role(UserRole.OPERATOR)
require_sdr = require_role(UserRole.SDR)
require_viewer = require_role(UserRole.VIEWER)
