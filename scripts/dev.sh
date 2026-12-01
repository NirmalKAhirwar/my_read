#!/usr/bin/env bash
# Run the FastAPI backend and Vite dev server together.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -x .venv/bin/uvicorn ]]; then
  echo "Missing .venv. Run 'make setup' first." >&2
  exit 1
fi

.venv/bin/uvicorn app:app --reload --port 8000 &
API_PID=$!

cleanup() {
  kill "$API_PID" 2>/dev/null || true
  wait "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "API:      http://127.0.0.1:8000/api/docs"
echo "Frontend: http://127.0.0.1:5173"
cd frontend
npm run dev
