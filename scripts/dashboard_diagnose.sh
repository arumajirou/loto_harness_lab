#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
START_PORT="${1:-8520}"
if [ -d .venv ]; then
  source .venv/bin/activate
fi
loto-harness dashboard-diagnose --start-port "$START_PORT"
