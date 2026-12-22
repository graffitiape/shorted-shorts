$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
  throw "Python 3.12 or newer was not found."
}
py -3.12 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.12 or newer is required." }

if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js 22 or newer is required." }
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 22 ? 0 : 1)"
if ($LASTEXITCODE -ne 0) { throw "Node.js 22 or newer is required." }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw "FFmpeg was not found. Install FFmpeg and restart Media Hub." }
if (-not (Get-Command codex -ErrorAction SilentlyContinue) -and -not (Get-Command claude -ErrorAction SilentlyContinue)) { Write-Warning "Install Codex CLI or Claude Code for AI features. Manual clipping remains available." }

if (-not (Test-Path "$ProjectRoot\backend\.venv")) { py -3.12 -m venv "$ProjectRoot\backend\.venv" }
& "$ProjectRoot\backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$ProjectRoot\backend\.venv\Scripts\python.exe" -m pip install -e "$ProjectRoot\backend[dev]"
Push-Location "$ProjectRoot\frontend"
npm install
npm run build
Pop-Location
Push-Location "$ProjectRoot\backend"
& "$ProjectRoot\backend\.venv\Scripts\alembic.exe" upgrade head
Pop-Location
Write-Host "Media Hub installation is complete."
