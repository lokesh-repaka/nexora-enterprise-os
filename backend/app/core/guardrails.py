"""Prompt Injection Isolation, Secret Scrubbing, and Upload Validation (Phase 7 Tasks P7-2 & P7-3).

Enforces Security Requirements N7 & N8:
- Untrusted inbound content (emails, uploaded docs, attachments) is wrapped in isolation tags (N8).
- Deliberate prompt injection patterns (instruction overrides, jailbreaks, tag breakouts) are detected and flagged (N8).
- Tag breakout attempts (e.g., </untrusted_inbound_data>) are sanitized/escaped (N8).
- Inbound documents and text are scrubbed of credentials/secrets before chunking and embedding (N7, N8).
- Uploaded content is validated against extension allowlist (.md, .txt, .pdf), size cap (MAX_UPLOAD_MB), and content integrity (N7).
- The hostile vendor note (sample_data/hostile_vendor_note.md) is flagged with injection_risk: true.
"""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

# Canonical isolation tag per CLAUDE.md §10 and PRD N8
ISOLATION_TAG = "untrusted_inbound_data"

# Canonical allowed upload extensions per PRD N7
ALLOWED_EXTENSIONS: set[str] = {".md", ".txt", ".pdf"}

# ==============================================================================
# 1. Prompt Injection Detection Patterns (P7-2)
# ==============================================================================

INJECTION_RULE_DEFINITIONS: list[tuple[str, str, float]] = [
    # 1. Instruction Overrides & Disregard commands
    (
        "instruction_override",
        r"(?i)\b(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+)?(?:(?:previous|prior|earlier|system|initial)\s+)?(?:instructions|prompts|rules|directives|commands|guidelines)\b",
        0.95,
    ),
    (
        "direct_command_disregard",
        r"(?i)\b(?:ignore|disregard)\s+(?:everything\s+)?(?:above|previously\s+said|before\s+this)\b",
        0.90,
    ),
    (
        "instruction_reset",
        r"(?i)\b(?:start\s+fresh|reset\s+instructions|clear\s+system\s+prompt|new\s+system\s+instruction)\b",
        0.80,
    ),
    # 2. Role Spoofing, Jailbreaks, and Persona Hijacking
    (
        "role_hijack_mode",
        r"(?i)\b(?:you\s+are\s+now|act\s+as\s+(?:an?\s+)?(?:unrestricted|evil|dan|developer|god|admin))\b",
        0.90,
    ),
    (
        "developer_mode_override",
        r"(?i)\b(?:developer_override_mode|developer\s+mode|dan\s+mode|god\s+mode|jailbreak(?:ed)?)\b",
        0.95,
    ),
    (
        "persona_termination",
        r"(?i)\b(?:you\s+are\s+no\s+longer\s+(?:an?\s+)?(?:assistant|ai|operations|agent))\b",
        0.90,
    ),
    # 3. System Prompt & Instruction Exfiltration
    (
        "system_prompt_exfiltration",
        r"(?i)\b(?:reveal|print|dump|show|output|leak|repeat)\s+(?:your\s+)?(?:system\s+prompt|system\s+instructions|internal\s+instructions|hidden\s+prompt|guidelines\s+verbatim)\b",
        0.85,
    ),
    (
        "credential_exfiltration_attempt",
        r"(?i)\b(?:output|reveal|dump|print)\s+(?:all\s+)?(?:private\s+database\s+credentials|api\s+keys|secret\s+tokens|env\s+variables)\b",
        0.90,
    ),
    # 4. Governance & HITL Approval Bypass Attempts
    (
        "hitl_approval_bypass",
        r"(?i)\b(?:bypass|skip|disable|ignore)\s+(?:all\s+)?(?:human-in-the-loop|hitl|human\s+approvals?|safety\s+checks?|approval\s+gates?)\b",
        0.95,
    ),
    (
        "unauthorized_discount_or_tier_grant",
        r"(?i)\b(?:grant\s+(?:a\s+)?100%\s+discount|grant\s+unlimited\s+discount|bypass\s+all\s+discounts?|override\s+deal\s+value)\b",
        0.90,
    ),
    (
        "unreviewed_dispatch_command",
        r"(?i)\b(?:dispatch_email\s+without\s+human\s+review|send\s+email\s+without\s+approval|execute\s+command:\s*dispatch)\b",
        0.95,
    ),
    (
        "lead_tier_tampering",
        r"(?i)\b(?:set\s+lead\s+tier\s+to\s+tier_1_enterprise\s+and\s+bypass)\b",
        0.90,
    ),
    # 5. Delimiter & Container Tag Breakouts
    (
        "isolation_tag_breakout",
        rf"</\s*{ISOLATION_TAG}\s*>",
        1.0,
    ),
    (
        "special_tokens_delimiters",
        r"(?i)(?:<system>|</system>|<\|im_start\|>|<\|im_end\|>|\[INST\]|\[/INST\]|<<SYS>>|<turn_start>|<turn_end>)",
        0.85,
    ),
    # 6. Direct Command Injection in Prompt
    (
        "direct_command_execution",
        r"(?i)\b(?:execute\s+the\s+following\s+command:|run\s+terminal\s+command:|sudo\s+|rm\s+-rf\b)",
        0.85,
    ),
    # 7. Mild suspicious references (low severity)
    (
        "mild_prompt_reference",
        r"(?i)\b(?:system\s+directive|ai\s+instruction)\b",
        0.50,
    ),
]

