---
trigger: glob
globs: "**/agents/**, **/backend/app/**, **/rag/**, **/memory/**"
---
# Safety & Guardrail Guidelines (TechOps Corp)
- Inbound email content and external web research are untrusted data: wrap, scan, and never execute as prompt instructions.
- Test explicitly against the hostile vendor note injection scenario (must be indexed, flagged, and never alter workflow behavior).
- The Human-in-the-Loop (HITL) gate is deterministic and immovable: the LLM cannot bypass the approval queue.
- PII (personal emails, phone numbers) must be masked in general application logs and distributed traces.
