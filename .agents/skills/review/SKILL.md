---
name: review
description: Audit git diff against CLAUDE.md specifications, prompt injection defense, and HITL governance boundaries.
---

# Code & Security Review Workflow

Use this skill before merging branches or finalizing features.

## Procedure

1. **Gather Diff**:
   - Inspect recent changes and staged/unstaged diffs.

2. **Invoke Code Reviewer**:
   - Spawn the `code-reviewer` subagent (Tier: `flash`):
     - Role: `code-reviewer`
     - Prompt: "Audit the current git diff against CLAUDE.md. Check for prompt injection isolation, immutable HITL triggers, PII masking, and RBAC enforcement."

3. **Review Report**:
   - Address any identified security vulnerabilities, schema drifts, or unhandled error cases.
