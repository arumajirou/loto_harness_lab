#!/usr/bin/env bash
set -euo pipefail
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DEST="/mnt/e/env/fc/loto_harness_lab"
mkdir -p /mnt/e/env/fc
if [ "$SRC_DIR" != "$DEST" ]; then
  rsync -a --delete --exclude .venv --exclude runs --exclude logs --exclude reports --exclude mlruns "$SRC_DIR/" "$DEST/"
fi
echo "installed to $DEST"
