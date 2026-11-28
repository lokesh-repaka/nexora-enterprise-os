"""Unit tests verifying docs/API_CONTRACT.md completeness, route definitions, and schema consistency."""

import re
from pathlib import Path

CONTRACT_PATH = Path("docs/API_CONTRACT.md")


def test_api_contract_file_exists():
    """Verify docs/API_CONTRACT.md exists and is non-empty."""
    assert CONTRACT_PATH.exists(), "docs/API_CONTRACT.md must exist"
    assert CONTRACT_PATH.stat().st_size > 1000, (
        "docs/API_CONTRACT.md must contain comprehensive specifications"
    )


def test_api_contract_contains_all_core_api_groups():
    """Verify all 8 platform API groups are specified in docs/API_CONTRACT.md."""
    content = CONTRACT_PATH.read_text(encoding="utf-8")

    expected_groups = [
        "System & Health",
        "Identity & Authentication",
        "Inbound Webhooks & Workflow Orchestration",
        "Human-In-The-Loop (HITL) Governance & Approvals",
        "Accounts & Contacts (CRM Dossiers)",
        "Knowledge Base & RAG Ingest",
        "DevOps & Autonomous Deployment Guardrails",
        "Audit Logging & Observability",
    ]

    for group in expected_groups:
        assert group.lower() in content.lower(), (
            f"Missing API group in contract: {group}"
        )


def test_api_contract_specifies_mandatory_endpoints():
    """Verify critical route specifications are documented with HTTP methods."""
    content = CONTRACT_PATH.read_text(encoding="utf-8")

    mandatory_endpoints = [
        ("GET", "/health"),
        ("GET", "/health/ready"),
        ("POST", "/auth/login"),
        ("POST", "/auth/refresh"),
        ("GET", "/auth/me"),
        ("POST", "/api/v1/inbound/email"),
        ("GET", "/api/v1/workflows"),
        ("GET", "/api/v1/workflows/{id}"),
        ("GET", "/api/v1/workflows/{id}/events"),
        ("GET", "/api/v1/approvals"),
        ("POST", "/api/v1/approvals/{id}/approve"),
        ("POST", "/api/v1/approvals/{id}/reject"),
        ("POST", "/api/v1/approvals/{id}/modify"),
        ("GET", "/api/v1/accounts"),
        ("GET", "/api/v1/accounts/{id}"),
        ("GET", "/api/v1/contacts"),
        ("POST", "/api/v1/knowledge/upload"),
        ("GET", "/api/v1/knowledge"),
        ("DELETE", "/api/v1/knowledge/{id}"),
        ("POST", "/api/v1/devops/telemetry"),
        ("POST", "/api/v1/devops/plans/{id}/approve"),
        ("GET", "/api/v1/audit/logs"),
    ]

    for method, path in mandatory_endpoints:
        # Match pattern like `GET /health` or `### GET /health` or `| GET | /health`
        pattern = rf"{method}\s+`?{re.escape(path)}`?"
        assert re.search(pattern, content), (
            f"Endpoint not documented in contract: {method} {path}"
        )


def test_api_contract_documents_rbac_and_headers():
    """Verify RBAC role requirements and standard middleware headers are documented."""
    content = CONTRACT_PATH.read_text(encoding="utf-8")

    # Roles
    for role in ["viewer", "sdr", "operator", "admin"]:
        assert role in content, f"RBAC role '{role}' not documented in contract"

    # Standard headers
    for header in [
        "X-Request-ID",
        "X-Trace-Id",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "Retry-After",
    ]:
        assert header in content, (
            f"Standard header '{header}' not documented in contract"
        )

    # Status codes
    for status_code in ["200", "201", "202", "400", "401", "403", "404", "429", "500"]:
        assert status_code in content, (
            f"Status code '{status_code}' not documented in contract"
        )
