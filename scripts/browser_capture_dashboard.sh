#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv ]; then
  source .venv/bin/activate
fi
ARG="${1:-}"
if [[ -n "$ARG" && "$ARG" =~ ^https?:// ]]; then
  URL="$ARG"
elif [[ -n "$ARG" ]]; then
  URL="http://localhost:${ARG}"
elif [[ -f reports/dashboard_url.txt ]]; then
  URL="$(cat reports/dashboard_url.txt)"
else
  URL="http://localhost:8521"
fi
echo "capture url: $URL"
loto-harness browser-record \
  --url "$URL" \
  --actions-file config/browser_actions_dashboard.json
