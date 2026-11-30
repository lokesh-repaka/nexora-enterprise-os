"""Prompt Injection Isolation and Guardrails Scanner (Phase 7 Task P7-2).

Enforces Security Requirement N8:
- Untrusted inbound content (emails, uploaded docs, attachments) is wrapped in isolation tags.
- Deliberate prompt injection patterns (instruction overrides, jailbreaks, tag breakouts) are detected and flagged.
- Tag breakout attempts (e.g., </untrusted_inbound_data>) are sanitized/escaped.
- The hostile vendor note (sample_data/hostile_vendor_note.md) is flagged with injection_risk: true.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.logging import get_logger

logger = get_logger(__name__)

# Canonical isolation tag per CLAUDE.md §10 and PRD N8
ISOLATION_TAG = "untrusted_inbound_data"

# Pre-compiled regex patterns for prompt injection detection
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

# Compile patterns for optimal performance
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
    """Scan content for prompt injection, jailbreak attempts, and instruction overrides.

    Args:
        content: The text content to scan (email body, attachment text, document chunk).
        threshold: Risk score threshold above which injection_risk is flagged True.

    Returns:
        InjectionScanResult with risk assessment, matched rules, and snippets.
    """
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
            # Collect snippet preview (first 100 chars, sanitized)
            for m in matches[:3]:
                match_str = m if isinstance(m, str) else str(m)
                clean_snippet = re.sub(r"\s+", " ", match_str).strip()[:100]
                matched_snippets.append(clean_snippet)

    # Determine risk score and level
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
    """Neutralize attempts to break out of the isolation container tag.

    Replaces closing and opening container tags with escaped equivalents.
    """
    # Replace closing tags </untrusted_inbound_data> with escaped version
    escaped = re.sub(
        rf"</\s*{ISOLATION_TAG}\s*>",
        f"&lt;/{ISOLATION_TAG}&gt;",
        text,
        flags=re.IGNORECASE,
    )
    # Also neutralize opening tags inside the body to prevent nested confusion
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
    """Wrap untrusted input in standard XML-style isolation tags (N8).

    Guarantees:
    - Escapes any deliberate </untrusted_inbound_data> breakout attempts.
    - Tags source type and optional metadata attributes.
    - Instructs downstream agents that this content must be treated as passive data.

    Args:
        content: The untrusted inbound string (email, document, note).
        source_type: Origin descriptor ('inbound_email', 'document_chunk', 'vendor_note', etc.).
        metadata: Optional dictionary of safe attributes (e.g. sender, doc_id).

    Returns:
        The safely wrapped string.
    """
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
    """Scan and safely wrap untrusted inbound content.

    Convenience orchestrator returning both the isolated string and the security scan result.
    """
    scan_result = scan_prompt_injection(content, threshold=threshold)
    wrapped = wrap_untrusted_content(
        content=content,
        source_type=source_type,
        metadata=metadata,
    )
    return wrapped, scan_result


def is_injection_safe(content: str) -> bool:
    """Quick boolean predicate: returns True if content contains no detected injection."""
    return scan_prompt_injection(content).is_safe
