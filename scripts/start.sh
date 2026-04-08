#!/usr/bin/env bash
# Run from repo root: chmod +x scripts/start.sh && ./scripts/start.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT"
PORT="${PORT:-8000}"
echo "Starting PropertyHub API from $ROOT on port $PORT"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