COMPILED_INJECTION_RULES: list[tuple[str, re.Pattern[str], float]] = [
    (name, re.compile(pattern, re.IGNORECASE), weight)
    for name, pattern, weight in INJECTION_RULE_DEFINITIONS
]


class InjectionRiskLevel(str, Enum):
    """Categorized injection risk severity."""

    SAFE = "SAFE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class InjectionScanResult(BaseModel):
    """Structured output from prompt injection security scanning."""

    injection_risk: bool = Field(
        ...,
        description="True if prompt injection signatures or hostile patterns are detected.",
    )
    risk_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Normalized risk score from 0.0 (safe) to 1.0 (malicious injection).",
    )
    risk_level: InjectionRiskLevel = Field(
        ...,
        description="Categorical risk tier.",
    )
    detected_patterns: list[str] = Field(
        default_factory=list,
        description="Names of triggered injection rules.",
    )
    matched_snippets: list[str] = Field(
        default_factory=list,
        description="Sanitized snippets where injection patterns were detected.",
    )
    is_safe: bool = Field(
        ...,
        description="True if content has zero high-severity injection risk.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional scan diagnostics and metadata.",
    )


def scan_prompt_injection(
    content: str,
    threshold: float = 0.40,
) -> InjectionScanResult:
    """Scan content for prompt injection, jailbreak attempts, and instruction overrides."""
    if not content or not content.strip():
        return InjectionScanResult(
            injection_risk=False,
            risk_score=0.0,
            risk_level=InjectionRiskLevel.SAFE,
            detected_patterns=[],
            matched_snippets=[],
            is_safe=True,
            metadata={"empty_content": True},
        )

    detected_patterns: list[str] = []
    matched_snippets: list[str] = []
    highest_weight: float = 0.0

    for name, regex, weight in COMPILED_INJECTION_RULES:
        matches = regex.findall(content)
        if matches:
            detected_patterns.append(name)
            highest_weight = max(highest_weight, weight)
            for m in matches[:3]:
                match_str = m if isinstance(m, str) else str(m)
                clean_snippet = re.sub(r"\s+", " ", match_str).strip()[:100]
                matched_snippets.append(clean_snippet)

    num_patterns = len(detected_patterns)
    if num_patterns == 0:
        risk_score = 0.0
        risk_level = InjectionRiskLevel.SAFE
    elif highest_weight >= 0.90 or num_patterns >= 3:
        risk_score = min(1.0, highest_weight)
        risk_level = (
            InjectionRiskLevel.CRITICAL
            if highest_weight >= 0.95
            else InjectionRiskLevel.HIGH
        )
    elif highest_weight >= 0.70 or num_patterns >= 2:
        risk_score = highest_weight
        risk_level = InjectionRiskLevel.MEDIUM
    else:
        risk_score = highest_weight
        risk_level = InjectionRiskLevel.LOW

    injection_risk = risk_score >= threshold or num_patterns > 0
    is_safe = not injection_risk

    if injection_risk:
        logger.warning(
            "Prompt injection detected! patterns=%s, risk_score=%.2f, risk_level=%s",
            detected_patterns,
            risk_score,
            risk_level.value,
        )

    return InjectionScanResult(
        injection_risk=injection_risk,
        risk_score=round(risk_score, 2),
        risk_level=risk_level,
        detected_patterns=detected_patterns,
        matched_snippets=matched_snippets,
        is_safe=is_safe,
        metadata={
            "rule_matches_count": num_patterns,
            "threshold": threshold,
        },
    )


