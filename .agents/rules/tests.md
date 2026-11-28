---
trigger: glob
globs: "**/tests/**, **/*_test.py, **/test_*.py"
---
# Test Guidelines (TechOps Corp)
- All tests must run 100% offline with no live cloud APIs: LLM_PROVIDER=fake, VECTOR_STORE=memory, mock MCP adapters.
- Use pytest fixtures for database sessions, fakeredis, and mock email/Salesforce/calendar webhooks.
- Assert exact [DocID:Section] citation resolution on all generated responses.
- Verify deterministic HITL triggers: deal > $25k, discount requests, low confidence (<0.90), and frustrated sentiment.
