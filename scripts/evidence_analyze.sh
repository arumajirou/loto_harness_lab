#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .venv/bin/activate ]; then
  source .venv/bin/activate
fi
loto-harness collect-metrics || true
loto-harness monitor --samples 1 || true
loto-harness analyze-traces || true
loto-harness observability-report || true
loto-harness visualize-agent --limit "${1:-100}" || true
loto-harness evidence-analyze --limit "${1:-100}"
