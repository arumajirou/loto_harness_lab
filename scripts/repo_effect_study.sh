#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
MODEL="${1:-qwen3:latest}"
PROMPT="${2:-loto_forecast_project の品質リスク、改善優先度、必要なテストを結論から分析してください。}"
loto-harness repo-effect-study --model "$MODEL" --prompt "$PROMPT"
