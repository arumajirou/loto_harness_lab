#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
URL="${1:-}"
if [ -z "$URL" ] && [ -f reports/dashboard_url.txt ]; then
  URL="$(cat reports/dashboard_url.txt)"
fi
if [ -z "$URL" ]; then
  echo "dashboard URL not found. Run: loto-harness dashboard --auto-port" >&2
  exit 2
fi
loto-harness capture-app-evidence --url "$URL" --full-page
