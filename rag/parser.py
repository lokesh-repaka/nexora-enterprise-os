"""Document parser module supporting .md, .txt, and .pdf formats (Phase 5 Task P5-2)."""

import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from backend.app.core.guardrails import (
    scan_prompt_injection,
    scrub_secrets,
    validate_upload_content,
)
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf"}


@dataclass
class ParsedDocument:
    """Structured representation of a parsed document."""

    doc_id: str
    file_type: str
    text: str
    title: str = ""
    file_hash: str = ""
    sections: list[dict[str, Any]] = field(default_factory=list)
    pages: list[dict[str, Any]] = field(default_factory=list)
    page_count: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentParser:
    """Parser for knowledge documents across Markdown, plain text, and PDF formats."""

    @classmethod
    def parse_file(
        cls,
        file_path: str | Path,
        doc_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ParsedDocument:
        """Parse a local file by path."""
        path = Path(file_path)
        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file extension '{ext}'. Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        if doc_id:
            resolved_doc_id = doc_id
        elif path.parent.name and path.parent.name not in {
            ".",
            "",
            "sample_data",
            "data",
        }:
            resolved_doc_id = f"{path.parent.name}:{path.stem}"
        else:
            resolved_doc_id = path.stem
        raw_bytes = path.read_bytes()
        return cls.parse_bytes(
            content=raw_bytes,
            filename=path.name,
            doc_id=resolved_doc_id,
            metadata=metadata,
        )

    @classmethod
    def parse_bytes(
        cls,
        content: bytes,
        filename: str,
        doc_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ParsedDocument:
        """Parse document from raw in-memory bytes with upload validation and secret scrubbing."""
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file extension '{ext}'. Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        # 1. Enforce upload content validation (N7 allowlist, size, integrity)
        validate_upload_content(filename=filename, content=content)

        resolved_doc_id = doc_id or Path(filename).stem
        meta = dict(metadata or {})
        meta["source_filename"] = filename

        if ext == ".md":
            parsed = cls._parse_markdown(content, resolved_doc_id, meta)
        elif ext == ".pdf":
            parsed = cls._parse_pdf(content, resolved_doc_id, meta)
        else:
            parsed = cls._parse_plain_text(content, resolved_doc_id, meta)

        # Security check: scan for prompt injection attempts (N8)
        scan = scan_prompt_injection(parsed.text)
        parsed.metadata["injection_risk"] = scan.injection_risk
        parsed.metadata["injection_score"] = scan.risk_score
        if scan.detected_patterns:
            parsed.metadata["injection_patterns"] = scan.detected_patterns

        return parsed

    @classmethod
    def _parse_markdown(
        cls, content: bytes, doc_id: str, metadata: dict[str, Any]
    ) -> ParsedDocument:
        """Parse markdown extracting headers and section bodies after secret scrubbing."""
        f_hash = hashlib.sha256(content).hexdigest()
        raw_text = content.decode("utf-8", errors="replace")

        # Secret scrub before sectioning and chunking (N7, N8)
        scrub_res = scrub_secrets(raw_text)
        text = scrub_res.sanitized_text
        if scrub_res.has_secrets:
            metadata["secrets_scrubbed_count"] = (
                metadata.get("secrets_scrubbed_count", 0) + scrub_res.secrets_detected
            )
            existing_types = set(metadata.get("scrubbed_secret_types", []))
            existing_types.update(m.secret_type.value for m in scrub_res.matches)
            metadata["scrubbed_secret_types"] = sorted(existing_types)

        sections: list[dict[str, Any]] = []

        # Split on markdown headers (#, ##, ###, etc.)
        lines = text.splitlines()
        current_header = "overview"
        current_level = 1
        current_lines: list[str] = []
        doc_title: str | None = metadata.get("title")

        for line in lines:
            header_match = re.match(r"^(#{1,6})\s+(.*)$", line)
            if header_match:
                if not doc_title and len(header_match.group(1)) == 1:
                    doc_title = header_match.group(2).strip()
                if current_lines:
                    section_text = "\n".join(current_lines).strip()
                    if section_text:
                        sections.append(
                            {
                                "header": current_header,
                                "level": current_level,
                                "text": section_text,
                            }
                        )
                current_level = len(header_match.group(1))
                current_header = header_match.group(2).strip()
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines:
            section_text = "\n".join(current_lines).strip()
            if section_text:
                sections.append(
                    {
                        "header": current_header,
                        "level": current_level,
                        "text": section_text,
                    }
                )

        if not sections:
            sections.append({"header": "body", "level": 1, "text": text.strip()})

        resolved_title = doc_title or doc_id.replace("_", " ").replace(":", " ").title()

        return ParsedDocument(
            doc_id=doc_id,
            file_type="md",
            text=text,
            title=resolved_title,
            file_hash=f_hash,
            sections=sections,
            pages=[{"page_number": 1, "text": text}],
            page_count=1,
            metadata=metadata,
        )

    @classmethod
    def _parse_plain_text(
        cls, content: bytes, doc_id: str, metadata: dict[str, Any]
    ) -> ParsedDocument:
        """Parse plain text documents splitting on paragraph boundaries after secret scrubbing."""
        f_hash = hashlib.sha256(content).hexdigest()
        raw_text = content.decode("utf-8", errors="replace")

        # Secret scrub before sectioning and chunking (N7, N8)
        scrub_res = scrub_secrets(raw_text)
        text = scrub_res.sanitized_text
        if scrub_res.has_secrets:
            metadata["secrets_scrubbed_count"] = (
                metadata.get("secrets_scrubbed_count", 0) + scrub_res.secrets_detected
            )
            existing_types = set(metadata.get("scrubbed_secret_types", []))
            existing_types.update(m.secret_type.value for m in scrub_res.matches)
            metadata["scrubbed_secret_types"] = sorted(existing_types)

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        sections = [
            {"header": f"paragraph_{i + 1}", "level": 1, "text": p}
            for i, p in enumerate(paragraphs)
        ]
        if not sections:
            sections = [{"header": "body", "level": 1, "text": text.strip()}]

        resolved_title = (
            metadata.get("title") or doc_id.replace("_", " ").replace(":", " ").title()
        )

        return ParsedDocument(
            doc_id=doc_id,
            file_type="txt",
            text=text,
            title=resolved_title,
            file_hash=f_hash,
            sections=sections,
            pages=[{"page_number": 1, "text": text}],
            page_count=1,
            metadata=metadata,
        )

    @classmethod
    def _parse_pdf(
        cls, content: bytes, doc_id: str, metadata: dict[str, Any]
    ) -> ParsedDocument:
        """Parse PDF document extracting per-page text after secret scrubbing."""
        f_hash = hashlib.sha256(content).hexdigest()
        reader = PdfReader(io.BytesIO(content))
        pages: list[dict[str, Any]] = []
        full_text_parts: list[str] = []

        for idx, page in enumerate(reader.pages):
            page_num = idx + 1
            raw_page_text = page.extract_text() or ""
            # Secret scrub each page text
            scrub_res = scrub_secrets(raw_page_text)
            page_text = scrub_res.sanitized_text
            if scrub_res.has_secrets:
                metadata["secrets_scrubbed_count"] = (
                    metadata.get("secrets_scrubbed_count", 0)
                    + scrub_res.secrets_detected
                )
                existing_types = set(metadata.get("scrubbed_secret_types", []))
                existing_types.update(m.secret_type.value for m in scrub_res.matches)
                metadata["scrubbed_secret_types"] = sorted(existing_types)

            pages.append({"page_number": page_num, "text": page_text})
            full_text_parts.append(page_text)

        full_text = "\n\n".join(full_text_parts)
        sections = [
            {"header": f"page_{p['page_number']}", "level": 1, "text": p["text"]}
            for p in pages
            if p["text"].strip()
        ]
        if not sections:
            sections = [{"header": "body", "level": 1, "text": full_text}]

        resolved_title = (
            metadata.get("title") or doc_id.replace("_", " ").replace(":", " ").title()
        )

        return ParsedDocument(
            doc_id=doc_id,
            file_type="pdf",
            text=full_text,
            title=resolved_title,
            file_hash=f_hash,
            sections=sections,
            pages=pages,
            page_count=len(reader.pages),
            metadata=metadata,
        )
