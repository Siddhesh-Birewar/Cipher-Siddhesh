$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RepoRoot "local_data\pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No PID file found at $PidFile. Nothing to stop."
    exit 0
}

$info = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($entry in @(
    @{ Name = "Backend"; ProcId = $info.backend_pid },
    @{ Name = "Frontend"; ProcId = $info.frontend_pid }
)) {
    $procId = $entry.ProcId
    if ($procId) {
        $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($p) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "[STOPPED] $($entry.Name) (PID $procId)"
        } else {
            Write-Host "[ALREADY STOPPED] $($entry.Name) (PID $procId)"
        }
    }
}

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "PID file cleaned up."
