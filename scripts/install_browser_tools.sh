#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --extra browser
uv run playwright install chromium
cat <<'MSG'
Browser tools installed.
Try:
  source .venv/bin/activate
  loto-harness browser-diagnose
  loto-harness browser-screenshot --url http://localhost:8521
MSG