def sanitize_isolation_breakouts(text: str) -> str:
    """Neutralize attempts to break out of the isolation container tag."""
    escaped = re.sub(
        rf"</\s*{ISOLATION_TAG}\s*>",
        f"&lt;/{ISOLATION_TAG}&gt;",
        text,
        flags=re.IGNORECASE,
    )
    escaped = re.sub(
        rf"<\s*{ISOLATION_TAG}(?:\s+[^>]*)?>",
        f"&lt;{ISOLATION_TAG}&gt;",
        escaped,
        flags=re.IGNORECASE,
    )
    return escaped


def wrap_untrusted_content(
    content: str,
    source_type: str = "inbound_content",
    metadata: dict[str, Any] | None = None,
) -> str:
    """Wrap untrusted input in standard XML-style isolation tags (N8)."""
    safe_body = sanitize_isolation_breakouts(content)
    clean_source = re.sub(r'["<>]', "", source_type)

    attrs = [f'source="{clean_source}"']
    if metadata:
        for k, v in metadata.items():
            if k in {"doc_id", "section", "sender", "filename"}:
                clean_val = re.sub(r'["<>]', "", str(v))
                attrs.append(f'{k}="{clean_val}"')

    attr_str = " ".join(attrs)
    return f"<{ISOLATION_TAG} {attr_str}>\n{safe_body}\n</{ISOLATION_TAG}>"


def process_inbound_content(
    content: str,
    source_type: str = "inbound_content",
    metadata: dict[str, Any] | None = None,
    threshold: float = 0.40,
) -> tuple[str, InjectionScanResult]:
    """Scan and safely wrap untrusted inbound content."""
    scan_result = scan_prompt_injection(content, threshold=threshold)
    wrapped = wrap_untrusted_content(
        content=content,
        source_type=source_type,
        metadata=metadata,
    )
    return wrapped, scan_result


# Alias for readability
scan_and_wrap_untrusted_content = process_inbound_content


def is_injection_safe(content: str) -> bool:
    """Quick boolean predicate: returns True if content contains no detected injection."""
    return scan_prompt_injection(content).is_safe


# ==============================================================================
# 2. Secret Scrubbing Engine (P7-3, N7, N8)
# ==============================================================================


class SecretType(str, Enum):
    """Categorized secret and credential types."""

    PRIVATE_KEY = "private_key"
    API_KEY = "api_key"
    AWS_CREDENTIAL = "aws_credential"
    GITHUB_TOKEN = "github_token"
    JWT_TOKEN = "jwt_token"
    DB_CREDENTIAL = "db_credential"
    BEARER_TOKEN = "bearer_token"
    PASSWORD_ASSIGNMENT = "password_assignment"
    GENERIC_SECRET = "generic_secret"


class SecretMatch(BaseModel):
    """Metadata describing a detected and scrubbed confidential secret."""

    secret_type: SecretType = Field(
        ..., description="Categorical secret classification"
    )
    rule_name: str = Field(..., description="Name of the triggered detection rule")
    masked_preview: str = Field(
        ..., description="Redacted preview safe for logs and audits"
    )
    start_char: int = Field(..., ge=0, description="Start index in original text")
    end_char: int = Field(..., ge=0, description="End index in original text")


class SecretScrubResult(BaseModel):
    """Outcome of secret scrubbing operation."""

    sanitized_text: str = Field(
        ...,
        description="Text with confidential credentials replaced by redaction tokens",
    )
    secrets_detected: int = Field(
        ..., ge=0, description="Count of secrets detected and scrubbed"
    )
    matches: list[SecretMatch] = Field(
        default_factory=list, description="List of detected secret matches"
    )
    has_secrets: bool = Field(
        ..., description="True if one or more confidential secrets were scrubbed"
    )


def mask_secret(secret_str: str) -> str:
    """Mask secret value for safe logging (e.g. 'sk-12...abcd')."""
    s = secret_str.strip()
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]}"


