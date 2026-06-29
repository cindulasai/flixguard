#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="${TUBEGUARD_PYTHON:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  if [[ -x "$HOME/.hermes/hermes-agent/venv/bin/python" ]]; then
    PYTHON_BIN="$HOME/.hermes/hermes-agent/venv/bin/python"
  else
    PYTHON_BIN="$(command -v python3)"
  fi
fi
export PYTHONPATH="$ROOT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON_BIN" -m flixguard.cli "$@"
