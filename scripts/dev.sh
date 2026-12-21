#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ ! -x "$PROJECT_ROOT/backend/.venv/bin/python" ]] || [[ ! -d "$PROJECT_ROOT/frontend/node_modules" ]]; then
  "$SCRIPT_DIR/install.sh"
fi

cleanup() {
  for process_id in "${API_PID:-}" "${WORKER_PID:-}" "${VITE_PID:-}"; do
    if [[ -n "$process_id" ]]; then
      kill "$process_id" 2>/dev/null || true
      wait "$process_id" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT INT TERM

cd "$PROJECT_ROOT/backend"
"$PROJECT_ROOT/backend/.venv/bin/alembic" upgrade head
"$PROJECT_ROOT/backend/.venv/bin/python" -m app.worker.main &
WORKER_PID=$!
"$PROJECT_ROOT/backend/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 --reload &
API_PID=$!

cd "$PROJECT_ROOT/frontend"
npm run dev &
VITE_PID=$!

echo "Development UI: http://127.0.0.1:5173"
echo "Local API:      http://127.0.0.1:8000"
wait "$API_PID" "$WORKER_PID" "$VITE_PID"
