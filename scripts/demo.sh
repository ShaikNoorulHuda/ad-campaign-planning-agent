#!/usr/bin/env bash
# Fires the canonical demo brief at a running API and prints the raw SSE
# trace. Run scripts/run.sh first.

curl -N -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Plan a 4-week campaign in Zone X, budget £50k, audience commuters."}'
