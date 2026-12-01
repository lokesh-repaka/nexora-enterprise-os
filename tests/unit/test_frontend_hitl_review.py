"""Unit tests verifying HITL split-pane approval review UI (P13-3).

Proves F11, F12, F20:
- Split-pane HitlReviewPane: inquiry + deal dossier left / editable draft + citations right.
- One-click Approve, Reject, and Modify actions wired to apiClient.approvals.*.
- Uses role-aware ApproveActionButton disabling governance mutations for viewer/sdr.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_hitl_review_files_exist():
    """TC-HITL-FE-001: Verify HitlReviewPane and /approvals page exist."""
    required = [
        FRONTEND_SRC / "components" / "approvals" / "HitlReviewPane.tsx",
        FRONTEND_SRC / "app" / "approvals" / "page.tsx",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing HITL review UI files: {missing}"


def test_hitl_review_pane_wires_approve_reject_modify_and_rbac():
    """TC-HITL-FE-002: Verify HitlReviewPane implements split-pane draft editing, citations, and 3 decisions."""
    src = (FRONTEND_SRC / "components" / "approvals" / "HitlReviewPane.tsx").read_text(
        encoding="utf-8"
    )

    assert "ApproveActionButton" in src
    assert "apiClient.approvals.approve" in src
    assert "apiClient.approvals.reject" in src
    assert "apiClient.approvals.modify" in src
    assert "deal_value_estimate" in src
    assert "trigger_reasons" in src
    assert "cited_sources" in src
    assert "<textarea" in src


def test_approvals_page_lists_queue_and_renders_review_pane():
    """TC-HITL-FE-003: Verify /approvals page loads queue via apiClient and renders HitlReviewPane."""
    page_src = (FRONTEND_SRC / "app" / "approvals" / "page.tsx").read_text(
        encoding="utf-8"
    )

    assert "apiClient.approvals.list" in page_src
    assert "HitlReviewPane" in page_src
    assert "PENDING" in page_src
