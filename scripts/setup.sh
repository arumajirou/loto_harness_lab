#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  echo "uv が見つかりません。先に uv をインストールしてください。"
  echo "参考: curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

uv venv --python 3.11 || uv venv
uv sync
mkdir -p runs logs reports mlruns quarantine/zips quarantine/extracted data/metrics

echo "セットアップ完了"
echo "次に実行:"
echo "  source .venv/bin/activate"
echo "  loto-harness doctor"
