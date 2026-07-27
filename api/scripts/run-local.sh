#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT_DIR"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"
RELOAD="${RELOAD:-true}"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required. Install uv first: https://docs.astral.sh/uv/"
  exit 1
fi

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp ".env.example" ".env"
  echo "Created .env from .env.example"
fi

echo "Starting HKNU API server on ${HOST}:${PORT}"
echo "Local:    http://localhost:${PORT}"
echo "External: http://<this-machine-ip>:${PORT}"

if [ "$RELOAD" = "true" ]; then
  exec uv run uvicorn app.main:app --host "$HOST" --port "$PORT" --reload
fi

exec uv run uvicorn app.main:app --host "$HOST" --port "$PORT"
