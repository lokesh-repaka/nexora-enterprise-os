"""Unit tests verifying Account browser, Contact dossier, and Workflow list views (P12-4).

Guards:
- StatusBadge & IcpTierBadge semantic components.
- Account browser (/accounts) wired to apiClient.accounts.list with search, tier filter, and pagination.
- Contact dossier detail page (/accounts/[id]) wired to apiClient.accounts.get & listContacts.
- Workflow session list (/workflows) wired to apiClient.workflows.list with status filters and badges.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_browse_view_files_exist():
    """TC-BROWSE-FE-001: Verify StatusBadge, accounts list, account dossier, and workflows list exist."""
    required = [
        FRONTEND_SRC / "components" / "ui" / "StatusBadge.tsx",
        FRONTEND_SRC / "app" / "accounts" / "page.tsx",
        FRONTEND_SRC / "app" / "accounts" / "[id]" / "page.tsx",
        FRONTEND_SRC / "app" / "workflows" / "page.tsx",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing browse view files: {missing}"


def test_status_badge_covers_all_workflow_and_icp_states():
    """TC-BROWSE-FE-002: Verify StatusBadge supports all canonical workflow statuses and ICP tiers."""
    badge_src = (FRONTEND_SRC / "components" / "ui" / "StatusBadge.tsx").read_text(
        encoding="utf-8"
    )

    for status_name in (
        "COMPLETED",
        "PAUSED_HITL",
        "RUNNING",
        "FAILED",
        "REJECTED",
        "ARCHIVED_SPAM",
    ):
        assert status_name in badge_src, f"StatusBadge missing {status_name}"

    for tier in ("TIER_1_ENTERPRISE", "TIER_2_MIDMARKET", "TIER_3_SELFSERVE"):
        assert tier in badge_src, f"IcpTierBadge missing {tier}"


def test_accounts_browser_and_dossier_wire_api_client():
    """TC-BROWSE-FE-003: Verify /accounts and /accounts/[id] fetch from apiClient with filters & contacts."""
    accounts_src = (FRONTEND_SRC / "app" / "accounts" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "apiClient.accounts.list" in accounts_src
    assert "IcpTierBadge" in accounts_src
    assert "/accounts/" in accounts_src

    dossier_src = (FRONTEND_SRC / "app" / "accounts" / "[id]" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "apiClient.accounts.get" in dossier_src
    assert "contacts" in dossier_src
    assert "Primary" in dossier_src


def test_workflows_list_wires_api_client_and_status_badges():
    """TC-BROWSE-FE-004: Verify /workflows lists sessions via apiClient with status badges and trace links."""
    workflows_src = (FRONTEND_SRC / "app" / "workflows" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "apiClient.workflows.list" in workflows_src
    assert "WorkflowStatusBadge" in workflows_src
    assert "PAUSED_HITL" in workflows_src
    assert "/workflows/" in workflows_src