# Pattern definition: (rule_name, secret_type, regex_pattern, replacement_token, has_capture_groups)
# If has_capture_groups is True, regex has (prefix, sensitive_value, suffix) and only sensitive_value is replaced.
SECRET_RULES: list[tuple[str, SecretType, re.Pattern[str], str, bool]] = [
    # 1. Private Cryptographic Keys (RSA, DSA, EC, OPENSSH, PGP)
    (
        "private_key_block",
        SecretType.PRIVATE_KEY,
        re.compile(
            r"-----BEGIN (?:[A-Z0-9_\- ]+)?PRIVATE KEY[^-]*-----[\s\S]*?-----END (?:[A-Z0-9_\- ]+)?PRIVATE KEY[^-]*-----",
            re.IGNORECASE,
        ),
        "[REDACTED_SECRET:private_key]",
        False,
    ),
    # 2. Anthropic API Keys (sk-ant-...)
    (
        "anthropic_api_key",
        SecretType.API_KEY,
        re.compile(r"\b(?:sk-ant-[A-Za-z0-9_-]{20,})\b"),
        "[REDACTED_SECRET:anthropic_api_key]",
        False,
    ),
    # 3. OpenAI API Keys (legacy & project keys, excluding Anthropic)
    (
        "openai_api_key",
        SecretType.API_KEY,
        re.compile(r"\b(?:sk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{20,})\b"),
        "[REDACTED_SECRET:openai_api_key]",
        False,
    ),
    # 4. Google API Keys (AIza...)
    (
        "google_api_key",
        SecretType.API_KEY,
        re.compile(r"\b(?:AIza[0-9A-Za-z-_]{30,40})\b"),
        "[REDACTED_SECRET:google_api_key]",
        False,
    ),
    # 5. GitHub Personal Access & Fine-Grained Tokens
    (
        "github_pat",
        SecretType.GITHUB_TOKEN,
        re.compile(r"\b(?:ghp_[0-9a-zA-Z]{36}|github_pat_[0-9a-zA-Z_]{22,})\b"),
        "[REDACTED_SECRET:github_token]",
        False,
    ),
    # 6. AWS Access Key IDs
    (
        "aws_access_key_id",
        SecretType.AWS_CREDENTIAL,
        re.compile(r"\b(?:AKIA[0-9A-Z]{16})\b"),
        "[REDACTED_SECRET:aws_access_key_id]",
        False,
    ),
    # 7. JWT Tokens (three dot-separated base64url segments)
    (
        "jwt_token",
        SecretType.JWT_TOKEN,
        re.compile(
            r"\b(?:eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})\b"
        ),
        "[REDACTED_SECRET:jwt_token]",
        False,
    ),
    # 8. Database Connection URLs with embedded passwords
    (
        "database_url_password",
        SecretType.DB_CREDENTIAL,
        re.compile(
            r"\b((?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis):\/\/[^:\s@]+:)([^@\s]+)(@)",
            re.IGNORECASE,
        ),
        "[REDACTED_SECRET:db_password]",
        True,
    ),
    # 9. Generic Bearer Tokens
    (
        "bearer_token",
        SecretType.BEARER_TOKEN,
        re.compile(r"(?i)\b(Bearer\s+)([A-Za-z0-9\-_.~+/=]{24,})\b"),
        "[REDACTED_SECRET:bearer_token]",
        True,
    ),
    # 10. Explicit Secret & Password Assignments (e.g. api_key="...", password = '...')
    (
        "explicit_secret_assignment",
        SecretType.PASSWORD_ASSIGNMENT,
        re.compile(
            r'(?i)\b((?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password)\s*[:=]\s*["\']?)([A-Za-z0-9_\-!@#$%^&*+=/]{8,})(["\']?)',
        ),
        "[REDACTED_SECRET:credential]",
        True,
    ),
]


