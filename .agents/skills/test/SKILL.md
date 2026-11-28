---
name: test
description: Run targeted offline pytest suites with fake LLM providers and mock adapters.
---

# Offline Test Workflow

Use this skill to execute and verify test suites for backend, agents, RAG, and memory modules.

## Procedure

1. **Confirm Offline Environment**:
   - Ensure environment variables are set for offline testing:
     - `LLM_PROVIDER=fake`
     - `VECTOR_STORE=memory`

2. **Invoke Test Engineer**:
   - Spawn the `test-engineer` subagent (Tier: `flash`):
     - Role: `test-engineer`
     - Prompt: "Run offline pytest suite: `pytest -v tests/<target_dir_or_file>`. Assert citation grounding and HITL gate compliance."

3. **Triage Failures (if any)**:
   - If tests fail, invoke `log-triage` (Tier: `flash_lite`) to distill failure tracebacks and pinpoint root causes.
