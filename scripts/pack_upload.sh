#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
OUT_DIR="${1:-/mnt/e/env/fc/zips}"
mkdir -p "$OUT_DIR"
loto-harness pack-upload --latest --output-dir "$OUT_DIR"
