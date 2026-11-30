"""Corporate organization facts loader and structured domain schemas (F18).

Parses sample_data/org_facts.json into strongly typed Pydantic models and provides
query helpers, semantic memory chunk extraction, and context assembly for agent grounding.
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from memory.schemas import SemanticMemoryRecord

# Default path to organization facts collateral
DEFAULT_ORG_FACTS_PATH = (
    Path(__file__).resolve().parent.parent / "sample_data" / "org_facts.json"
)


class CompanyFacts(BaseModel):
    """Firmographic identity and core details of TechOps Corp."""

    name: str = "TechOps Corp"
    domain: str = "techopscorp.com"
    tagline: str
    founded_year: int
    headquarters: str
    operating_status: str


class LeadershipFacts(BaseModel):
    """Executive leadership roster for escalations and briefings."""

    ceo: str
    cto: str
    head_of_security: str


class ProductFacts(BaseModel):
    """Product catalog offering specification."""

    name: str
    code: str
    description: str
    features: list[str] = Field(default_factory=list)


class Soc2ComplianceFacts(BaseModel):
    """SOC-2 Type II audit certification details."""

    certified: bool
    audit_period: str
    auditor: str
    scope: str


class DataProtectionFacts(BaseModel):
    """Enterprise data security, encryption, and privacy controls."""

    encryption_in_transit: str
    encryption_at_rest: str
    pii_masking: str
    data_residency: str


class IdentityAndAccessFacts(BaseModel):
    """SSO, Okta SCIM 2.0, and 4-tier RBAC architecture."""

    sso: str
    scim: str
    rbac: list[str] = Field(default_factory=list)


class ComplianceAndSecurityFacts(BaseModel):
    """Security, compliance, and identity configuration container."""

    soc2_type_2: Soc2ComplianceFacts
    data_protection: DataProtectionFacts
    identity_and_access: IdentityAndAccessFacts


class PricingTierFacts(BaseModel):
    """Commercial pricing tier rate card and SLA guarantees."""

    id: str
    name: str
    min_annual_commitment: float
    max_seats: int | str
    sla: str
    features: list[str] = Field(default_factory=list)


class PricingAndCommercialsFacts(BaseModel):
    """Commercial rate card across all market segments."""

    currency: str = "USD"
    tiers: list[PricingTierFacts] = Field(default_factory=list)


class GovernanceRulesFacts(BaseModel):
    """Platform operational rules, rate limits, and deterministic HITL gates."""

    hitl_deal_threshold: float = 25000.00
    hitl_expiry_hours: int = 48
    min_confidence_threshold: float = 0.90
    followup_silence_days: int = 3
    rate_limit_per_minute: int = 60
    max_upload_mb: int = 10


class OrgFacts(BaseModel):
    """Root container representing authoritative enterprise facts for TechOps Corp."""

    company: CompanyFacts
    leadership: LeadershipFacts
    products: list[ProductFacts] = Field(default_factory=list)
    compliance_and_security: ComplianceAndSecurityFacts
    pricing_and_commercials: PricingAndCommercialsFacts
    governance_rules: GovernanceRulesFacts

    def get_product(self, code: str) -> ProductFacts | None:
        """Find a product by its code or name (case-insensitive)."""
        target = code.strip().upper()
        for prod in self.products:
            if prod.code.upper() == target or prod.name.upper() == target:
                return prod
        return None

    def get_pricing_tier(self, tier_id: str) -> PricingTierFacts | None:
        """Find a pricing tier by tier ID or name (case-insensitive)."""
        target = tier_id.strip().lower()
        for tier in self.pricing_and_commercials.tiers:
            if tier.id.lower() == target or tier.name.lower() == target:
                return tier
        return None

    def to_semantic_records(self) -> list[SemanticMemoryRecord]:
        """Transform corporate facts into semantic memory records with citation tokens."""
        records: list[SemanticMemoryRecord] = []

        # 1. Company profile chunk
        records.append(
            SemanticMemoryRecord(
                doc_id="org_facts_company",
                section="overview",
                content=(
                    f"{self.company.name} ({self.company.domain}): {self.company.tagline}. "
                    f"Headquarters: {self.company.headquarters}, Founded: {self.company.founded_year}. "
                    f"Leadership: CEO {self.leadership.ceo}, CTO {self.leadership.cto}, "
                    f"Head of Security {self.leadership.head_of_security}."
                ),
                score=1.0,
                metadata={"category": "company", "domain": self.company.domain},
            )
        )

        # 2. Products chunk
        prod_descriptions = []
        for p in self.products:
            feat_list = "; ".join(p.features[:3])
            prod_descriptions.append(
                f"{p.name} ({p.code}): {p.description} Features: {feat_list}"
            )

        records.append(
            SemanticMemoryRecord(
                doc_id="org_facts_products",
                section="catalog",
                content="\n\n".join(prod_descriptions),
                score=1.0,
                metadata={"category": "products", "count": len(self.products)},
            )
        )

        # 3. Compliance and Security chunk
        comp = self.compliance_and_security
        records.append(
            SemanticMemoryRecord(
                doc_id="org_facts_compliance",
                section="security_controls",
                content=(
                    f"SOC-2 Type II Certified: {comp.soc2_type_2.certified} ({comp.soc2_type_2.auditor}). "
                    f"Scope: {comp.soc2_type_2.scope}. Encryption in transit: {comp.data_protection.encryption_in_transit}. "
                    f"Encryption at rest: {comp.data_protection.encryption_at_rest}. "
                    f"Identity & Access: SSO {comp.identity_and_access.sso}, SCIM {comp.identity_and_access.scim}. "
                    f"RBAC Roles: {', '.join(comp.identity_and_access.rbac)}."
                ),
                score=1.0,
                metadata={"category": "compliance", "soc2": comp.soc2_type_2.certified},
            )
        )

        # 4. Commercial Pricing chunk
        tier_summaries = []
        for t in self.pricing_and_commercials.tiers:
            tier_summaries.append(
                f"{t.name}: min ${t.min_annual_commitment:,.2f} commitment, seats: {t.max_seats}, SLA: {t.sla}."
            )

        records.append(
            SemanticMemoryRecord(
                doc_id="org_facts_pricing",
                section="rate_card",
                content=f"Currency: {self.pricing_and_commercials.currency}. "
                + " | ".join(tier_summaries),
                score=1.0,
                metadata={
                    "category": "pricing",
                    "tiers_count": len(self.pricing_and_commercials.tiers),
                },
            )
        )

        return records

    def as_context_string(self) -> str:
        """Render a concise markdown context block for LLM prompt grounding."""
        return (
            f"### Organization Context: {self.company.name}\n"
            f"- **Domain**: {self.company.domain}\n"
            f"- **Tagline**: {self.company.tagline}\n"
            f"- **Headquarters**: {self.company.headquarters}\n"
            f"- **SOC-2 Type II**: Certified ({self.compliance_and_security.soc2_type_2.scope})\n"
            f"- **Identity**: {self.compliance_and_security.identity_and_access.scim}\n"
        )


class OrgFactsLoader:
    """Loader reading, caching, and serving validated OrgFacts."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_ORG_FACTS_PATH
        self._cached: OrgFacts | None = None

    def load(self, force_reload: bool = False) -> OrgFacts:
        """Load and parse organization facts JSON file."""
        if self._cached is not None and not force_reload:
            return self._cached

        if not self.path.exists():
            raise FileNotFoundError(
                f"Organization facts file not found at: {self.path}"
            )

        raw_data = json.loads(self.path.read_text(encoding="utf-8"))
        self._cached = OrgFacts.model_validate(raw_data)
        return self._cached

    def get_product(self, code: str) -> ProductFacts | None:
        """Find product by code using cached facts."""
        facts = self.load()
        return facts.get_product(code)

    def get_pricing_tier(self, tier_id: str) -> PricingTierFacts | None:
        """Find pricing tier by ID using cached facts."""
        facts = self.load()
        return facts.get_pricing_tier(tier_id)


@lru_cache(maxsize=1)
def load_org_facts(path: str | Path | None = None) -> OrgFacts:
    """Convenience function loading and caching OrgFacts singleton."""
    loader = OrgFactsLoader(path=path)
    return loader.load()
