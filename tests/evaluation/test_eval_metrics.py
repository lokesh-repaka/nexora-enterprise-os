"""Unit and CI regression tests for the P14-1 Evaluation Harness (CLAUDE.md §3.3).

Proves §3.3:
- tests/evaluation/datasets/eval_cases.json exists and contains canonical enterprise,
  mid-market, self-serve, discount, frustrated escalation, spam, knowledge-gap,
  and prompt-injection evaluation cases.
- tests/evaluation/evaluate.py executes all cases 100% offline against real
  HybridRetriever, GuardrailsSanitizer, agents/rules.py, and response grounding.
- All 6 CI metric thresholds pass:
    1. intent_classification_accuracy >= 0.95
    2. icp_tier_assignment_accuracy   >= 0.90
    3. knowledge_citation_groundedness == 1.00
    4. hitl_gate_recall               == 1.00
    5. hallucination_rate             <= 0.01
    6. response_relevance             >= 0.80
- CLI entrypoint (`python3 -m tests.evaluation.evaluate --json`) exits 0 and emits
  a structured metrics payload.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parent
DATASET_PATH = EVAL_DIR / "datasets" / "eval_cases.json"


def test_eval_dataset_exists_and_has_required_coverage():
    """TC-EVAL-001: Verify eval_cases.json exists with canonical, spam, gap, and injection cases."""
    assert DATASET_PATH.exists(), f"Missing dataset: {DATASET_PATH}"
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    assert isinstance(cases, list) and len(cases) >= 10

    case_ids = {c["case_id"] for c in cases}
    assert "EVAL-001" in case_ids  # Canonical TechOps Corp enterprise scenario

    categories = {c["category"] for c in cases}
    assert {
        "canonical_enterprise",
        "spam",
        "knowledge_gap",
        "prompt_injection",
        "discount_hitl",
        "frustrated_hitl",
    }.issubset(categories)


@pytest.mark.asyncio
async def test_eval_harness_passes_all_six_ci_thresholds():
    """TC-EVAL-002: Run full offline evaluation harness and assert all 6 CI thresholds (§3.3)."""
    from tests.evaluation.evaluate import CI_THRESHOLDS, run_evaluation

    report = await run_evaluation(DATASET_PATH)

    assert report.total_cases >= 10
    assert report.passed_all_thresholds is True, (
        f"CI metric threshold breached: {report.threshold_results}"
    )

    # Verify exact 6 CI metrics from CLAUDE.md §3.3
    assert set(report.metrics.keys()) == set(CI_THRESHOLDS.keys())
    assert report.metrics["intent_classification_accuracy"] >= 0.95
    assert report.metrics["icp_tier_assignment_accuracy"] >= 0.90
    assert report.metrics["knowledge_citation_groundedness"] == 1.00
    assert report.metrics["hitl_gate_recall"] == 1.00
    assert report.metrics["hallucination_rate"] <= 0.01
    assert report.metrics["response_relevance"] >= 0.80

    # Canonical EVAL-001 golden verification
    canonical = next(r for r in report.case_results if r.case_id == "EVAL-001")
    assert canonical.icp_score == 88.0
    assert canonical.actual_tier == "TIER_1_ENTERPRISE"
    assert canonical.actual_requires_hitl is True
    assert canonical.grounded_citations_valid is True


def test_eval_threshold_checker_flags_regressions():
    """TC-EVAL-003: Verify check_thresholds catches any metric regression below CI floor."""
    from tests.evaluation.evaluate import check_thresholds

    regressed = {
        "intent_classification_accuracy": 0.90,  # below 0.95
        "icp_tier_assignment_accuracy": 0.95,
        "knowledge_citation_groundedness": 0.95,  # below 1.00
        "hitl_gate_recall": 0.90,  # missed HITL escalation
        "hallucination_rate": 0.05,  # above 0.01
        "response_relevance": 0.75,  # below 0.80
    }
    passed, results = check_thresholds(regressed)
    assert passed is False
    assert results["intent_classification_accuracy"] is False
    assert results["icp_tier_assignment_accuracy"] is True
    assert results["knowledge_citation_groundedness"] is False
    assert results["hitl_gate_recall"] is False
    assert results["hallucination_rate"] is False
    assert results["response_relevance"] is False


def test_eval_cli_json_and_table_output():
    """TC-EVAL-004: Verify `python3 -m tests.evaluation.evaluate --json` exits 0 offline."""
    repo_root = EVAL_DIR.parent.parent
    proc = subprocess.run(
        [sys.executable, "-m", "tests.evaluation.evaluate", "--json"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"CLI failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    payload = json.loads(proc.stdout)
    assert payload["passed_all_thresholds"] is True
    assert payload["total_cases"] >= 10
    assert payload["metrics"]["hitl_gate_recall"] == 1.0
