#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv ]; then source .venv/bin/activate; fi
loto-harness doctor
loto-harness inventory
loto-harness scan-safety
loto-harness run-checks --profile smoke
