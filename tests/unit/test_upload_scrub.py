"""Unit tests for upload content validation and pre-chunking secret scrubber (Phase 7 Task P7-3).

Enforces Security Requirements N7 & N8:
- Extension allowlist (.md, .txt, .pdf)
- Payload non-empty check
- File size cap (MAX_UPLOAD_MB)
- Text and PDF payload integrity (null byte injection, PDF magic headers)
- Pre-chunking secret scrub engine (API keys, AWS credentials, DB passwords, private keys, JWTs)
- Integration with DocumentParser, SemanticChunker, and POST /api/v1/knowledge/upload
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import init_db
from backend.app.core.guardrails import (
    ALLOWED_EXTENSIONS,
    UploadValidationError,
    mask_secret,
    scrub_secrets,
    validate_upload_content,
)
from backend.app.core.security import create_access_token
from backend.app.main import create_app
from rag.chunker import SemanticChunker
from rag.parser import DocumentParser, ParsedDocument


class TestUploadContentValidation:
    """Tests for validate_upload_content enforcing PRD N7 security boundaries."""

    def test_allowed_extensions_pass(self) -> None:
        """Supported extensions (.md, .txt, .pdf) pass format validation."""
        for ext in ALLOWED_EXTENSIONS:
            filename = f"document{ext}"
            content = (
                b"%PDF-1.4 sample pdf content"
                if ext == ".pdf"
                else b"# Valid Title\n\nContent"
            )
            # Should not raise
            validate_upload_content(filename=filename, content=content)

    def test_unsupported_extensions_rejected(self) -> None:
        """Disallowed extensions must be rejected with UploadValidationError."""
        disallowed = [
            "malware.exe",
            "script.sh",
            "archive.zip",
            "presentation.pptx",
            "word.docx",
            "data.csv",
            "code.py",
        ]
        for name in disallowed:
            with pytest.raises(UploadValidationError) as exc_info:
                validate_upload_content(filename=name, content=b"sample content")
            assert exc_info.value.code == "UNSUPPORTED_EXTENSION"
            assert "Unsupported file format" in exc_info.value.message

    def test_empty_content_rejected(self) -> None:
        """Zero-byte file payload must be rejected."""
        with pytest.raises(UploadValidationError) as exc_info:
            validate_upload_content(filename="empty.md", content=b"")
        assert exc_info.value.code == "EMPTY_PAYLOAD"
        assert "empty" in exc_info.value.message.lower()

    def test_oversized_content_rejected(self) -> None:
        """Payload exceeding size cap must be rejected."""
        cap_bytes = 1024  # 1 KB override
        oversized = b"A" * (cap_bytes + 1)
        with pytest.raises(UploadValidationError) as exc_info:
            validate_upload_content(
                filename="large.md",
                content=oversized,
                max_size_bytes=cap_bytes,
            )
        assert exc_info.value.code == "FILE_TOO_LARGE"
        assert "exceeds" in exc_info.value.message.lower()

    def test_null_bytes_in_text_rejected(self) -> None:
        """Text and markdown files with null bytes (binary injection) must be rejected."""
        malicious_text = b"# Document Title\n\nSome text with null byte \x00 in payload"
        for name in ["document.md", "notes.txt"]:
            with pytest.raises(UploadValidationError) as exc_info:
                validate_upload_content(filename=name, content=malicious_text)
            assert exc_info.value.code == "BINARY_PAYLOAD_IN_TEXT"
            assert "null bytes" in exc_info.value.message.lower()

    def test_invalid_pdf_header_rejected(self) -> None:
        """PDF files without canonical %PDF- magic bytes must be rejected."""
        corrupt_pdf = b"This is not a real PDF document file."
        with pytest.raises(UploadValidationError) as exc_info:
            validate_upload_content(filename="corrupt.pdf", content=corrupt_pdf)
        assert exc_info.value.code == "INVALID_PDF_HEADER"
        assert "%PDF-" in exc_info.value.message


class TestSecretScrubberEngine:
    """Tests for scrub_secrets detecting and redacting confidential credentials (N7, N8)."""

    def test_benign_content_unmodified(self) -> None:
        """Text without credentials passes through completely unmodified."""
        text = (
            "# Enterprise Rate Card\n\n"
            "Tier 1: $120/seat/month.\n"
            "Tier 2: $85/seat/month.\n"
            "All tiers include dedicated SLA."
        )
        res = scrub_secrets(text)
        assert res.has_secrets is False
        assert res.secrets_detected == 0
        assert res.sanitized_text == text
        assert res.matches == []

    def test_empty_content(self) -> None:
        """Empty input safely returns empty sanitized text."""
        res = scrub_secrets("")
        assert res.has_secrets is False
        assert res.secrets_detected == 0
        assert res.sanitized_text == ""

    def test_scrub_openai_api_keys(self) -> None:
        """OpenAI standard and project API keys are scrubbed."""
        text = (
            "Configuration setup:\n"
            "export OPENAI_API_KEY=sk-proj-abc12345678901234567890abcdef\n"
            "legacy_key=sk-12345678901234567890123456\n"
        )
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert res.secrets_detected == 2
        assert "sk-proj-" not in res.sanitized_text
        assert "[REDACTED_SECRET:openai_api_key]" in res.sanitized_text

    def test_scrub_anthropic_api_keys(self) -> None:
        """Anthropic API keys are scrubbed."""
        text = "claude_key: sk-ant-api03-abc123456789012345678901234567890"
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "sk-ant-" not in res.sanitized_text
        assert "[REDACTED_SECRET:anthropic_api_key]" in res.sanitized_text

    def test_scrub_google_api_keys(self) -> None:
        """Google API keys are scrubbed."""
        text = "google_creds = 'AIzaSyD1234567890123456789012345678901'"
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "AIzaSy" not in res.sanitized_text
        assert "[REDACTED_SECRET:google_api_key]" in res.sanitized_text

    def test_scrub_github_personal_access_tokens(self) -> None:
        """GitHub personal access tokens (classic and fine-grained) are scrubbed."""
        text = (
            "token: ghp_123456789012345678901234567890123456\n"
            "pat: github_pat_11AAAAAAA0123456789012_abcdef1234567890\n"
        )
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert res.secrets_detected == 2
        assert "ghp_" not in res.sanitized_text
        assert "github_pat_" not in res.sanitized_text
        assert "[REDACTED_SECRET:github_token]" in res.sanitized_text

    def test_scrub_aws_access_key_ids(self) -> None:
        """AWS Access Key IDs are scrubbed."""
        text = "AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'"
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "AKIA" not in res.sanitized_text
        assert "[REDACTED_SECRET:aws_access_key_id]" in res.sanitized_text

    def test_scrub_private_cryptographic_keys(self) -> None:
        """RSA / OpenSSH private key blocks are scrubbed."""
        text = (
            "Host key configuration:\n"
            "-----BEGIN RSA PRIVATE KEY-----\n"
            "MIIEowIBAAKCAQEA0Y1m9/fake/key/block/data/here/abcdef\n"
            "1234567890==\n"
            "-----END RSA PRIVATE KEY-----\n"
            "Next line of document."
        )
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "-----BEGIN RSA PRIVATE KEY-----" not in res.sanitized_text
        assert "[REDACTED_SECRET:private_key]" in res.sanitized_text
        assert "Next line of document." in res.sanitized_text

    def test_scrub_database_urls_with_passwords(self) -> None:
        """Database URLs have passwords stripped while preserving host and db name."""
        text = (
            "Database connections:\n"
            "postgres://app_user:SuperSecretPassword123!@db.internal.net:5432/production_db\n"
            "mysql://root:AnotherRootPassword99@mysql.internal:3306/crm\n"
        )
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "SuperSecretPassword123!" not in res.sanitized_text
        assert "AnotherRootPassword99" not in res.sanitized_text
        assert (
            "postgres://app_user:[REDACTED_SECRET:db_password]@db.internal.net:5432/production_db"
            in res.sanitized_text
        )
        assert (
            "mysql://root:[REDACTED_SECRET:db_password]@mysql.internal:3306/crm"
            in res.sanitized_text
        )

    def test_scrub_jwt_tokens(self) -> None:
        """JWT bearer tokens are scrubbed."""
        jwt_sample = (
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIn0."
            "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        )
        text = f"Authorization header: Bearer {jwt_sample}"
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c" not in res.sanitized_text

    def test_scrub_explicit_secret_assignments(self) -> None:
        """Assignments like client_secret = '...' or password: '...' are scrubbed."""
        text = (
            "client_secret = 'MyUltraSecretToken99!'\n"
            "password: 'ConfidentialDatabasePass1'\n"
        )
        res = scrub_secrets(text)
        assert res.has_secrets is True
        assert "MyUltraSecretToken99!" not in res.sanitized_text
        assert "ConfidentialDatabasePass1" not in res.sanitized_text
        assert "[REDACTED_SECRET:credential]" in res.sanitized_text

    def test_mask_secret_helper(self) -> None:
        """Helper returns masked preview safe for logs."""
        assert mask_secret("sk-1234567890abcdef") == "sk-1...cdef"
        assert mask_secret("short") == "***"


class TestDocumentParserSecretScrubbing:
    """Tests verifying DocumentParser cleans credentials during document ingestion."""

    def test_markdown_parsed_with_scrubbed_secrets(self) -> None:
        """DocumentParser.parse_bytes scrubs secrets in document text and sections."""
        md_raw = (
            b"# Infrastructure Guide\n\n"
            b"## Database Access\n"
            b"Connect using postgres://dbuser:ConfidentialP@ssword999@localhost:5432/core\n\n"
            b"## API Access\n"
            b"Use OpenAI key sk-proj-123456789012345678901234567890 for embeddings.\n"
        )

        parsed = DocumentParser.parse_bytes(md_raw, filename="guide.md")
        assert "ConfidentialP@ssword999" not in parsed.text
        assert "sk-proj-12345678901234567890" not in parsed.text
        assert "[REDACTED_SECRET:db_password]" in parsed.text
        assert "[REDACTED_SECRET:openai_api_key]" in parsed.text

        # Verify sections are clean
        for sec in parsed.sections:
            assert "ConfidentialP@ssword999" not in sec["text"]
            assert "sk-proj-" not in sec["text"]

        # Verify metadata
        assert parsed.metadata.get("secrets_scrubbed_count", 0) >= 2
        assert "db_credential" in parsed.metadata.get("scrubbed_secret_types", [])
        assert "api_key" in parsed.metadata.get("scrubbed_secret_types", [])

    def test_plain_text_parsed_with_scrubbed_secrets(self) -> None:
        """DocumentParser cleans credentials in plain text documents."""
        txt_raw = (
            b"Server Credentials\n\n"
            b"AWS_ACCESS_KEY_ID: AKIAIOSFODNN7EXAMPLE\n\n"
            b"Next paragraph here."
        )

        parsed = DocumentParser.parse_bytes(txt_raw, filename="creds.txt")
        assert "AKIAIOSFODNN7EXAMPLE" not in parsed.text
        assert "[REDACTED_SECRET:aws_access_key_id]" in parsed.text
        assert parsed.metadata.get("secrets_scrubbed_count") == 1


class TestSemanticChunkerSecretScrubbing:
    """Tests verifying SemanticChunker sanitizes chunks as pre-chunking defense-in-depth."""

    def test_chunker_guarantees_scrubbed_content(self) -> None:
        """Chunks created from unscrubbed ParsedDocument are cleaned before vectorization."""
        raw_doc = ParsedDocument(
            doc_id="sec_test",
            file_type="txt",
            text="Unscrubbed text with apiKey = 'sk-proj-supersecretkey1234567890123456'",
            title="Security Test",
            file_hash="hash123",
            sections=[
                {
                    "header": "sec1",
                    "level": 1,
                    "text": "apiKey = 'sk-proj-supersecretkey1234567890123456'",
                }
            ],
            pages=[
                {
                    "page_number": 1,
                    "text": "apiKey = 'sk-proj-supersecretkey1234567890123456'",
                }
            ],
            page_count=1,
            metadata={},
        )

        chunker = SemanticChunker(chunk_size=200, chunk_overlap=20)
        chunks = chunker.chunk_document(raw_doc)

        assert len(chunks) > 0
        for chunk in chunks:
            assert "sk-proj-supersecretkey" not in chunk.content
            assert "[REDACTED_SECRET:" in chunk.content
            assert chunk.metadata.get("secrets_scrubbed") is True


class TestKnowledgeUploadAPIValidationAndScrub:
    """Integration tests for POST /api/v1/knowledge/upload with validation and scrubbing."""

    @pytest.fixture(autouse=True)
    async def init_schema(self) -> None:
        """Ensure database schema is initialized before test execution."""
        await init_db()

    @pytest.mark.asyncio
    async def test_upload_rejected_unsupported_extension(
        self, sqlite_session: AsyncSession
    ) -> None:
        """Upload API returns 400 for disallowed file extensions."""
        app = create_app()
        token = create_access_token(
            subject="00000000-0000-4000-a000-000000000001",
            email="admin@techopscorp.com",
            role="admin",
        )
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            files = {
                "file": ("malicious.exe", b"binary payload", "application/octet-stream")
            }
            response = await client.post(
                "/api/v1/knowledge/upload",
                files=files,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 400
            data = response.json()
            assert "Unsupported file format" in data["detail"]

    @pytest.mark.asyncio
    async def test_upload_rejected_empty_payload(
        self, sqlite_session: AsyncSession
    ) -> None:
        """Upload API returns 400 for empty payloads."""
        app = create_app()
        token = create_access_token(
            subject="00000000-0000-4000-a000-000000000001",
            email="admin@techopscorp.com",
            role="admin",
        )
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            files = {"file": ("empty.md", b"", "text/markdown")}
            response = await client.post(
                "/api/v1/knowledge/upload",
                files=files,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 400
            data = response.json()
            assert "empty" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_upload_rejected_null_byte_binary_injection(
        self, sqlite_session: AsyncSession
    ) -> None:
        """Upload API returns 400 for text files containing null bytes."""
        app = create_app()
        token = create_access_token(
            subject="00000000-0000-4000-a000-000000000001",
            email="admin@techopscorp.com",
            role="admin",
        )
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            files = {
                "file": (
                    "injected.md",
                    b"# Title\n\x00\x00Binary payload",
                    "text/markdown",
                )
            }
            response = await client.post(
                "/api/v1/knowledge/upload",
                files=files,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 400
            data = response.json()
            assert "null bytes" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_upload_with_secrets_scrubbed_and_indexed(
        self, sqlite_session: AsyncSession
    ) -> None:
        """Upload API accepts valid document, scrubs embedded secrets, and indexes cleanly."""
        app = create_app()
        token = create_access_token(
            subject="00000000-0000-4000-a000-000000000001",
            email="admin@techopscorp.com",
            role="admin",
        )
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            content = (
                b"# Partner Integration Specs\n\n"
                b"## Authentication\n"
                b"Use staging token: ghp_123456789012345678901234567890123456\n\n"
                b"## Endpoints\n"
                b"Endpoint: https://api.partner.com/v1\n"
            )
            files = {"file": ("partner_specs.md", content, "text/markdown")}
            data_form = {
                "doc_id": "integration:partner_specs",
                "title": "Partner Integration Specs",
            }
            response = await client.post(
                "/api/v1/knowledge/upload",
                files=files,
                data=data_form,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 201
            resp_data = response.json()
            assert resp_data["title"] == "Partner Integration Specs"
            assert resp_data["chunks_created"] > 0
