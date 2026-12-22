#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3.12 or newer was not found."
  exit 1
fi

"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' || {
  echo "Python 3.12 or newer is required."
  exit 1
}

if ! command -v node >/dev/null 2>&1 || ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)'; then
  echo "Node.js 22 or newer is required."
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "FFmpeg was not found. Install FFmpeg and restart Media Hub."
  exit 1
fi

if ! command -v codex >/dev/null 2>&1 && ! command -v claude >/dev/null 2>&1; then
  echo "Warning: Install Codex CLI or Claude Code for AI features. Manual clipping will work, but AI analysis will be unavailable."
fi

if [[ ! -d "$PROJECT_ROOT/backend/.venv" ]]; then
  "$PYTHON_BIN" -m venv "$PROJECT_ROOT/backend/.venv"
fi

"$PROJECT_ROOT/backend/.venv/bin/python" -m pip install --upgrade pip
"$PROJECT_ROOT/backend/.venv/bin/python" -m pip install -e "$PROJECT_ROOT/backend[dev]"

cd "$PROJECT_ROOT/frontend"
npm install
npm run build

cd "$PROJECT_ROOT/backend"
"$PROJECT_ROOT/backend/.venv/bin/alembic" upgrade head

echo "Media Hub installation is complete."
