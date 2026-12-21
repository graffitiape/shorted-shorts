#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ -f "$PROJECT_ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$PROJECT_ROOT/.env"
  set +a
fi

APP_HOST="${HOST:-127.0.0.1}"
APP_PORT="${PORT:-8000}"

if [[ ! -x "$PROJECT_ROOT/backend/.venv/bin/python" ]] || [[ ! -f "$PROJECT_ROOT/frontend/dist/index.html" ]]; then
  "$SCRIPT_DIR/install.sh"
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "FFmpeg was not found. Install FFmpeg and restart Media Hub."
  exit 1
fi

if ! command -v codex >/dev/null 2>&1; then
  echo "Codex CLI was not found. AI analysis will be unavailable; manual clipping remains available."
else
  codex login status >/dev/null 2>&1 || echo "Codex authentication is required. Run: codex login"
fi

cd "$PROJECT_ROOT/backend"
"$PROJECT_ROOT/backend/.venv/bin/python" -m app.preflight
"$PROJECT_ROOT/backend/.venv/bin/alembic" upgrade head

cleanup() {
  for process_id in "${API_SERVER_PID:-}" "${WORKER_PID:-}"; do
    if [[ -n "$process_id" ]]; then
      kill "$process_id" 2>/dev/null || true
      wait "$process_id" 2>/dev/null || true
    fi
  done
  rm -f "$PROJECT_ROOT/data/media-hub.pid"
}
trap cleanup EXIT INT TERM

"$PROJECT_ROOT/backend/.venv/bin/python" -m app.worker.main &
WORKER_PID=$!

APP_URL="http://$APP_HOST:$APP_PORT"
echo
echo "Media Hub is running:"
echo
echo "$APP_URL"
echo

(
  sleep 1
  if command -v open >/dev/null 2>&1; then
    open "$APP_URL" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$APP_URL" >/dev/null 2>&1 || true
  fi
) &

"$PROJECT_ROOT/backend/.venv/bin/uvicorn" app.main:app --host "$APP_HOST" --port "$APP_PORT" &
API_SERVER_PID=$!
echo "$$ $WORKER_PID $API_SERVER_PID" > "$PROJECT_ROOT/data/media-hub.pid"
wait "$API_SERVER_PID"
