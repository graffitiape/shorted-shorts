$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = "$ProjectRoot\backend\.venv\Scripts\python.exe"

if (-not (Test-Path $Python) -or -not (Test-Path "$ProjectRoot\frontend\dist\index.html")) {
  & "$PSScriptRoot\install.ps1"
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw "FFmpeg was not found. Install FFmpeg and restart Media Hub." }
if (-not (Get-Command codex -ErrorAction SilentlyContinue)) { Write-Warning "Codex CLI was not found. AI analysis will be unavailable." }

Push-Location "$ProjectRoot\backend"
& $Python -m app.preflight
& "$ProjectRoot\backend\.venv\Scripts\alembic.exe" upgrade head
$Worker = Start-Process -FilePath $Python -ArgumentList "-m", "app.worker.main" -PassThru -NoNewWindow
$Api = Start-Process -FilePath "$ProjectRoot\backend\.venv\Scripts\uvicorn.exe" -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000" -PassThru -NoNewWindow
Set-Content -Path "$ProjectRoot\data\media-hub-windows.pid" -Value "$($Worker.Id) $($Api.Id)"
$Url = "http://127.0.0.1:8000"
Write-Host "`nMedia Hub is running:`n`n$Url`n"
Start-Process $Url
try {
  Wait-Process -Id $Api.Id
} finally {
  Stop-Process -Id $Worker.Id -ErrorAction SilentlyContinue
  Stop-Process -Id $Api.Id -ErrorAction SilentlyContinue
  Remove-Item "$ProjectRoot\data\media-hub-windows.pid" -ErrorAction SilentlyContinue
  Pop-Location
}
