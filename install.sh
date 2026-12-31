#!/usr/bin/env bash
# One-command macOS / Linux installer for LEGO JW Dino Studio V11.
# Usage: ./install.sh [--target auto|all|claude,codex,antigravity,gemini,cursor,muse] [--dry-run] [--skip-pip] [--uninstall]
set -euo pipefail

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "Error: Python 3.10+ not found on PATH." >&2
  exit 1
fi

exec "$PY" "$(dirname "$0")/scripts/install.py" "$@"
