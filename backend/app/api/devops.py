"""DevOps & Autonomous Deployment Guardrails API routes (Group 7, P14-6).

Endpoints:
- POST /api/v1/devops/telemetry: Ingest CI logs, pytest failures, or Terraform plans for RCA.
- POST /api/v1/devops/plans/{plan_id}/approve: Gated human sign-off for production apply.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.security import TokenPayload, require_operator
from deploy.agent import RiskSeverity, deployment_agent

router = APIRouter(prefix="/devops", tags=["devops"])


class DevOpsTelemetryRequest(BaseModel):
    """Inbound CI/CD telemetry payload (API_CONTRACT.md Group 7)."""

    pipeline_id: str = Field(..., min_length=1)
    commit_sha: str = Field(..., min_length=1)
    branch: str = Field(..., min_length=1)
    telemetry_type: Literal["TERRAFORM_PLAN", "PYTEST_FAILURE", "CI_LOG"]
    raw_log_content: str = Field(..., min_length=1)


class DevOpsTelemetryResponse(BaseModel):
    """AI root-cause analysis and governance gate result."""

    plan_id: str | None = None
    root_cause_summary: str
    risk_severity: RiskSeverity
    requires_human_approval: bool
    recommend_rollback: bool = False


class DevOpsPlanApprovalResponse(BaseModel):
    """Human sign-off confirmation for gated production infrastructure apply."""

    status: Literal["APPROVED"] = "APPROVED"
    plan_id: str
    authorized_at: str


@router.post(
    "/telemetry",
    response_model=DevOpsTelemetryResponse,
    status_code=status.HTTP_200_OK,
)
async def ingest_devops_telemetry(
    payload: DevOpsTelemetryRequest,
    _user: Annotated[TokenPayload, Depends(require_operator)],
) -> DevOpsTelemetryResponse:
    """Analyze Terraform plan or CI/deploy logs and return deterministic risk + HITL gate."""
    if payload.telemetry_type == "TERRAFORM_PLAN":
        env = (
            "production"
            if payload.branch in {"main", "prod", "production"}
            else "staging"
        )
        analysis = deployment_agent.analyze_terraform_plan(
            payload.raw_log_content,
            environment=env,
        )
        return DevOpsTelemetryResponse(
            plan_id=analysis.plan_id,
            root_cause_summary=analysis.root_cause_summary,
            risk_severity=analysis.risk_severity,
            requires_human_approval=analysis.requires_human_approval,
            recommend_rollback=False,
        )

    log_analysis = deployment_agent.analyze_deploy_logs(payload.raw_log_content)
    return DevOpsTelemetryResponse(
        plan_id=None,
        root_cause_summary=log_analysis.root_cause_summary,
        risk_severity=log_analysis.risk_severity,
        requires_human_approval=log_analysis.recommend_rollback,
        recommend_rollback=log_analysis.recommend_rollback,
    )


@router.post(
    "/plans/{plan_id}/approve",
    response_model=DevOpsPlanApprovalResponse,
    status_code=status.HTTP_200_OK,
)
async def approve_deployment_plan(
    plan_id: str,
    user: Annotated[TokenPayload, Depends(require_operator)],
) -> DevOpsPlanApprovalResponse:
    """Authorize a gated production Terraform plan (strict operator/admin RBAC + anti-replay)."""
    try:
        auth = deployment_agent.authorize_production_apply(
            plan_id,
            actor=user.email,
            role=user.role,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return DevOpsPlanApprovalResponse(
        status=auth.status,
        plan_id=auth.plan_id,
        authorized_at=auth.authorized_at,
    )
