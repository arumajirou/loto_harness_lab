#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="${1:-/mnt/e/env/fc}"
LAB_DIR="$BASE_DIR/loto_harness_lab"

if [[ ! -d "$LAB_DIR" ]]; then
  echo "current lab not found: $LAB_DIR" >&2
  exit 1
fi

LATEST_BACKUP="$(find "$BASE_DIR" -maxdepth 1 -type d -name 'loto_harness_lab_backup_*' | sort | tail -n 1 || true)"
if [[ -z "$LATEST_BACKUP" ]]; then
  echo "no backup found under $BASE_DIR" >&2
  exit 2
fi

echo "latest backup: $LATEST_BACKUP"

mkdir -p "$LAB_DIR/runs" "$LAB_DIR/logs" "$LAB_DIR/reports"

if [[ -d "$LATEST_BACKUP/runs" ]]; then
  rsync -a --ignore-existing "$LATEST_BACKUP/runs/" "$LAB_DIR/runs/"
  echo "restored runs from $LATEST_BACKUP/runs"
else
  echo "backup has no runs directory"
fi

if [[ -d "$LATEST_BACKUP/logs" ]]; then
  rsync -a --ignore-existing "$LATEST_BACKUP/logs/" "$LAB_DIR/logs/"
  echo "restored logs from $LATEST_BACKUP/logs"
fi

if [[ -f "$LATEST_BACKUP/reports/dashboard_url.txt" && ! -f "$LAB_DIR/reports/dashboard_url.txt" ]]; then
  cp "$LATEST_BACKUP/reports/dashboard_url.txt" "$LAB_DIR/reports/dashboard_url.txt"
  echo "restored dashboard_url.txt"
fi

cd "$LAB_DIR"
source .venv/bin/activate
loto-harness lab-refresh --compile-diagrams
echo "restore complete"
