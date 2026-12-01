"""AgentState schema and specialist node structured output schemas (F1, F18, F19).

Defines the single authoritative state contract shared across all 12 LangGraph specialist nodes.
Guarantees:
1. Strict schema stability across all graph transitions.
2. Strongly-typed Pydantic output schemas for every specialist agent node.
3. Zero untyped free-form dictionary mutations.
"""

import operator
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, Field
from typing_extensions import NotRequired, TypedDict

# --- Specialist Node Structured Output Schemas ---


class BaseNodeOutput(BaseModel):
    """Base class for specialist node structured outputs providing state update mapping."""

    def to_state_update(self) -> dict[str, Any]:
        """Convert structured output into a partial AgentState update dictionary."""
        return self.model_dump(exclude_unset=False, exclude_none=False)


class IntakeClassifyOutput(BaseNodeOutput):
    """Structured output for intake_classify node (P9-2, Email Agent)."""

    intent: str = Field(
        default="INQUIRY",
        description="Classified message intent: INQUIRY, MEETING_REQUEST, COMPLAINT, SPAM, SECURITY",
    )
    sentiment: str = Field(
        default="NEUTRAL",
        description="Sender sentiment: POSITIVE, NEUTRAL, NEGATIVE, FRUSTRATED",
    )
    urgency: str = Field(
        default="MEDIUM",
        description="Detected urgency: LOW, MEDIUM, HIGH, P1_CRITICAL",
    )
    sender_name: str | None = Field(
        default=None, description="Extracted sender display name"
    )
    sender_role: str | None = Field(
        default=None, description="Extracted professional title/role"
    )
    sender_domain: str | None = Field(default=None, description="Sender company domain")
    is_spam: bool = Field(
        default=False, description="Flag indicating automated or malicious spam"
    )


class ResearchEnrichmentOutput(BaseNodeOutput):
    """Structured output for research_enrichment node (P9-3, Research Agent)."""

    company_name: str | None = Field(
        default=None, description="Normalized enterprise company name"
    )
    company_domain: str | None = Field(
        default=None, description="Company primary domain"
    )
    industry: str | None = Field(default=None, description="Industry sector")
    headcount: int | None = Field(
        default=None, description="Verified employee headcount"
    )
    headcount_range: str | None = Field(
        default=None, description="Headcount tier range (e.g. 500-1000)"
    )
    estimated_revenue: str | None = Field(
        default=None, description="Estimated ARR/Revenue band"
    )
    tech_stack: list[str] = Field(
        default_factory=list, description="Detected technology stack"
    )
    research_summary: str | None = Field(
        default=None, description="Synthesized external dossier summary"
    )


class CrmLookupOutput(BaseNodeOutput):
    """Structured output for crm_lookup node (P9-4, CRM Agent)."""

    crm_account_id: str | None = Field(
        default=None, description="Salesforce Account ID if existing"
    )
    crm_contact_id: str | None = Field(
        default=None, description="Salesforce Contact ID if existing"
    )
    crm_lead_id: str | None = Field(default=None, description="Salesforce Lead ID")
    is_net_new_lead: bool = Field(
        default=True, description="True if no prior CRM record exists"
    )
    existing_account_name: str | None = Field(
        default=None, description="Name of existing CRM account"
    )
    prior_interactions_count: int = Field(
        default=0, description="Count of historical CRM activities"
    )


class KnowledgeRetrievalOutput(BaseNodeOutput):
    """Structured output for knowledge_retrieval node (P9-5, Knowledge Agent)."""

    retrieval_query: str | None = Field(
        default=None, description="Optimized RAG query string"
    )
    citations: list[dict[str, Any]] = Field(
        default_factory=list, description="Ranked KnowledgeCitation objects"
    )
    retrieved_chunks: list[dict[str, Any]] = Field(
        default_factory=list, description="Raw chunk payloads with scores"
    )
    knowledge_gap: bool = Field(
        default=False,
        description="Flag set when top-k similarity is below threshold or retrieval is empty",
    )
    retrieval_confidence: float = Field(
        default=0.0, description="Highest similarity score in retrieval"
    )


