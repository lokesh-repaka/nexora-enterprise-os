"""Authentication API router providing login, token refresh, and user profile endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.security import (
    DEMO_USERS,
    TokenPayload,
    UserRole,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    verify_password,
)

logger = get_logger(__name__)

router = APIRouter(tags=["Authentication"])


class LoginRequest(BaseModel):
    """Payload for JSON-based login authentication."""

    email: str = Field(description="User primary email address")
    password: str = Field(description="User password")


class RefreshRequest(BaseModel):
    """Payload for refreshing an expired access token."""

    refresh_token: str = Field(description="Cryptographically signed JWT refresh token")


class UserProfile(BaseModel):
    """Public user identity information returned on authentication."""

    id: str = Field(description="Unique user ID")
    email: str = Field(description="User email address")
    name: str = Field(description="Full user display name")
    role: UserRole = Field(description="Assigned RBAC role")


class TokenResponse(BaseModel):
    """Standard token response containing access and refresh tokens."""

    access_token: str = Field(description="Signed JWT access token")
    refresh_token: str = Field(description="Signed JWT refresh token")
    token_type: str = Field(default="bearer", description="Token schema type")
    expires_in: int = Field(description="Access token lifespan in seconds")
    user: UserProfile = Field(description="Authenticated user profile")


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    """Verify user credentials against canonical demo accounts or user repository."""
    normalized_email = email.lower().strip()
    user = DEMO_USERS.get(normalized_email)
    if not user:
        return None

    stored_password = user["password"]
    # If the password hash begins with bcrypt prefix, verify using constant-time check
    if stored_password.startswith(("$2b$", "$2a$")):
        if not verify_password(password, stored_password):
            return None
    elif password != stored_password:
        return None

    return user


@router.post("/login", response_model=TokenResponse)
async def login(request: Request) -> TokenResponse:
    """Authenticate with email and password, issuing access and refresh tokens.

    Supports both JSON payload and application/x-www-form-urlencoded format for Swagger UI.
    """
    settings = get_settings()
    content_type = request.headers.get("content-type", "")

    if "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        email = str(form.get("username") or form.get("email") or "").strip()
        password = str(form.get("password") or "")
    else:
        try:
            body = await request.json()
            email = str(body.get("email") or body.get("username") or "").strip()
            password = str(body.get("password") or "")
        except (ValueError, TypeError, KeyError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid request body",
            ) from None

    user = authenticate_user(email, password)
    if not user:
        logger.warning("Failed login attempt", extra={"email": email})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = str(user["id"])
    role = user["role"]
    name = str(user["name"])

    access_token = create_access_token(
        subject=user_id,
        email=email,
        role=role,
    )
    refresh_token = create_refresh_token(
        subject=user_id,
        email=email,
        role=role,
    )

    logger.info(
        "User logged in successfully", extra={"email": email, "role": role.value}
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserProfile(
            id=user_id,
            email=email,
            name=name,
            role=role,
        ),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshRequest) -> TokenResponse:
    """Validate a refresh token and issue a newly signed access token."""
    settings = get_settings()
    token_claims = decode_token(payload.refresh_token, expected_type="refresh")

    email = token_claims.email
    user = DEMO_USERS.get(email)

    user_id = str(user["id"]) if user else token_claims.sub
    name = str(user["name"]) if user else email.split("@")[0].title()
    role = user["role"] if user else token_claims.role

    new_access_token = create_access_token(
        subject=user_id,
        email=email,
        role=role,
    )
    new_refresh_token = create_refresh_token(
        subject=user_id,
        email=email,
        role=role,
    )

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserProfile(
            id=user_id,
            email=email,
            name=name,
            role=role,
        ),
    )


@router.get("/me", response_model=UserProfile)
async def get_me(
    current_user: Annotated[TokenPayload, Depends(get_current_user)],
) -> UserProfile:
    """Retrieve the profile and role details of the currently authenticated user."""
    user = DEMO_USERS.get(current_user.email)
    user_id = str(user["id"]) if user else current_user.sub
    name = str(user["name"]) if user else current_user.email.split("@")[0].title()

    return UserProfile(
        id=user_id,
        email=current_user.email,
        name=name,
        role=current_user.role,
    )
