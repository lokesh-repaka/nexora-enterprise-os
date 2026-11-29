"""Deterministic Named Entity Extractor for Agentic RAG (Phase 5 Task P5-3).

Extracts domain entities (products, pricing tiers, compliance frameworks, SLAs,
monetary amounts, cloud infrastructure) from semantic text chunks.
Runs 100% offline with zero external network or LLM dependencies.
"""

import re
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class ExtractedEntities:
    """Structured container of extracted domain entities."""

    products: list[str] = field(default_factory=list)
    pricing_tiers: list[str] = field(default_factory=list)
    compliance: list[str] = field(default_factory=list)
    slas: list[str] = field(default_factory=list)
    monetary: list[str] = field(default_factory=list)
    infrastructure: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, list[str]]:
        """Serialize entities to a dictionary suitable for JSON storage."""
        return {
            "products": self.products,
            "pricing_tiers": self.pricing_tiers,
            "compliance": self.compliance,
            "slas": self.slas,
            "monetary": self.monetary,
            "infrastructure": self.infrastructure,
        }

    def all_entities(self) -> list[str]:
        """Return a deduplicated flat list of all extracted entity names."""
        seen: set[str] = set()
        result: list[str] = []
        for cat in (
            self.products,
            self.pricing_tiers,
            self.compliance,
            self.slas,
            self.monetary,
            self.infrastructure,
        ):
            for item in cat:
                if item not in seen:
                    seen.add(item)
                    result.append(item)
        return result


