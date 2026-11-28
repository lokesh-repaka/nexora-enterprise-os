---
name: plan
description: Generate a step-by-step implementation plan for complex multi-agent workflows or node changes into docs/plans/.
---

# Plan Implementation Workflow

Use this skill when designing new features, LangGraph nodes, database schemas, or multi-cloud DevOps pipelines.

## Procedure

1. **Assess Specifications**:
   - Review architectural requirements in `CLAUDE.md` and related tasks in `TASKS.md`.
   - Identify dependent phases, schemas, and target files.

2. **Invoke Planner**:
   - Spawn the `planner` subagent (Tier: `pro`):
     - Prompt: "Create a detailed implementation plan in `docs/plans/<feature_name>.md` covering affected files, Pydantic schemas, node interfaces, offline pytest cases, and rollback strategy."

3. **Verify Plan**:
   - Verify plan adheres to TechOps Corp guidelines:
     - Clear layer boundaries (`api → services → repositories → models`).
     - 100% offline testing (`LLM_PROVIDER=fake`, `VECTOR_STORE=memory`).
     - Deterministic HITL gate compliance.
