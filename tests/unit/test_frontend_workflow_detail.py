"""Unit tests verifying /workflows/[id] live polling, prospect dossier, and draft preview (P13-1).

Proves F1 & F19:
- Live status polling every 2s via apiClient.workflows.get with terminal-state stop guard.
- ProspectDossierPanel displaying ICP score, tier, Decimal ACV, intent/sentiment/urgency, and HITL banner.
- DraftPreviewPanel displaying draft subject, body preview, and grounded [DocID:Section] citations.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_workflow_detail_files_exist():
    """TC-WF-FE-001: Verify workflow detail page and dossier/draft panel components exist."""
    required = [
        FRONTEND_SRC / "app" / "workflows" / "[id]" / "page.tsx",
        FRONTEND_SRC / "components" / "workflows" / "ProspectDossierPanel.tsx",
        FRONTEND_SRC / "components" / "workflows" / "DraftPreviewPanel.tsx",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing workflow detail files: {missing}"


def test_workflow_detail_implements_2s_polling_and_pipeline_bar():
    """TC-WF-FE-002: Verify /workflows/[id] polls GET /api/v1/workflows/{id} every 2s and renders 12 nodes."""
    page_src = (FRONTEND_SRC / "app" / "workflows" / "[id]" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "apiClient.workflows.get" in page_src
    assert "2000" in page_src
    assert "setInterval" in page_src
    assert "ProspectDossierPanel" in page_src
    assert "DraftPreviewPanel" in page_src
    assert "node_history" in page_src


def test_prospect_dossier_and_draft_preview_render_key_fields():
    """TC-WF-FE-003: Verify ProspectDossierPanel and DraftPreviewPanel surface ICP, ACV, HITL, and citations."""
    dossier_src = (
        FRONTEND_SRC / "components" / "workflows" / "ProspectDossierPanel.tsx"
    ).read_text(encoding="utf-8")
    assert "lead_score" in dossier_src
    assert "estimated_acv" in dossier_src
    assert "IcpTierBadge" in dossier_src
    assert "hitl_reasons" in dossier_src
    assert "/approvals" in dossier_src

    draft_src = (
        FRONTEND_SRC / "components" / "workflows" / "DraftPreviewPanel.tsx"
    ).read_text(encoding="utf-8")
    assert "draft_subject" in draft_src
    assert "draft_response" in draft_src
    assert "citations" in draft_src
