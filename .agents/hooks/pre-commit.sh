#!/usr/bin/env bash
# Lightweight syntax and secret guard before command execution
set -e
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  # Ensure no unencrypted secrets or credentials staged
  if git diff --cached --name-only 2>/dev/null | grep -E '\.(env|key|pem)$' >/dev/null 2>&1; then
    echo "ERROR: Attempted to stage private key or .env file!"
    exit 1
  fi
fi
exit 0
