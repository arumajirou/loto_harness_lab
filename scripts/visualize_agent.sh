#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
loto-harness visualize-agent --limit "${1:-50}"
