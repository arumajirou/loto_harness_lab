#!/usr/bin/env bash
set -euo pipefail
if ! command -v npm >/dev/null 2>&1; then
  echo "npm が見つかりません。Node.js/npm を先にインストールしてください。" >&2
  exit 1
fi
npm install -g @mermaid-js/mermaid-cli
command -v mmdc
