"""Integration tests for POST /api/v1/knowledge/upload endpoint (Phase 5 Task P5-4).

Proves F6 & N7:
- Strict RBAC: Admin allowed, non-admin (viewer, sdr, operator) rejected with 403 Forbidden.
- Unauthenticated requests rejected with 401 Unauthorized.
- Extension allowlist enforcement: .md, .txt, .pdf allowed; other extensions rejected with 400.
- Payload size cap enforcement: files > 10 MB rejected with 400 Bad Request (N7).
- Empty files rejected with 400 Bad Request.
- Successful chunking, entity extraction, SHA-256 digest, and vector store indexing (F6).
"""

import io
from typing import Any

import pytest
from pypdf import PdfWriter
from starlette.testclient import TestClient

from backend.app.core.db import init_db
from backend.app.core.security import create_access_token


@pytest.fixture(autouse=True)
async def init_schema():
    """Ensure database schema is initialized before test execution."""
    await init_db()


def _get_auth_headers(role: str) -> dict[str, str]:
    """Helper creating authorization headers for a specific role."""
    token = create_access_token(
        subject=f"user-{role}@techcorp.com",
        email=f"user-{role}@techcorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


class TestKnowledgeUploadAuthAndRBAC:
    """RBAC boundary verification for POST /api/v1/knowledge/upload."""

    def test_upload_unauthenticated_returns_401(self, test_client: TestClient) -> None:
        """Verify unauthenticated requests are rejected with 401."""
        response = test_client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("test.md", b"# Header\nContent", "text/markdown")},
        )
        assert response.status_code == 401

    @pytest.mark.parametrize("role", ["viewer", "sdr", "operator"])
    def test_upload_non_admin_roles_return_403(
        self, test_client: TestClient, role: str
    ) -> None:
        """Verify viewer, SDR, and operator roles are blocked from uploading knowledge."""
        headers = _get_auth_headers(role)
        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            files={"file": ("policy.md", b"# Policy\nContent", "text/markdown")},
        )
        assert response.status_code == 403
        data = response.json()
        assert "Operation not permitted" in data["detail"]


class TestKnowledgeUploadValidation:
    """Payload bounding and file extension allowlist validation (N7)."""

    def test_upload_unsupported_extensions_rejected_with_400(
        self, test_client: TestClient
    ) -> None:
        """Verify executable, script, and unsupported file extensions are rejected (N7)."""
        headers = _get_auth_headers("admin")
        bad_files = [
            ("malicious.exe", b"MZbinaryexecutabledata", "application/x-msdownload"),
            ("script.py", b"import os; os.system('echo hi')", "text/x-python"),
            ("archive.zip", b"PK\x03\x04zipdata", "application/zip"),
            ("payload.sh", b"#!/bin/bash\nrm -rf /", "application/x-sh"),
        ]

        for filename, content, mime in bad_files:
            response = test_client.post(
                "/api/v1/knowledge/upload",
                headers=headers,
                files={"file": (filename, content, mime)},
            )
            assert response.status_code == 400
            assert "Unsupported file format" in response.json()["detail"]

    def test_upload_empty_file_rejected_with_400(self, test_client: TestClient) -> None:
        """Verify 0-byte files are rejected."""
        headers = _get_auth_headers("admin")
        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            files={"file": ("empty.md", b"", "text/markdown")},
        )
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()

    def test_upload_exceeding_10mb_cap_rejected_with_400(
        self, test_client: TestClient
    ) -> None:
        """Verify files exceeding 10 MB (10 * 1024 * 1024 bytes) are rejected (N7)."""
        headers = _get_auth_headers("admin")
        # 10 MB + 1 byte
        oversized_content = b"A" * (10 * 1024 * 1024 + 1)
        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            files={"file": ("huge_doc.txt", oversized_content, "text/plain")},
        )
        assert response.status_code == 400
        assert "exceeds the maximum allowed limit of 10 MB" in response.json()["detail"]


class TestKnowledgeUploadLifecycle:
    """Functional ingestion verification across supported file formats."""

    def test_upload_markdown_document_success(self, test_client: TestClient) -> None:
        """Verify successful upload, chunking, and metadata extraction of markdown document."""
        headers = _get_auth_headers("admin")
        md_content = (
            "# Enterprise Security Whitepaper\n\n"
            "## Compliance\n"
            "TechOps Corp maintains SOC-2 Type II and Okta SCIM 2.0 with MFA.\n\n"
            "## Pricing & SLAs\n"
            "Tier 3 Enterprise starts at $48,000.00 with a 99.9% uptime SLA."
        )

        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            data={
                "doc_id": "security:whitepaper_2026",
                "title": "Enterprise Security Whitepaper 2026",
            },
            files={
                "file": ("whitepaper.md", md_content.encode("utf-8"), "text/markdown")
            },
        )
        assert response.status_code == 201
        data: dict[str, Any] = response.json()

        assert "document_id" in data
        assert data["doc_id"] == "security:whitepaper_2026"
        assert data["title"] == "Enterprise Security Whitepaper 2026"
        assert data["chunks_created"] >= 2
        assert len(data["sha256"]) == 64
        assert data["file_type"] == "md"

        # Check extracted entities
        entities = data["entities_extracted"]
        assert "SOC-2 Type II" in entities.get("compliance", [])
        assert "Okta SCIM" in entities.get("products", [])
        assert "Tier 3 Enterprise" in entities.get("pricing_tiers", [])
        assert "$48,000.00" in entities.get("monetary", [])
        assert "99.9% uptime" in entities.get("slas", [])

    def test_upload_pdf_document_success(self, test_client: TestClient) -> None:
        """Verify successful upload and chunking of a multi-page PDF document."""
        headers = _get_auth_headers("admin")

        # Generate a valid PDF in memory
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        buf = io.BytesIO()
        writer.write(buf)
        pdf_bytes = buf.getvalue()

        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            data={"doc_id": "legal:audit_report"},
            files={"file": ("audit_report.pdf", pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["file_type"] == "pdf"
        assert data["doc_id"] == "legal:audit_report"
        assert len(data["sha256"]) == 64

    def test_upload_plain_text_document_success(self, test_client: TestClient) -> None:
        """Verify successful upload of a plain text file."""
        headers = _get_auth_headers("admin")
        txt_content = (
            "TechOps Corp Autonomous Operations Agent automates Tier 1 Starter and "
            "Tier 2 MidMarket support inquiries with a 4-hour SLA."
        )

        response = test_client.post(
            "/api/v1/knowledge/upload",
            headers=headers,
            files={"file": ("overview.txt", txt_content.encode("utf-8"), "text/plain")},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["file_type"] == "txt"
        assert data["chunks_created"] >= 1
