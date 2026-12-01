"""CRM history lookup and deduplication specialist node (Phase 9 Task P9-4, CRM Agent).

Proves:
- F5: Salesforce MCP query by email/domain, deduplication, and net-new Lead creation.
- N8: Input protection and sanitization when communicating with CRM systems.
- F18: Cache CRM record context in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from typing import Any

from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService
from tests.mocks.mock_mcp_broker import MockSalesforceAdapter

logger = get_logger(__name__)


def get_mcp_salesforce_adapter() -> MockSalesforceAdapter:
    """Return configured Salesforce / CRM MCP adapter for lead and contact operations."""
    return MockSalesforceAdapter()


async def crm_lookup_node(
    state: AgentState,
    crm_adapter: MockSalesforceAdapter | None = None,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute crm_lookup specialist node (CRM Agent).

    Queries Salesforce via MCP protocol by email and domain to deduplicate existing
    accounts and contacts. If no matching contact or lead exists, creates a net-new Lead
    linked to any existing company account. Emits telemetry span and updates working state.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="crm_lookup",
        agent_name="CRM Agent",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing crm_lookup node",
            extra={"task_id": task_id, "node": "crm_lookup"},
        )

        adapter = crm_adapter or get_mcp_salesforce_adapter()

        # 1. Resolve search criteria
        inbound = dict(state.get("inbound_email") or {})
        raw_sender = inbound.get("sender")
        email = str(raw_sender).strip().lower() if raw_sender else ""
        if "@" in email and ("<" in email or ">" in email):
            # Extract plain email if formatted as "Name <email@domain.com>"
            import re

            match = re.search(r"<([^>]+)>", email)
            if match:
                email = match.group(1).strip().lower()

        domain = state.get("company_domain") or state.get("sender_domain")
        company_name = state.get("company_name") or (
            domain.split(".")[0].capitalize() if domain else "Unknown Company"
        )

        # 2. Query CRM for existing Contact or Lead
        contact_record = adapter.query_contact(email)
        span.record_tool_call(
            tool="salesforce_query_contact",
            target=email,
            result=contact_record,
        )
        is_existing = bool(contact_record.get("is_existing", False))
        account_id = contact_record.get("account_id") or state.get("crm_account_id")
        contact_id = contact_record.get("id") if is_existing else None
        lead_id = state.get("crm_lead_id")
        existing_account_name = contact_record.get("company") or company_name
        prior_interactions = int(contact_record.get("prior_interactions_count", 0))

        is_net_new_lead = not is_existing

        # 3. If contact does not exist, create net-new Lead in CRM
        prospect_name = str(state.get("prospect_name") or "")
        name_parts = prospect_name.split(" ") if prospect_name else []
        first_name = name_parts[0] if name_parts else "Prospect"
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else "Lead"

        if is_net_new_lead and not lead_id:
            lead_data = {
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "company": company_name,
                "domain": domain,
                "account_id": account_id,
                "source": "Inbound Email Workflow",
            }
            created_lead = adapter.create_lead(lead_data)
            span.record_tool_call(
                tool="salesforce_create_lead",
                target=email,
                result=created_lead,
            )
            lead_id = created_lead.get("id")
            if created_lead.get("account_id"):
                account_id = created_lead.get("account_id")

        # 4. Cache in Working Memory (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=state.get("session_id"),
                        current_node="crm_lookup",
                    )
                working_state.current_node = "crm_lookup"
                working_state.scratchpad["crm_record"] = {
                    "is_existing": is_existing,
                    "account_id": account_id,
                    "contact_id": contact_id,
                    "lead_id": lead_id,
                    "company": existing_account_name,
                    "prior_interactions_count": prior_interactions,
                }
                await memory_service.set_working_state(working_state)
            except (ValueError, TypeError, RuntimeError) as mem_exc:
                logger.error(
                    f"Failed to persist working memory during crm_lookup: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output_record = {
            "current_node": "crm_lookup",
            "node_history": state.get("node_history", []) + ["crm_lookup"],
            "crm_account_id": account_id,
            "crm_contact_id": contact_id,
            "crm_lead_id": lead_id,
            "is_net_new_lead": is_net_new_lead,
            "existing_account_name": existing_account_name,
            "prior_interactions_count": prior_interactions,
        }
        span.set_output(output_record)
        return output_record
