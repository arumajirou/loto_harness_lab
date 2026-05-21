#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
loto-harness monitor --samples 1
loto-harness collect-metrics
loto-harness analyze-traces
loto-harness observability-report