class LeadQualificationOutput(BaseNodeOutput):
    """Structured output for lead_qualification node (P9-6, Supervisor)."""

    icp_score: float = Field(
        default=0.0, description="Deterministic ICP score in range [0, 100]"
    )
    icp_breakdown: dict[str, Any] = Field(
        default_factory=dict, description="Component scores (size, role, need, domain)"
    )
    lead_tier: str = Field(
        default="UNQUALIFIED",
        description="TIER_1_ENTERPRISE, TIER_2_MIDMARKET, TIER_3_SELFSERVE, UNQUALIFIED",
    )
    assigned_territory: str | None = Field(
        default=None, description="Routing territory"
    )
    assigned_ae_id: str | None = Field(
        default=None, description="Account Executive identifier"
    )
    assigned_ae_name: str | None = Field(
        default=None, description="Account Executive full name"
    )
    assigned_ae_email: str | None = Field(
        default=None, description="Account Executive email"
    )
    estimated_acv: Decimal | None = Field(
        default=None, description="Calculated annual contract value"
    )


class ResponseGeneratorOutput(BaseNodeOutput):
    """Structured output for response_generator node (P9-7, Email Agent)."""

    draft_subject: str = Field(
        default="", description="Generated outbound email subject line"
    )
    draft_response: str = Field(
        default="",
        description="Grounded response body with [DocID:Section] inline citations",
    )
    used_citations: list[str] = Field(
        default_factory=list, description="List of citation tokens present in draft"
    )
    response_confidence: float = Field(
        default=0.0, description="LLM grounding confidence score [0.0, 1.0]"
    )
    ungrounded_claims: list[str] = Field(
        default_factory=list, description="Claims rejected due to lack of citation"
    )


class PolicyEvalOutput(BaseNodeOutput):
    """Structured output for policy_eval node (P9-8, Supervisor)."""

    requires_hitl: bool = Field(
        default=False, description="True if immutable policy rules trigger human review"
    )
    hitl_reasons: list[str] = Field(
        default_factory=list, description="List of explicit trigger reasons"
    )
    hitl_status: str = Field(
        default="NONE", description="NONE, PENDING, APPROVED, REJECTED, AUTO_BYPASS"
    )
    hitl_queue_id: str | None = Field(
        default=None, description="Database ID of HITL queue entry"
    )


class DocumentGenerateOutput(BaseNodeOutput):
    """Structured output for document_generate node (P9-9, Document Agent)."""

    briefing_packet_url: str | None = Field(
        default=None, description="Object storage URL to briefing packet PDF"
    )
    briefing_packet_id: str | None = Field(
        default=None, description="Document metadata ID"
    )
    briefing_packet_metadata: dict[str, Any] | None = Field(
        default=None, description="Page count, generated timestamp, and hash"
    )


class DispatchSyncOutput(BaseNodeOutput):
    """Structured output for dispatch_sync node (P9-10, Email + Calendar + CRM Agents)."""

    email_sent: bool = Field(
        default=False, description="True if outbound email was dispatched"
    )
    email_dispatch_id: str | None = Field(default=None, description="Provider email ID")
    calendar_event_id: str | None = Field(
        default=None, description="Google Calendar event ID"
    )
    meeting_link: str | None = Field(
        default=None, description="Video conferencing link"
    )
    meeting_time: str | None = Field(
        default=None, description="ISO-8601 scheduled start time"
    )
    crm_synced: bool = Field(
        default=False, description="True if CRM lead, task, and activity synced"
    )
    followup_task_id: str | None = Field(
        default=None, description="CRM follow-up task ID"
    )


