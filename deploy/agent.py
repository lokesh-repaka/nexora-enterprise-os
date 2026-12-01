"""Autonomous Deployment Agent (Phase 14 Task P14-6).

Wraps CI/CD telemetry with deterministic DevOps safety guardrails:
- Parses Terraform CLI plans and JSON plan outputs deterministically (zero LLM math).
- Flags destructive changes, stateful resource deletions, and multi-resource blast radius.
- Enforces immutable human approval gate for production `terraform apply` (never auto-applies).
- Scans CI/deploy logs for failure patterns (CrashLoopBackOff, OOMKilled, 5xx health failures,
  pytest tracebacks) and recommends structured rollbacks.
- Enforces RBAC (`operator`/`admin`) and anti-replay state transitions for plan authorizations.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from backend.app.core.logging import get_logger

logger = get_logger(__name__)

RiskSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

_TF_PLAN_SUMMARY_RE = re.compile(
    r"Plan:\s*(\d+)\s+to\s+add,\s*(\d+)\s+to\s+change,\s*(\d+)\s+to\s+destroy",
    re.IGNORECASE,
)

_SENSITIVE_RESOURCE_TOKENS = (
    "db_instance",
    "rds",
    "postgres",
    "database",
    "iam",
    "kms",
    "vpc",
    "firewall",
    "security_group",
    "storage_bucket",
)

_FAILURE_SIGNATURES: tuple[tuple[str, str, RiskSeverity], ...] = (
    ("crashloopbackoff", "Container CrashLoopBackOff detected", "CRITICAL"),
    ("oomkilled", "Container OOMKilled (memory exhaustion)", "CRITICAL"),
    ("health check failed", "Post-deployment /health probe failure", "HIGH"),
    ("503 service unavailable", "HTTP 503 Service Unavailable during rollout", "HIGH"),
    ("502 bad gateway", "HTTP 502 Bad Gateway during rollout", "HIGH"),
    ("connectionrefusederror", "Downstream service connection refused", "HIGH"),
    (
        "traceback (most recent call last)",
        "Unhandled Python exception traceback",
        "HIGH",
    ),
    ("exit code 1", "Non-zero process exit code (1)", "HIGH"),
    ("failed", "Test or deployment step reported failure", "MEDIUM"),
)


class DeploymentPlanAnalysis(BaseModel):
    """Deterministic analysis of a Terraform plan."""

    plan_id: str
    environment: str
    add_count: int = 0
    change_count: int = 0
    destroy_count: int = 0
    total_changes: int = 0
    sensitive_deletions: list[str] = Field(default_factory=list)
    risk_severity: RiskSeverity = "LOW"
    requires_human_approval: bool = True
    can_auto_apply: bool = False
    root_cause_summary: str


class DeployLogAnalysis(BaseModel):
    """Deterministic analysis of CI/deploy runtime logs."""

    failure_detected: bool = False
    matched_signatures: list[str] = Field(default_factory=list)
    risk_severity: RiskSeverity = "LOW"
    recommend_rollback: bool = False
    recommended_action: str
    root_cause_summary: str


class PlanAuthorization(BaseModel):
    """Recorded human authorization for a gated production rollout."""

    status: Literal["APPROVED"] = "APPROVED"
    plan_id: str
    authorized_by: str
    authorized_at: str


class AutonomousDeploymentAgent:
    """Deterministic CI/CD deployment analyzer and human-gated rollout coordinator."""

    def __init__(self) -> None:
        self._plans: dict[str, DeploymentPlanAnalysis] = {}
        self._authorizations: dict[str, PlanAuthorization] = {}

    def analyze_terraform_plan(
        self,
        raw_plan_content: str,
        *,
        environment: str = "production",
        plan_id: str | None = None,
    ) -> DeploymentPlanAnalysis:
        """Analyze a Terraform CLI or JSON plan deterministically and enforce prod HITL gate."""
        resolved_plan_id = plan_id or f"plan-{uuid.uuid4().hex[:12]}"
        add_count = 0
        change_count = 0
        destroy_count = 0
        sensitive_deletions: list[str] = []

        # Attempt JSON plan parsing first
        parsed_json = False
        stripped = (raw_plan_content or "").strip()
        if stripped.startswith("{"):
            try:
                payload = json.loads(stripped)
                if isinstance(payload, dict) and isinstance(
                    payload.get("resource_changes"), list
                ):
                    parsed_json = True
                    for rc in payload["resource_changes"]:
                        actions = rc.get("change", {}).get("actions", [])
                        address = str(rc.get("address", ""))
                        if "create" in actions:
                            add_count += 1
                        if "update" in actions:
                            change_count += 1
                        if "delete" in actions:
                            destroy_count += 1
                            if any(
                                tok in address.lower()
                                for tok in _SENSITIVE_RESOURCE_TOKENS
                            ):
                                sensitive_deletions.append(address)
            except json.JSONDecodeError:
                parsed_json = False

        # Fallback to Terraform CLI text summary parsing
        if not parsed_json:
            match = _TF_PLAN_SUMMARY_RE.search(raw_plan_content or "")
            if match:
                add_count = int(match.group(1))
                change_count = int(match.group(2))
                destroy_count = int(match.group(3))

            for line in (raw_plan_content or "").splitlines():
                lower_line = line.lower()
                if (
                    "will be destroyed" in lower_line
                    or "must be replaced" in lower_line
                ) and any(tok in lower_line for tok in _SENSITIVE_RESOURCE_TOKENS):
                    sensitive_deletions.append(line.strip())

        total_changes = add_count + change_count + destroy_count
        env_norm = environment.strip().lower()

        # Deterministic risk severity matrix
        if sensitive_deletions or destroy_count >= 3:
            severity: RiskSeverity = "CRITICAL"
        elif destroy_count >= 1 or total_changes >= 10:
            severity = "HIGH"
        elif total_changes >= 4 or (env_norm == "production" and change_count >= 1):
            severity = "MEDIUM"
        else:
            severity = "LOW"

        # Immutable guardrail: production apply ALWAYS requires human approval
        requires_approval = (
            env_norm == "production"
            or destroy_count > 0
            or severity in {"MEDIUM", "HIGH", "CRITICAL"}
        )

        summary = (
            f"Terraform plan ({env_norm}): {total_changes} resource change(s) "
            f"({add_count} add, {change_count} change, {destroy_count} destroy). "
            f"Risk severity: {severity}. "
            + (
                "Mandatory human DevOps approval required before terraform apply."
                if requires_approval
                else "Low-risk non-production additive plan."
            )
        )

        analysis = DeploymentPlanAnalysis(
            plan_id=resolved_plan_id,
            environment=env_norm,
            add_count=add_count,
            change_count=change_count,
            destroy_count=destroy_count,
            total_changes=total_changes,
            sensitive_deletions=sensitive_deletions,
            risk_severity=severity,
            requires_human_approval=requires_approval,
            can_auto_apply=False,  # Strict recommendation/plan mode only
            root_cause_summary=summary,
        )
        self._plans[resolved_plan_id] = analysis
        return analysis

    def analyze_deploy_logs(self, raw_log_content: str) -> DeployLogAnalysis:
        """Scan deployment or CI logs for runtime failures and recommend rollback if needed."""
        lower_log = (raw_log_content or "").lower()
        matched: list[str] = []
        severity_rank = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        top_severity: RiskSeverity = "LOW"

        for token, label, sev in _FAILURE_SIGNATURES:
            if token in lower_log:
                matched.append(label)
                if severity_rank[sev] > severity_rank[top_severity]:
                    top_severity = sev

        failure_detected = len(matched) > 0
        recommend_rollback = top_severity in {"HIGH", "CRITICAL"}

        if recommend_rollback:
            action = (
                "Halt rollout and execute immediate rollback to the previous healthy "
                "container digest; verify /health returns HTTP 200."
            )
            summary = f"Deployment failure detected ({'; '.join(matched)}). Rollback recommended."
        elif failure_detected:
            action = "Inspect CI/CD failure logs before retrying deployment."
            summary = f"Non-critical CI issue detected ({'; '.join(matched)})."
        else:
            action = "No rollback required; post-deployment health checks are clean."
            summary = "Deployment telemetry is healthy with zero failure signatures."

        return DeployLogAnalysis(
            failure_detected=failure_detected,
            matched_signatures=matched,
            risk_severity=top_severity,
            recommend_rollback=recommend_rollback,
            recommended_action=action,
            root_cause_summary=summary,
        )

    def authorize_production_apply(
        self,
        plan_id: str,
        *,
        actor: str,
        role: str,
    ) -> PlanAuthorization:
        """Record gated human sign-off for a analyzed Terraform plan (anti-replay + RBAC)."""
        if role.strip().lower() not in {"operator", "admin"}:
            raise PermissionError(
                f"Role '{role}' is not permitted to authorize production deployments."
            )
        if plan_id not in self._plans:
            raise KeyError(f"Deployment plan '{plan_id}' not found.")
        if plan_id in self._authorizations:
            raise ValueError(
                f"Deployment plan '{plan_id}' has already been authorized (anti-replay)."
            )

        auth = PlanAuthorization(
            status="APPROVED",
            plan_id=plan_id,
            authorized_by=actor,
            authorized_at=datetime.now(timezone.utc).isoformat(),
        )
        self._authorizations[plan_id] = auth
        logger.info(
            "Production deployment plan authorized by human operator",
            extra={"plan_id": plan_id, "actor": actor},
        )
        return auth


# Module-level singleton used by the DevOps API gateway
deployment_agent = AutonomousDeploymentAgent()
