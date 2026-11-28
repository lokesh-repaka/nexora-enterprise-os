---
name: cost-report
description: Audit token usage, model tier distribution, and blocked calls logged in .agents/agent-calls.jsonl.
---

# Token Cost and Subagent Invocation Report

Use this skill to audit subagent executions, model tier allocations, and guardrail enforcement.

## Procedure

1. **Read Log File**:
   - Inspect `.agents/agent-calls.jsonl`.

2. **Summarize Metrics**:
   - Total invocations by subagent role.
   - Distribution across model tiers (`pro`, `flash`, `flash_lite`).
   - Blocked invocations and reason details.

3. **Verify Governance**:
   - Confirm expensive `pro` tier calls were restricted to authorized roles (`architect`, `planner`, `devops-architect`, `policy-reviewer`).