class FollowupScheduleOutput(BaseNodeOutput):
    """Structured output for followup_schedule node (P9-11, Follow-Up Agent)."""

    followup_scheduled: bool = Field(
        default=False, description="True if follow-up monitor queued"
    )
    followup_due_date: str | None = Field(
        default=None, description="Scheduled re-engagement date"
    )
    followup_silence_days: int = Field(
        default=3, description="Days of silence before re-triggering"
    )
    followup_status: str | None = Field(
        default=None, description="Active status of cadence"
    )


class AuditCloseOutput(BaseNodeOutput):
    """Structured output for audit_close node (P9-12, Supervisor)."""

    workflow_status: str = Field(
        default="COMPLETED",
        description="PENDING, RUNNING, HITL_REQUIRED, APPROVED, COMPLETED, FAILED, ARCHIVED_SPAM",
    )
    episodic_record_id: str | None = Field(
        default=None, description="Episodic memory record ID"
    )
    account_dossier_updated: bool = Field(
        default=False, description="True if long-term dossier updated"
    )
    audit_log_id: str | None = Field(default=None, description="Immutable audit log ID")
    completed_at: str | None = Field(
        default=None, description="ISO-8601 completion timestamp"
    )


# --- Canonical LangGraph AgentState TypedDict ---


class InboundEmailPayload(TypedDict):
    """Inbound raw email structure."""

    message_id: str
    sender: str
    recipient: str
    subject: str
    body: str
    sanitized_body: str
    injection_risk: NotRequired[bool]


def reduce_node_history(left: list[str], right: list[str]) -> list[str]:
    """Reducer that appends new nodes, handling both full list updates and delta updates."""
    if not left:
        return list(right)
    if not right:
        return list(left)
    if len(right) >= len(left) and right[: len(left)] == left:
        return list(right)
    return left + right


class AgentState(TypedDict):
    """Canonical LangGraph state graph dictionary shared across all 12 specialist nodes.

    Follows CLAUDE.md §18 rule 4: One AgentState shape. Never let individual nodes add store-specific keys.
    """

    # Identifiers & Execution Context
    task_id: str
    session_id: str
    workflow_session_id: NotRequired[str | None]
    workflow_status: str
    current_node: str | None
    node_history: Annotated[list[str], reduce_node_history]
    errors: Annotated[list[dict[str, Any]], operator.add]
    messages: Annotated[list[Any], operator.add]

    # Inbound email & parsing
    inbound_email: InboundEmailPayload
    intent: str | None
    sentiment: str | None
    urgency: str | None
    sender_name: str | None
    sender_role: str | None
    sender_domain: str | None
    is_spam: bool
    injection_risk: NotRequired[bool]

    # Research & Enrichment
    company_name: str | None
    company_domain: str | None
    industry: str | None
    headcount: int | None
    headcount_range: str | None
    estimated_revenue: str | None
    tech_stack: list[str]
    research_summary: str | None

    # CRM State
    crm_account_id: str | None
    crm_contact_id: str | None
    crm_lead_id: str | None
    is_net_new_lead: bool
    existing_account_name: str | None
    prior_interactions_count: int

    # Knowledge & RAG
    retrieval_query: str | None
    citations: list[dict[str, Any]]
    retrieved_chunks: list[dict[str, Any]]
    knowledge_gap: bool
    retrieval_confidence: float

    # Lead Qualification
    icp_score: float
    icp_breakdown: dict[str, Any]
    lead_tier: str
    assigned_territory: str | None
    assigned_ae_id: str | None
    assigned_ae_name: str | None
    assigned_ae_email: str | None
    estimated_acv: Decimal | None

    # Response Generation
    draft_subject: str | None
    draft_response: str | None
    used_citations: list[str]
    response_confidence: float
    ungrounded_claims: list[str]

    # Policy & HITL Governance
    requires_hitl: bool
    hitl_reasons: list[str]
    hitl_status: str
    hitl_queue_id: str | None
    human_reviewer_id: str | None
    human_review_notes: str | None
    human_edited_draft: str | None

    # Document Generation
    briefing_packet_url: str | None
    briefing_packet_id: str | None
    briefing_packet_metadata: dict[str, Any] | None

    # Dispatch & Sync
    email_sent: bool
    email_dispatch_id: str | None
    calendar_event_id: str | None
    meeting_link: str | None
    meeting_time: str | None
    crm_synced: bool
    followup_task_id: str | None

    # Follow-up Schedule
    followup_scheduled: bool
    followup_due_date: str | None
    followup_silence_days: int
    followup_status: str | None

    # Audit & Close
    episodic_record_id: str | None
    account_dossier_updated: bool
    audit_log_id: str | None
    completed_at: str | None


