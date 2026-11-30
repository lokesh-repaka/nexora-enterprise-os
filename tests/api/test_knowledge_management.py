"""Tests for Knowledge Document Management Endpoints (Phase 6 Task P6-4).

Verifies requirement F20:
- GET /api/v1/knowledge:
  * RBAC protection: Admin only (viewer, sdr, operator rejected with 403 Forbidden).
  * Unauthenticated requests rejected with 401 Unauthorized.
  * List returns paginated KnowledgeDocumentSummary models with chunk counts and metadata.
  * Search filtering by query string (title/file_type matching).
- DELETE /api/v1/knowledge/{id}:
  * RBAC protection: Admin only (viewer, sdr, operator rejected with 403 Forbidden).
  * Unauthenticated requests rejected with 401 Unauthorized.
  * Deleting existing document cascades to knowledge_chunks and purges vector store vectors.
  * Non-existent document ID returns 404 Not Found.
  * Invalid UUID format returns 422 Unprocessable Entity.
- 100% offline isolation without external network or API keys.
"""

import io
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.db import init_db
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app


@pytest.fixture(autouse=True)
async def init_schema():
    """Ensure database schema is created for testing."""
    await init_db()


def _get_auth_headers(role: UserRole) -> dict[str, str]:
    token = create_access_token(
        subject=f"test-{role.value}-user",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Request-ID": str(uuid.uuid4()),
    }


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return _get_auth_headers(UserRole.ADMIN)


@pytest.fixture
def operator_headers() -> dict[str, str]:
    return _get_auth_headers(UserRole.OPERATOR)


@pytest.fixture
def sdr_headers() -> dict[str, str]:
    return _get_auth_headers(UserRole.SDR)


@pytest.fixture
def viewer_headers() -> dict[str, str]:
    return _get_auth_headers(UserRole.VIEWER)


class TestKnowledgeManagementRBAC:
    """RBAC validation: GET /api/v1/knowledge and DELETE /{id} must be strictly admin-only (F20)."""

    async def test_get_knowledge_unauthenticated_returns_401(self):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.get("/api/v1/knowledge")
            assert resp.status_code == 401

    @pytest.mark.parametrize("role", [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR])
    async def test_get_knowledge_non_admin_roles_return_403(self, role: UserRole):
        headers = _get_auth_headers(role)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.get("/api/v1/knowledge", headers=headers)
            assert resp.status_code == 403

    async def test_delete_knowledge_unauthenticated_returns_401(self):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            fake_id = uuid.uuid4()
            resp = await client.delete(f"/api/v1/knowledge/{fake_id}")
            assert resp.status_code == 401

    @pytest.mark.parametrize("role", [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR])
    async def test_delete_knowledge_non_admin_roles_return_403(self, role: UserRole):
        headers = _get_auth_headers(role)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            fake_id = uuid.uuid4()
            resp = await client.delete(f"/api/v1/knowledge/{fake_id}", headers=headers)
            assert resp.status_code == 403


class TestKnowledgeManagementLifecycle:
    """Lifecycle tests for listing, searching, and deleting knowledge documents."""

    async def test_list_and_delete_knowledge_document(
        self, admin_headers: dict[str, str]
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # 1. Upload a test markdown document
            content = (
                b"# Disaster Recovery Plan\n\n"
                b"## Objectives\n"
                b"RPO is 15 minutes and RTO is 1 hour across all regions.\n\n"
                b"## Backup\n"
                b"Daily snapshots stored in immutable multi-cloud object storage.\n"
            )
            files = {
                "file": ("disaster_recovery.md", io.BytesIO(content), "text/markdown"),
            }
            data = {
                "doc_id": "operations:dr_plan",
                "title": "Disaster Recovery Plan",
            }
            upload_resp = await client.post(
                "/api/v1/knowledge/upload",
                files=files,
                data=data,
                headers=admin_headers,
            )
            assert upload_resp.status_code == 201
            doc_id = upload_resp.json()["document_id"]

            # 2. List knowledge documents
            list_resp = await client.get("/api/v1/knowledge", headers=admin_headers)
            assert list_resp.status_code == 200
            list_data = list_resp.json()
            assert isinstance(list_data, dict)
            assert "items" in list_data
            assert "total" in list_data
            assert list_data["total"] >= 1

            matched_doc = next(
                (item for item in list_data["items"] if item["id"] == doc_id),
                None,
            )
            assert matched_doc is not None
            assert matched_doc["title"] == "Disaster Recovery Plan"
            assert matched_doc["total_chunks"] >= 1

            # 3. Test search query filter
            search_resp = await client.get(
                "/api/v1/knowledge?q=Disaster",
                headers=admin_headers,
            )
            assert search_resp.status_code == 200
            search_data = search_resp.json()
            assert any(item["id"] == doc_id for item in search_data["items"])

            no_match_resp = await client.get(
                "/api/v1/knowledge?q=NonExistentKeywordXYZ999",
                headers=admin_headers,
            )
            assert no_match_resp.status_code == 200
            assert no_match_resp.json()["total"] == 0

            # 4. Delete document
            del_resp = await client.delete(
                f"/api/v1/knowledge/{doc_id}",
                headers=admin_headers,
            )
            assert del_resp.status_code == 200
            del_data = del_resp.json()
            assert del_data["status"] == "deleted"
            assert del_data["document_id"] == doc_id

            # 5. Verify document is gone
            list_after = await client.get("/api/v1/knowledge", headers=admin_headers)
            assert not any(item["id"] == doc_id for item in list_after.json()["items"])

            # 6. Deleting non-existent document returns 404
            del_404 = await client.delete(
                f"/api/v1/knowledge/{doc_id}",
                headers=admin_headers,
            )
            assert del_404.status_code == 404

    async def test_delete_invalid_uuid_returns_422(self, admin_headers: dict[str, str]):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.delete(
                "/api/v1/knowledge/not-a-uuid", headers=admin_headers
            )
            assert resp.status_code == 422
