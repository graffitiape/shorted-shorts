#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PID_FILE="$PROJECT_ROOT/data/media-hub.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "Media Hub is not running, or it was started in another terminal."
  exit 0
fi

read -r SHELL_PID WORKER_PID API_SERVER_PID < "$PID_FILE"
kill "$API_SERVER_PID" "$WORKER_PID" "$SHELL_PID" 2>/dev/null || true
rm -f "$PID_FILE"
echo "Media Hub stopped."
