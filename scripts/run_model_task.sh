#!/usr/bin/env bash
set -euo pipefail
cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate
MODEL="${1:-qwen3:latest}"
PROMPT="${2:-loto_forecast_project の品質リスク、次の改修優先度、必要なテストを結論から分析してください。}"
loto-harness model-run \
  --model "$MODEL" \
  --prompt "$PROMPT" \
  --context-files /mnt/e/env/fc/loto_forecast_project/README.md \
  --visualize
loto-harness collect-metrics
loto-harness visualize-agent --limit 50