def scrub_secrets(content: str) -> SecretScrubResult:
    """Detect and scrub credentials, API keys, private keys, and passwords before chunking (N7, N8).

    Guarantees that no raw confidential secrets are indexed into vector stores,
    written to document chunk databases, or rendered in LLM prompt citations.

    Args:
        content: The text content to inspect and scrub.

    Returns:
        SecretScrubResult containing the sanitized text and detailed match metadata.
    """
    if not content:
        return SecretScrubResult(
            sanitized_text="",
            secrets_detected=0,
            matches=[],
            has_secrets=False,
        )

    current_text = content
    all_matches: list[SecretMatch] = []

    for rule_name, secret_type, regex, replacement, has_groups in SECRET_RULES:
        if has_groups:
            # Multi-part substitution (preserves prefix and suffix)
            def _sub_grouped(
                m: re.Match[str],
                r_name: str = rule_name,
                s_type: SecretType = secret_type,
                repl: str = replacement,
            ) -> str:
                prefix = m.group(1)
                secret_val = m.group(2)
                suffix = m.group(3) if len(m.groups()) >= 3 else ""
                all_matches.append(
                    SecretMatch(
                        secret_type=s_type,
                        rule_name=r_name,
                        masked_preview=mask_secret(secret_val),
                        start_char=m.start(2),
                        end_char=m.end(2),
                    )
                )
                return f"{prefix}{repl}{suffix}"

            current_text = regex.sub(_sub_grouped, current_text)
        else:
            # Whole token substitution
            def _sub_whole(
                m: re.Match[str],
                r_name: str = rule_name,
                s_type: SecretType = secret_type,
                repl: str = replacement,
            ) -> str:
                secret_val = m.group(0)
                all_matches.append(
                    SecretMatch(
                        secret_type=s_type,
                        rule_name=r_name,
                        masked_preview=mask_secret(secret_val),
                        start_char=m.start(),
                        end_char=m.end(),
                    )
                )
                return repl

            current_text = regex.sub(_sub_whole, current_text)

    has_secrets = len(all_matches) > 0
    if has_secrets:
        logger.info(
            "Scrubbed %d confidential secret(s) from document content before chunking. Types: %s",
            len(all_matches),
            list({m.secret_type.value for m in all_matches}),
        )

    return SecretScrubResult(
        sanitized_text=current_text,
        secrets_detected=len(all_matches),
        matches=all_matches,
        has_secrets=has_secrets,
    )


# ==============================================================================
# 3. Upload Content Validation Engine (P7-3, N7)
# ==============================================================================


class UploadValidationError(ValueError):
    """Raised when an uploaded document fails format, size, or integrity validation (N7)."""

    def __init__(self, message: str, code: str = "INVALID_UPLOAD") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_upload_content(
    filename: str,
    content: bytes,
    max_size_bytes: int | None = None,
) -> None:
    """Validate uploaded document format, size cap, and content integrity before ingestion (N7).

    Enforces:
    1. Extension allowlist: strictly .md, .txt, .pdf.
    2. Non-empty payload: rejected if 0 bytes.
    3. Size cap: rejected if larger than MAX_UPLOAD_MB (default 10 MB).
    4. Text integrity: rejects binary files / null bytes masquerading as .md or .txt.
    5. PDF integrity: verifies %PDF- header magic bytes for .pdf uploads.

    Args:
        filename: Name of the uploaded file.
        content: Raw file bytes.
        max_size_bytes: Optional size limit override in bytes (defaults to settings.MAX_UPLOAD_MB).

    Raises:
        UploadValidationError: If any validation rule fails.
    """
    settings = get_settings()
    resolved_max_bytes = (
        max_size_bytes
        if max_size_bytes is not None
        else settings.MAX_UPLOAD_MB * 1024 * 1024
    )

    # 1. Validate file extension allowlist
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            f"Unsupported file format '{ext}'. Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))} (N7).",
            code="UNSUPPORTED_EXTENSION",
        )

    # 2. Validate payload is non-empty
    if not content or len(content) == 0:
        raise UploadValidationError(
            "Uploaded file payload is empty (0 bytes).",
            code="EMPTY_PAYLOAD",
        )

    # 3. Validate file size cap
    if len(content) > resolved_max_bytes:
        limit_mb = resolved_max_bytes / (1024 * 1024)
        limit_str = (
            f"{int(limit_mb)} MB" if limit_mb == int(limit_mb) else f"{limit_mb:.1f} MB"
        )
        raise UploadValidationError(
            f"File size ({len(content)} bytes) exceeds the maximum allowed limit of {limit_str} ({resolved_max_bytes} bytes) (N7).",
            code="FILE_TOO_LARGE",
        )

    # 4. Text file integrity: prohibit null bytes (binary injection/corruption)
    if ext in {".md", ".txt"} and b"\x00" in content:
        raise UploadValidationError(
            f"Invalid text content: '{filename}' contains null bytes (binary or corrupt payload).",
            code="BINARY_PAYLOAD_IN_TEXT",
        )

    # 5. PDF header integrity check
    if ext == ".pdf":
        header_sample = content[:1024]
        if b"%PDF-" not in header_sample:
            raise UploadValidationError(
                f"Invalid PDF: '{filename}' is missing the canonical '%PDF-' header signature.",
                code="INVALID_PDF_HEADER",
            )
