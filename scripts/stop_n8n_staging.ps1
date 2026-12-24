# Stops the isolated CIPHER FastAPI n8n staging server.
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RepoRoot "storage\n8n_staging.pid"

if (Test-Path $PidFile) {
    $pidVal = (Get-Content $PidFile -Raw).Trim()
    if ($pidVal -match "^\d+$") {
        $proc = Get-Process -Id ([int]$pidVal) -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $proc.Id -Force
            Write-Host "Stopped CIPHER n8n staging server (PID $($proc.Id))."
        } else {
            Write-Host "Staging process PID $pidVal is no longer running."
        }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
} else {
    Write-Host "No staging PID file found at $PidFile."
}
