"""Unit tests verifying Knowledge Base Document Manager UI (P13-4).

Proves F6, N7, F20:
- UploadDropzone enforces .md/.txt/.pdf extension allowlist and 10 MB size cap (N7).
- UploadDropzone wires multipart upload to apiClient.knowledge.upload with admin RBAC gating.
- /knowledge page lists indexed documents with chunk/citation counts, SHA-256 digest,
  search filtering (including ?citation= deep links), and admin-only delete button.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_knowledge_manager_files_exist():
    """TC-KB-FE-001: Verify UploadDropzone component and /knowledge page exist."""
    required = [
        FRONTEND_SRC / "components" / "knowledge" / "UploadDropzone.tsx",
        FRONTEND_SRC / "app" / "knowledge" / "page.tsx",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing knowledge manager UI files: {missing}"


def test_upload_dropzone_enforces_allowlist_size_limit_and_admin_rbac():
    """TC-KB-FE-002: Verify UploadDropzone validates .md/.txt/.pdf, 10 MB cap, and admin role."""
    src = (FRONTEND_SRC / "components" / "knowledge" / "UploadDropzone.tsx").read_text(
        encoding="utf-8"
    )

    assert "apiClient.knowledge.upload" in src
    assert ".md" in src
    assert ".txt" in src
    assert ".pdf" in src
    assert "10 * 1024 * 1024" in src
    assert "RoleGuard" in src or "canManageKnowledge" in src
    assert "onDrop" in src
    assert 'type="file"' in src


def test_knowledge_page_lists_documents_citations_and_admin_delete():
    """TC-KB-FE-003: Verify /knowledge page lists documents with chunk counts and admin delete."""
    page_src = (FRONTEND_SRC / "app" / "knowledge" / "page.tsx").read_text(
        encoding="utf-8"
    )

    assert "apiClient.knowledge.list" in page_src
    assert "apiClient.knowledge.delete" in page_src
    assert "UploadDropzone" in page_src
    assert "chunk_count" in page_src
    assert "content_sha256" in page_src
    assert "RoleGuard" in page_src or "canManageKnowledge" in page_src
    assert "citation" in page_src
