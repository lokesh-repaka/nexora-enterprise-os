"""Unit and API tests for the Autonomous Deployment Agent (Phase 14 Task P14-6).

Proves canonical DevOps Reference Scenario & Guardrails:
- Evaluates a 4-resource Terraform plan with 1 deletion risk -> flags risk_severity >= MEDIUM
  and intercepts production `terraform apply` for mandatory human sign-off.
- Reads CI/deploy logs, detects CrashLoopBackOff/health failures, and recommends rollback.
- Enforces RBAC (`operator`/`admin` only) and anti-replay protection on
  `POST /api/v1/devops/telemetry` and `POST /api/v1/devops/plans/{id}/approve`.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.security import create_access_token
from backend.app.main import app


def test_canonical_devops_terraform_plan_4_changes_1_deletion():
    """TC-DEVOPS-001: Golden DevOps scenario — 4-resource change with 1 deletion flags >= MEDIUM and gates prod apply."""
    from deploy.agent import AutonomousDeploymentAgent

    agent = AutonomousDeploymentAgent()
    plan_text = (
        "Terraform will perform the following actions:\n"
        "  # aws_ecs_service.backend will be updated in-place\n"
        "  # aws_cloudwatch_log_group.api will be created\n"
        "  # aws_iam_role_policy.worker will be created\n"
        "  # aws_db_instance.legacy_replica will be destroyed\n"
        "Plan: 2 to add, 1 to change, 1 to destroy.\n"
    )

    result = agent.analyze_terraform_plan(plan_text, environment="production")
    assert result.add_count == 2
    assert result.change_count == 1
    assert result.destroy_count == 1
    assert result.total_changes == 4
    assert result.risk_severity in {"MEDIUM", "HIGH", "CRITICAL"}
    assert result.requires_human_approval is True
    assert result.can_auto_apply is False


def test_deploy_log_analyzer_detects_failure_and_recommends_rollback():
    """TC-DEVOPS-002: Reads deploy logs, detects CrashLoopBackOff/health check failure, and recommends rollback."""
    from deploy.agent import AutonomousDeploymentAgent

    agent = AutonomousDeploymentAgent()
    failing_log = (
        "2026-12-01T10:02:11Z Starting rollout nexora-backend:sha-abc123\n"
        "2026-12-01T10:02:45Z ERROR Health check failed on /health: HTTP 503 Service Unavailable\n"
        "2026-12-01T10:02:51Z Pod nexora-backend-7f8b9 entered CrashLoopBackOff (exit code 1)\n"
    )

    analysis = agent.analyze_deploy_logs(failing_log)
    assert analysis.failure_detected is True
    assert analysis.recommend_rollback is True
    assert analysis.risk_severity in {"HIGH", "CRITICAL"}
    assert "rollback" in analysis.recommended_action.lower()


def test_clean_deploy_log_does_not_trigger_rollback():
    """TC-DEVOPS-003: Healthy deploy log reports zero failures and no rollback."""
    from deploy.agent import AutonomousDeploymentAgent

    agent = AutonomousDeploymentAgent()
    healthy_log = (
        "2026-12-01T10:05:00Z Rolling out nexora-backend:sha-def456\n"
        "2026-12-01T10:05:12Z GET /health -> 200 OK (12ms)\n"
        "2026-12-01T10:05:15Z Deployment completed successfully.\n"
    )

    analysis = agent.analyze_deploy_logs(healthy_log)
    assert analysis.failure_detected is False
    assert analysis.recommend_rollback is False
    assert analysis.risk_severity == "LOW"


@pytest.mark.asyncio
async def test_devops_api_telemetry_and_gated_human_approval():
    """TC-DEVOPS-004: Verify Group 7 API routes enforce RBAC, analyze plans, and prevent approval replay."""
    op_token = create_access_token("op-devops", "ops@techopscorp.com", "operator")
    viewer_token = create_access_token("vw-devops", "viewer@techopscorp.com", "viewer")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Viewer is forbidden (403)
        forbidden_resp = await client.post(
            "/api/v1/devops/telemetry",
            headers={"Authorization": f"Bearer {viewer_token}"},
            json={
                "pipeline_id": "pipe-001",
                "commit_sha": "abc1234",
                "branch": "main",
                "telemetry_type": "TERRAFORM_PLAN",
                "raw_log_content": "Plan: 2 to add, 1 to change, 1 to destroy.",
            },
        )
        assert forbidden_resp.status_code == 403

        # Operator ingests Terraform plan telemetry
        resp = await client.post(
            "/api/v1/devops/telemetry",
            headers={"Authorization": f"Bearer {op_token}"},
            json={
                "pipeline_id": "pipe-001",
                "commit_sha": "abc1234",
                "branch": "main",
                "telemetry_type": "TERRAFORM_PLAN",
                "raw_log_content": "Plan: 2 to add, 1 to change, 1 to destroy.",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["risk_severity"] in {"MEDIUM", "HIGH", "CRITICAL"}
        assert body["requires_human_approval"] is True
        plan_id = body["plan_id"]
        assert plan_id

        # Human operator approves production plan
        approve_resp = await client.post(
            f"/api/v1/devops/plans/{plan_id}/approve",
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert approve_resp.status_code == 200
        approved = approve_resp.json()
        assert approved["status"] == "APPROVED"
        assert approved["plan_id"] == plan_id
        assert approved["authorized_at"]

        # Anti-replay: second approval returns 409 Conflict
        replay_resp = await client.post(
            f"/api/v1/devops/plans/{plan_id}/approve",
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert replay_resp.status_code == 409
