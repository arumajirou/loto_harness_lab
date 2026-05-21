#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
LIMIT="${1:-200}"
loto-harness cost-effect-analyze --limit "$LIMIT"
