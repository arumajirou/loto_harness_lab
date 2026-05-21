#!/usr/bin/env bash
set -euo pipefail

cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate

URL="${1:-}"

# v0.8.3: reports/dashboard_url.txt が無い場合でも capture-app-evidence 側が
# Streamlit dashboard を自動検出/自動起動するため、空URLを許容する。
if [[ -z "$URL" && -f reports/dashboard_url.txt ]]; then
  URL="$(cat reports/dashboard_url.txt)"
fi

if [[ -n "$URL" ]]; then
  loto-harness capture-app-evidence --url "$URL" --full-page
else
  loto-harness capture-app-evidence --full-page
fi

loto-harness lab-refresh --compile-diagrams
loto-harness pack-upload --all-runs --limit 20 --output-dir /mnt/e/env/fc/zips --exclude-failed-browser
