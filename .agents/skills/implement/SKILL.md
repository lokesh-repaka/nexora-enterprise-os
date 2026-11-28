---
name: implement
description: Execute plan-approved code changes across backend routes, LangGraph nodes, memory, or UI.
---

# Code Implementation Workflow

Use this skill to execute code changes that have been specified in an approved plan.

## Procedure

1. **Read Approved Plan**:
   - Review the target plan under `docs/plans/` and verify all preconditions.

2. **Invoke Implementer**:
   - Spawn the `implementer` subagent (Tier: `flash`):
     - Role: `implementer`
     - Prompt: "Implement the approved plan in `docs/plans/<feature_name>.md`. Follow layer boundaries and do not modify code outside the defined plan scope."

3. **Validate Code Changes**:
   - Ensure imports, types, and schemas match specifications without circular dependencies.
