"""Lead qualification and territory routing specialist node (Phase 9 Task P9-6, Supervisor).

Proves:
- F8: Deterministic ICP lead qualification scoring S in [0, 100].
- F9: Categorical Tier classification and territory AE assignment routing.
- Zero LLM Math Invariant: All calculations run via agents/rules.py with Decimal precision.
- F18: Cache qualification dossier in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

import re
from decimal import Decimal
from typing import Any

from agents.rules import (
    LeadTier,
    Territory,
    calculate_icp_score,
    classify_lead_tier,
    resolve_territory_routing,
)
from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)

# Representative Account Executive directory for territory assignments
AE_DIRECTORY: dict[Territory, dict[str, str]] = {
    Territory.GLOBAL_STRATEGIC: {
        "ae_id": "ae_enterprise_001",
        "name": "Marcus Vance",
        "email": "marcus.vance@techopscorp.com",
    },
    Territory.US_WEST: {
        "ae_id": "ae_west_002",
        "name": "Elena Rostova",
        "email": "elena.rostova@techopscorp.com",
    },
    Territory.US_EAST: {
        "ae_id": "ae_east_003",
        "name": "Sarah Jenkins",
        "email": "sarah.jenkins@techopscorp.com",
    },
    Territory.EMEA: {
        "ae_id": "ae_emea_004",
        "name": "Alastair Finch",
        "email": "alastair.finch@techopscorp.com",
    },
    Territory.APAC: {
        "ae_id": "ae_apac_005",
        "name": "Kenji Sato",
        "email": "kenji.sato@techopscorp.com",
    },
    Territory.SELF_SERVE: {
        "ae_id": "ae_growth_006",
        "name": "Growth Automated Desk",
        "email": "inbound-growth@techopscorp.com",
    },
    Territory.UNASSIGNED: {
        "ae_id": "none",
        "name": "Unassigned",
        "email": "unassigned@techopscorp.com",
    },
}

# Standard annual contract value estimates by lead tier
TIER_ACV_ESTIMATES: dict[LeadTier, Decimal] = {
    LeadTier.TIER_1_ENTERPRISE: Decimal("60000.00"),
    LeadTier.TIER_2_MIDMARKET: Decimal("24000.00"),
    LeadTier.TIER_3_SELFSERVE: Decimal("4800.00"),
    LeadTier.UNQUALIFIED: Decimal("0.00"),
}


def _detect_region_hint(body: str) -> tuple[str | None, str | None]:
    """Inspect inbound text for geographic location hints (state, country)."""
    text_lower = body.lower()
    west_hints = [
        "california",
        "san francisco",
        "seattle",
        "washington",
        "oregon",
        "ca",
        "wa",
    ]
    for hint in west_hints:
        if re.search(r"\b" + re.escape(hint) + r"\b", text_lower):
            return "US", "CA"

    east_hints = ["new york", "boston", "florida", "chicago", "ny", "il", "ma"]
    for hint in east_hints:
        if re.search(r"\b" + re.escape(hint) + r"\b", text_lower):
            return "US", "NY"

    emea_hints = ["london", "uk", "germany", "berlin", "france", "paris", "ireland"]
    for hint in emea_hints:
        if re.search(r"\b" + re.escape(hint) + r"\b", text_lower):
            return "UK", "EMEA"

    return None, None


async def lead_qualification_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute lead_qualification specialist node (Supervisor).

    Applies deterministic ICP formula from agents/rules.py ($S = 0.35 C_size +
    0.25 C_role + 0.25 C_need + 0.15 C_domain$). Determines LeadTier, resolves
    Territory routing, assigns AE from directory, and sets estimated ACV.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="lead_qualification",
        agent_name="Supervisor",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing lead_qualification node",
            extra={"task_id": task_id, "node": "lead_qualification"},
        )

        headcount = state.get("headcount")
        sender_role = state.get("sender_role")
        inbound = dict(state.get("inbound_email") or {})
        body = str(inbound.get("body") or "")
        domain = state.get("company_domain") or state.get("sender_domain")
        is_spam = bool(state.get("is_spam", False))

        is_corp = bool(domain and "." in domain and not is_spam)

        # Map intent / stated need from state or body
        need_type = "generic_inquiry"
        body_lower = body.lower()
        if (
            "soc-2" in body_lower
            or "scim" in body_lower
            or "enterprise pricing" in body_lower
            or "stated_use_case" in body_lower
        ):
            need_type = "stated_use_case"
        elif (
            "budget" in body_lower
            or "timeline" in body_lower
            or "explicit_need" in body_lower
        ):
            need_type = "explicit_need"
        elif "use-case" in body_lower or "use case" in body_lower:
            need_type = "clear_use_case"

        # 1. Deterministic ICP calculation
        breakdown = calculate_icp_score(
            headcount=headcount,
            seniority=sender_role,
            need_type=need_type,
            domain=domain,
            is_corporate_domain=is_corp,
        )
        icp_score = breakdown.total_score

        # 2. Categorical Lead Tier classification
        lead_tier_enum = classify_lead_tier(
            score=icp_score,
            headcount=headcount,
            is_corporate_domain=is_corp,
            is_spam=is_spam,
        )
        lead_tier = lead_tier_enum.value

        # 3. Territory & AE routing resolution
        country_hint, region_hint = _detect_region_hint(body)
        routing_res = resolve_territory_routing(
            tier=lead_tier_enum,
            country=country_hint,
            region=region_hint,
        )
        territory = routing_res.territory

        ae_info = AE_DIRECTORY.get(territory, AE_DIRECTORY[Territory.UNASSIGNED])
        assigned_ae_id = ae_info["ae_id"] if territory != Territory.UNASSIGNED else None
        assigned_ae_name = (
            ae_info["name"] if territory != Territory.UNASSIGNED else None
        )
        assigned_ae_email = (
            ae_info["email"] if territory != Territory.UNASSIGNED else None
        )

        # 4. Monetary Valuation with Decimal precision
        estimated_acv = TIER_ACV_ESTIMATES.get(lead_tier_enum, Decimal("0.00"))

        # 5. Working Memory Caching (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=state.get("session_id"),
                        current_node="lead_qualification",
                    )
                working_state.current_node = "lead_qualification"
                working_state.scratchpad["lead_qualification"] = {
                    "icp_score": icp_score,
                    "lead_tier": lead_tier,
                    "territory": territory.value,
                    "assigned_ae_id": assigned_ae_id,
                    "estimated_acv": str(estimated_acv),
                    "breakdown": breakdown.model_dump(),
                }
                await memory_service.set_working_state(working_state)
            except (ValueError, TypeError, RuntimeError) as mem_exc:
                logger.error(
                    f"Failed to persist working memory during lead_qualification: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output_result = {
            "current_node": "lead_qualification",
            "node_history": state.get("node_history", []) + ["lead_qualification"],
            "icp_score": icp_score,
            "icp_breakdown": breakdown.model_dump(),
            "lead_tier": lead_tier,
            "assigned_territory": territory.value,
            "assigned_ae_id": assigned_ae_id,
            "assigned_ae_name": assigned_ae_name,
            "assigned_ae_email": assigned_ae_email,
            "estimated_acv": estimated_acv,
        }
        span.set_output(output_result)
        return output_result
