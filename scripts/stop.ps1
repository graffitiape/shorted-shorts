$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PidFile = "$ProjectRoot\data\media-hub-windows.pid"
if (Test-Path $PidFile) {
  $ProcessIds = (Get-Content $PidFile).Split(" ")
  foreach ($ProcessId in $ProcessIds) {
    Stop-Process -Id $ProcessId -ErrorAction SilentlyContinue
  }
  Remove-Item $PidFile -ErrorAction SilentlyContinue
}
Write-Host "Media Hub stopped."
