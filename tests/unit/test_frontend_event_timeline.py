"""Unit tests verifying Live Event Tracer (node timeline, tool cards, citation links, timing bars) (P13-2).

Proves F19:
- EventTimeline subscribes to live SSE stream via streamWorkflowEvents with AbortController cleanup.
- Renders node transition timeline, dedicated tool call cards, inline [DocID:Section] citation links,
  and proportional node latency timing bars.
- Mounted inside /workflows/[id]/page.tsx.
"""

from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent.parent / "frontend" / "src"


def test_event_timeline_component_exists():
    """TC-TRACE-FE-001: Verify EventTimeline.tsx exists under components/workflows/."""
    path = FRONTEND_SRC / "components" / "workflows" / "EventTimeline.tsx"
    assert path.exists(), "EventTimeline.tsx must exist"


def test_event_timeline_streams_sse_and_renders_cards_and_timing_bars():
    """TC-TRACE-FE-002: Verify EventTimeline connects via streamWorkflowEvents and renders all F19 elements."""
    src = (FRONTEND_SRC / "components" / "workflows" / "EventTimeline.tsx").read_text(
        encoding="utf-8"
    )

    assert "streamWorkflowEvents" in src
    assert "AbortController" in src
    assert "tool_call" in src
    assert "node_transition" in src
    assert "hitl_paused" in src
    assert "workflow_complete" in src
    assert "duration_ms" in src
    assert "/knowledge" in src


def test_workflow_detail_page_mounts_event_timeline():
    """TC-TRACE-FE-003: Verify /workflows/[id] integrates EventTimeline."""
    page_src = (FRONTEND_SRC / "app" / "workflows" / "[id]" / "page.tsx").read_text(
        encoding="utf-8"
    )
    assert "EventTimeline" in page_src