def create_initial_agent_state(
    task_id: str,
    session_id: str,
    sender: str,
    recipient: str,
    subject: str,
    body: str,
    sanitized_body: str | None = None,
    workflow_session_id: str | None = None,
    injection_risk: bool = False,
) -> AgentState:
    """Create a pristine, canonically initialized AgentState instance with safe defaults."""
    # Derive sender domain
    domain: str | None = None
    if "@" in sender:
        domain = sender.split("@", 1)[1].lower().strip()

    clean_body = sanitized_body if sanitized_body is not None else body

    return {
        # Execution context
        "task_id": task_id,
        "session_id": session_id,
        "workflow_session_id": workflow_session_id,
        "workflow_status": "PENDING",
        "current_node": None,
        "node_history": [],
        "errors": [],
        "messages": [],
        # Inbound email
        "inbound_email": {
            "message_id": f"msg-{task_id}",
            "sender": sender,
            "recipient": recipient,
            "subject": subject,
            "body": body,
            "sanitized_body": clean_body,
        },
        "intent": None,
        "sentiment": None,
        "urgency": None,
        "sender_name": None,
        "sender_role": None,
        "sender_domain": domain,
        "is_spam": False,
        "injection_risk": injection_risk,
        # Research
        "company_name": None,
        "company_domain": domain,
        "industry": None,
        "headcount": None,
        "headcount_range": None,
        "estimated_revenue": None,
        "tech_stack": [],
        "research_summary": None,
        # CRM
        "crm_account_id": None,
        "crm_contact_id": None,
        "crm_lead_id": None,
        "is_net_new_lead": True,
        "existing_account_name": None,
        "prior_interactions_count": 0,
        # RAG
        "retrieval_query": None,
        "citations": [],
        "retrieved_chunks": [],
        "knowledge_gap": False,
        "retrieval_confidence": 0.0,
        # Qualification
        "icp_score": 0.0,
        "icp_breakdown": {},
        "lead_tier": "UNQUALIFIED",
        "assigned_territory": None,
        "assigned_ae_id": None,
        "assigned_ae_name": None,
        "assigned_ae_email": None,
        "estimated_acv": None,
        # Response
        "draft_subject": None,
        "draft_response": None,
        "used_citations": [],
        "response_confidence": 0.0,
        "ungrounded_claims": [],
        # Policy & HITL
        "requires_hitl": False,
        "hitl_reasons": [],
        "hitl_status": "NONE",
        "hitl_queue_id": None,
        "human_reviewer_id": None,
        "human_review_notes": None,
        "human_edited_draft": None,
        # Document
        "briefing_packet_url": None,
        "briefing_packet_id": None,
        "briefing_packet_metadata": None,
        # Dispatch
        "email_sent": False,
        "email_dispatch_id": None,
        "calendar_event_id": None,
        "meeting_link": None,
        "meeting_time": None,
        "crm_synced": False,
        "followup_task_id": None,
        # Follow-up
        "followup_scheduled": False,
        "followup_due_date": None,
        "followup_silence_days": 3,
        "followup_status": None,
        # Audit
        "episodic_record_id": None,
        "account_dossier_updated": False,
        "audit_log_id": None,
        "completed_at": None,
    }
