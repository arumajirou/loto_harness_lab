#!/usr/bin/env bash
set -euo pipefail
PORT_OR_INTERVAL="${1:-5}"
cd "$(dirname "$0")/.."
source .venv/bin/activate
loto-harness monitor --interval "$PORT_OR_INTERVAL" --samples 999999
