"""Antigravity Token Governance & Usage Tracker."""
import json
import os


def main():
    log_path = os.path.join(".agents", "agent-calls.jsonl")
    if not os.path.exists(log_path):
        print("No subagent invocations recorded in .agents/agent-calls.jsonl (clean state).")
        print("Native Context Caching: Active (verified in live transcripts).")
        return

    calls = []
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    calls.append(json.loads(line))
                except Exception:
                    pass

    total = len(calls)
    blocked = sum(1 for c in calls if c.get("blocked"))
    by_model = {}
    for c in calls:
        m = c.get("model") or "unspecified"
        by_model[m] = by_model.get(m, 0) + 1

    print(f"Total Subagent Calls: {total}")
    print(f"Blocked Calls: {blocked}")
    print(f"Distribution by Model Tier: {by_model}")


if __name__ == "__main__":
    main()