class EntityExtractor:
    """Configurable domain entity extractor for internal enterprise knowledge chunks."""

    # Canonical products and components
    PRODUCT_PATTERNS: ClassVar[list[tuple[str, re.Pattern[str]]]] = [
        (
            "Autonomous Operations Agent",
            re.compile(r"\bAutonomous\s+Operations\s+Agent\b", re.IGNORECASE),
        ),
        (
            "Agentic DevOps Platform",
            re.compile(r"\bAgentic\s+DevOps\s+Platform\b", re.IGNORECASE),
        ),
        ("Salesforce", re.compile(r"\bSalesforce\b", re.IGNORECASE)),
        ("HubSpot", re.compile(r"\bHubSpot\b", re.IGNORECASE)),
        ("Tavily", re.compile(r"\bTavily\b", re.IGNORECASE)),
        ("Okta SCIM", re.compile(r"\bOkta\s+SCIM(?:\s+2\.0)?\b", re.IGNORECASE)),
        ("Google Calendar", re.compile(r"\bGoogle\s+Calendar\b", re.IGNORECASE)),
        ("Microsoft 365", re.compile(r"\bMicrosoft\s+365\b", re.IGNORECASE)),
        ("Slack", re.compile(r"\bSlack\b", re.IGNORECASE)),
        ("Ping Identity", re.compile(r"\bPing\s+Identity\b", re.IGNORECASE)),
        (
            "Microsoft Entra ID",
            re.compile(r"\bMicrosoft\s+Entra(?:\s+ID)?\b", re.IGNORECASE),
        ),
        ("LangGraph", re.compile(r"\bLangGraph\b", re.IGNORECASE)),
        ("Terraform", re.compile(r"\bTerraform\b", re.IGNORECASE)),
    ]

    # Pricing and tier designations
    TIER_PATTERNS: ClassVar[list[tuple[str, re.Pattern[str]]]] = [
        ("Tier 1 Starter", re.compile(r"\bTier\s+1(?:\s+Starter)?\b", re.IGNORECASE)),
        (
            "Tier 2 MidMarket",
            re.compile(r"\bTier\s+2(?:\s+Mid-?Market)?\b", re.IGNORECASE),
        ),
        (
            "Tier 3 Enterprise",
            re.compile(r"\bTier\s+3(?:\s+Enterprise)?\b", re.IGNORECASE),
        ),
        ("Starter", re.compile(r"\bStarter\s+tier\b", re.IGNORECASE)),
        ("Mid-Market", re.compile(r"\bMid-Market\s+tier\b", re.IGNORECASE)),
        ("Enterprise", re.compile(r"\bEnterprise\s+tier\b", re.IGNORECASE)),
        (
            "ACV",
            re.compile(
                r"\b(?:Base\s+)?Annual\s+Contract\s+Value\s+\(ACV\)\b|\bACV\b",
                re.IGNORECASE,
            ),
        ),
    ]

    # Compliance, certifications, and security frameworks
    COMPLIANCE_PATTERNS: ClassVar[list[tuple[str, re.Pattern[str]]]] = [
        ("SOC-2 Type II", re.compile(r"\bSOC-?2\s+Type\s+II\b", re.IGNORECASE)),
        ("SOC-2", re.compile(r"\bSOC-?2\b", re.IGNORECASE)),
        ("AICPA", re.compile(r"\bAICPA\b", re.IGNORECASE)),
        (
            "MFA",
            re.compile(
                r"\bMulti-factor\s+authentication\s+\(MFA\)\b|\bMFA\b", re.IGNORECASE
            ),
        ),
        (
            "FIDO2/WebAuthn",
            re.compile(r"\bFIDO2(?:/WebAuthn)?\b|\bWebAuthn\b", re.IGNORECASE),
        ),
        ("AES-256", re.compile(r"\bAES-?256\b", re.IGNORECASE)),
        ("TLS 1.3", re.compile(r"\bTLS\s+1\.3\b", re.IGNORECASE)),
        ("SCIM 2.0", re.compile(r"\bSCIM(?:\s+2\.0)?\b", re.IGNORECASE)),
        ("SAML 2.0", re.compile(r"\bSAML(?:\s+2\.0)?\b", re.IGNORECASE)),
        ("OIDC", re.compile(r"\bOIDC\b|\bOpenID\s+Connect\b", re.IGNORECASE)),
        ("SSO", re.compile(r"\bSSO\b|\bsingle\s+sign-on\b", re.IGNORECASE)),
        ("BAA", re.compile(r"\bBAA\b", re.IGNORECASE)),
        ("DPA", re.compile(r"\bDPA\b", re.IGNORECASE)),
        (
            "RBAC",
            re.compile(r"\bRBAC\b|\brole-based\s+access\s+control\b", re.IGNORECASE),
        ),
    ]

    # SLAs, response times, and operational commitments
    SLA_PATTERNS: ClassVar[list[tuple[str, re.Pattern[str]]]] = [
        ("99.9% uptime", re.compile(r"\b99\.9%\s+uptime(?:\s+SLA)?\b", re.IGNORECASE)),
        ("24-hour SLA", re.compile(r"\b24-hour\s+SLA\b", re.IGNORECASE)),
        ("4-hour SLA", re.compile(r"\b4-hour\s+SLA\b", re.IGNORECASE)),
        (
            "1-hour critical response",
            re.compile(
                r"\b1-hour\s+critical\s+response(?:\s+guarantee)?\b", re.IGNORECASE
            ),
        ),
        (
            "100 workflow executions",
            re.compile(r"\b100\s+workflow\s+executions\b", re.IGNORECASE),
        ),
        (
            "1,000 workflow executions",
            re.compile(r"\b1[,.]?000\s+workflow\s+executions\b", re.IGNORECASE),
        ),
        (
            "Unlimited workflow executions",
            re.compile(
                r"\bunlimited(?:\s+autonomous)?\s+workflow\s+executions\b",
                re.IGNORECASE,
            ),
        ),
    ]

    # Cloud infrastructure & deployment
    INFRASTRUCTURE_PATTERNS: ClassVar[list[tuple[str, re.Pattern[str]]]] = [
        ("AWS", re.compile(r"\bAWS\b", re.IGNORECASE)),
        ("Azure", re.compile(r"\bAzure\b", re.IGNORECASE)),
        ("GCP", re.compile(r"\bGCP\b", re.IGNORECASE)),
        ("VPC", re.compile(r"\bVPC(?:s)?\b", re.IGNORECASE)),
        ("Single-Tenant", re.compile(r"\bsingle-tenant\b", re.IGNORECASE)),
        ("Multi-Tenant", re.compile(r"\bmulti-tenant\b", re.IGNORECASE)),
        ("CI/CD", re.compile(r"\bCI/CD\b", re.IGNORECASE)),
    ]

    # Generic patterns
    MONETARY_REGEX: ClassVar[re.Pattern[str]] = re.compile(
        r"\$\d{1,3}(?:,\d{3})*(?:\.\d{2})?"
    )
    PERCENTAGE_REGEX: ClassVar[re.Pattern[str]] = re.compile(r"\b\d+(?:\.\d+)?%")

    def __init__(self, custom_keywords: dict[str, list[str]] | None = None) -> None:
        """Initialize extractor with optional custom keywords."""
        self.custom_keywords = custom_keywords or {}

    def extract(self, text: str) -> ExtractedEntities:
        """Extract structured domain entities from chunk text."""
        if not text:
            return ExtractedEntities()

        def _match_patterns(patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
            found: list[str] = []
            for canonical_name, pattern in patterns:
                if pattern.search(text) and canonical_name not in found:
                    found.append(canonical_name)
            return found

        products = _match_patterns(self.PRODUCT_PATTERNS)
        pricing_tiers = _match_patterns(self.TIER_PATTERNS)
        compliance = _match_patterns(self.COMPLIANCE_PATTERNS)
        slas = _match_patterns(self.SLA_PATTERNS)
        infrastructure = _match_patterns(self.INFRASTRUCTURE_PATTERNS)

        # Extract monetary values via regex
        monetary_raw = self.MONETARY_REGEX.findall(text)
        monetary: list[str] = []
        for m in monetary_raw:
            if m not in monetary:
                monetary.append(m)

        # Append custom keywords if provided
        for cat_name, kw_list in self.custom_keywords.items():
            for kw in kw_list:
                if re.search(r"\b" + re.escape(kw) + r"\b", text, re.IGNORECASE):
                    if cat_name == "products" and kw not in products:
                        products.append(kw)
                    elif cat_name == "compliance" and kw not in compliance:
                        compliance.append(kw)
                    elif cat_name == "infrastructure" and kw not in infrastructure:
                        infrastructure.append(kw)

        return ExtractedEntities(
            products=products,
            pricing_tiers=pricing_tiers,
            compliance=compliance,
            slas=slas,
            monetary=monetary,
            infrastructure=infrastructure,
        )

    def extract_entities(self, text: str) -> dict[str, Any]:
        """Convenience method returning a JSON-serializable dictionary."""
        extracted = self.extract(text)
        data = extracted.to_dict()
        data["all_entities"] = extracted.all_entities()
        return data


# Default singleton instance for easy import
default_entity_extractor = EntityExtractor()
