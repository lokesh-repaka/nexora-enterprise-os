"""API integration tests for Account and Contact browse endpoints (Phase 4 Task P4-2)."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app
from database.seed import seed_database


@pytest.fixture(autouse=True)
async def seed_data():
    """Ensure database schema is initialized and seeded with sample accounts and contacts."""
    await init_db()
    async with get_sessionmaker()() as session:
        await seed_database(session)


def get_auth_header(role: UserRole = UserRole.VIEWER) -> dict[str, str]:
    token = create_access_token(
        subject="test-user-id",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_accounts_unauthenticated_returns_401():
    """Verify browse endpoints enforce authentication."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/api/v1/accounts")
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_accounts_accessible_by_all_roles():
    """Verify viewer, sdr, operator, and admin can all browse accounts."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        for role in [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR, UserRole.ADMIN]:
            resp = await ac.get("/api/v1/accounts", headers=get_auth_header(role))
            assert (
                resp.status_code == 200
            ), f"Role {role} failed with {resp.status_code}"


@pytest.mark.asyncio
async def test_list_accounts_pagination_and_structure():
    """Verify pagination metadata and account item fields."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/api/v1/accounts?page=1&size=5", headers=headers)
        assert resp.status_code == 200
        data = resp.json()

        assert data["total"] == 20
        assert data["page"] == 1
        assert data["size"] == 5
        assert data["pages"] == 4
        assert len(data["items"]) == 5

        first = data["items"][0]
        assert "id" in first
        assert "domain" in first
        assert "company_name" in first
        assert "tier" in first
        assert "created_at" in first


@pytest.mark.asyncio
async def test_list_accounts_filtering_by_tier():
    """Verify filtering accounts by tier."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(
            "/api/v1/accounts?tier=TIER_1_ENTERPRISE", headers=headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert item["tier"] == "TIER_1_ENTERPRISE"


@pytest.mark.asyncio
async def test_list_accounts_search_by_domain_or_name():
    """Verify substring search on company name or domain."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/api/v1/accounts?search=apex", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert any(
            "apex" in item["domain"].lower()
            or "apex" in item["company_name"].lower()
            for item in data["items"]
        )


@pytest.mark.asyncio
async def test_get_account_by_id_returns_detail_with_contacts():
    """Verify GET /api/v1/accounts/{id} returns full account dossier and affiliated contacts."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # 1. Fetch first account ID from list
        list_resp = await ac.get("/api/v1/accounts?size=1", headers=headers)
        account_id = list_resp.json()["items"][0]["id"]

        # 2. Fetch detail
        resp = await ac.get(f"/api/v1/accounts/{account_id}", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == account_id
        assert "account_dossier" in data
        assert "contacts" in data
        assert len(data["contacts"]) >= 1


@pytest.mark.asyncio
async def test_get_nonexistent_account_returns_404():
    """Verify non-existent account ID returns 404."""
    headers = get_auth_header(UserRole.VIEWER)
    random_id = str(uuid.uuid4())
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(f"/api/v1/accounts/{random_id}", headers=headers)
        assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_account_contacts_endpoint():
    """Verify GET /api/v1/accounts/{id}/contacts returns contact list."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        list_resp = await ac.get("/api/v1/accounts?size=1", headers=headers)
        account_id = list_resp.json()["items"][0]["id"]

        resp = await ac.get(
            f"/api/v1/accounts/{account_id}/contacts", headers=headers
        )
        assert resp.status_code == 200
        contacts = resp.json()
        assert isinstance(contacts, list)
        assert len(contacts) == 2  # Each seeded account has exactly 2 contacts
        assert any(c["is_primary"] is True for c in contacts)


@pytest.mark.asyncio
async def test_get_nonexistent_account_contacts_returns_404():
    """Verify contacts query for invalid account returns 404."""
    headers = get_auth_header(UserRole.VIEWER)
    random_id = str(uuid.uuid4())
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(
            f"/api/v1/accounts/{random_id}/contacts", headers=headers
        )
        assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_contacts_pagination_and_filter():
    """Verify GET /api/v1/contacts lists contacts with pagination and search."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/api/v1/contacts?page=1&size=10", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 40
        assert len(data["items"]) == 10

        # Search contacts
        search_resp = await ac.get(
            "/api/v1/contacts?search=techopscorp.com", headers=headers
        )
        assert search_resp.status_code == 200


@pytest.mark.asyncio
async def test_get_contact_by_id():
    """Verify GET /api/v1/contacts/{id} returns contact details."""
    headers = get_auth_header(UserRole.VIEWER)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        list_resp = await ac.get("/api/v1/contacts?size=1", headers=headers)
        contact_id = list_resp.json()["items"][0]["id"]

        resp = await ac.get(f"/api/v1/contacts/{contact_id}", headers=headers)
        assert resp.status_code == 200
        contact = resp.json()
        assert contact["id"] == contact_id
        assert "email" in contact
        assert "name" in contact


@pytest.mark.asyncio
async def test_get_nonexistent_contact_returns_404():
    """Verify non-existent contact ID returns 404."""
    headers = get_auth_header(UserRole.VIEWER)
    random_id = str(uuid.uuid4())
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(f"/api/v1/contacts/{random_id}", headers=headers)
        assert resp.status_code == 404
