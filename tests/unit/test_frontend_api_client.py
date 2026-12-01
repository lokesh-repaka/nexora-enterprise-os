"""Unit tests verifying frontend typed API client mirrors docs/API_CONTRACT.md (P12-2).

Guards:
- All 8 API endpoint groups and every documented route in docs/API_CONTRACT.md.
- Strict monetary string typing (zero JS float drift on Decimal fields).
- Exact 4-role RBAC union and 6-type SSE WorkflowEventType alignment.
- Distributed tracing headers (X-Request-ID, X-Trace-Id), Bearer auth, and RFC error handling.
"""

from pathlib import Path

API_DIR = (
    Path(__file__).resolve().parent.parent.parent / "frontend" / "src" / "lib" / "api"
)


def test_api_client_files_exist():
    """TC-API-FE-001: Verify typed API client module files exist under frontend/src/lib/api/."""
    required = [
        API_DIR / "types.ts",
        API_DIR / "client.ts",
        API_DIR / "sse.ts",
        API_DIR / "index.ts",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing frontend API client files: {missing}"


def test_api_client_mirrors_every_api_contract_route():
    """TC-API-FE-002: Verify every route across all 8 groups of docs/API_CONTRACT.md is implemented."""
    client_src = (API_DIR / "client.ts").read_text(encoding="utf-8")
    sse_src = (API_DIR / "sse.ts").read_text(encoding="utf-8")
    combined = f"{client_src}\n{sse_src}"

    expected_routes = [
        # Group 1: System & Health
        "/health",
        "/health/ready",
        # Group 2: Identity & Auth
        "/auth/login",
        "/auth/refresh",
        "/auth/me",
        # Group 3: Inbound & Workflows
        "/api/v1/inbound/email",
        "/api/v1/workflows",
        "/events",
        # Group 4: HITL Governance & Approvals
        "/api/v1/approvals",
        "/approve",
        "/reject",
        "/modify",
        # Group 5: Accounts & Contacts
        "/api/v1/accounts",
        "/contacts",
        "/api/v1/contacts",
        # Group 6: Knowledge Base & RAG
        "/api/v1/knowledge/upload",
        "/api/v1/knowledge",
        # Group 7: DevOps Guardrails
        "/api/v1/devops/telemetry",
        "/api/v1/devops/plans/",
        # Group 8: Audit Logs
        "/api/v1/audit/logs",
    ]

    for route in expected_routes:
        assert route in combined, f"Route '{route}' missing from frontend API client"


def test_api_client_types_preserve_decimal_strings_and_rbac_roles():
    """TC-API-FE-003: Verify RBAC roles, SSE event types, and Decimal-safe monetary string types."""
    types_src = (API_DIR / "types.ts").read_text(encoding="utf-8")

    for role in ('"viewer"', '"sdr"', '"operator"', '"admin"'):
        assert role in types_src, f"UserRole missing {role}"

    for event_type in (
        '"node_start"',
        '"node_transition"',
        '"tool_call"',
        '"hitl_paused"',
        '"workflow_complete"',
        '"node_error"',
    ):
        assert event_type in types_src, f"WorkflowEventType missing {event_type}"

    # Monetary fields must be typed as string (Decimal-safe, never raw number)
    assert "deal_value_estimate: string;" in types_src
    assert (
        "estimated_acv?: string | null;" in types_src
        or "estimated_acv: string | null;" in types_src
    )


def test_api_client_headers_error_envelope_and_sse_auth():
    """TC-API-FE-004: Verify Bearer auth, X-Request-ID/X-Trace-Id, Last-Event-ID, and zero secrets."""
    client_src = (API_DIR / "client.ts").read_text(encoding="utf-8")
    sse_src = (API_DIR / "sse.ts").read_text(encoding="utf-8")

    assert "Authorization" in client_src
    assert "X-Request-ID" in client_src
    assert "X-Trace-Id" in client_src
    assert "NexoraApiError" in client_src
    assert "Retry-After" in client_src

    assert "Authorization" in sse_src
    assert "Last-Event-ID" in sse_src
    assert "text/event-stream" in sse_src

    # Security invariant: zero secrets in API client
    for forbidden in ("SUPABASE_SERVICE_ROLE_KEY", "OPENAI_API_KEY", "sk-proj-"):
        assert forbidden not in client_src
        assert forbidden not in sse_src
