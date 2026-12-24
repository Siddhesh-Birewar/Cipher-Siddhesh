param(
    [switch]$Foreground
)

# Starts the isolated CIPHER FastAPI n8n staging server on 127.0.0.1:8011
# Production .env is NOT modified and production Supabase/channels are NOT used.
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$StagingEnv = Join-Path $RepoRoot ".env.n8n.staging"
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PidFile = Join-Path $RepoRoot "storage\n8n_staging.pid"

if (-not (Test-Path $StagingEnv)) {
    Write-Error "Missing .env.n8n.staging. Copy .env.n8n.staging.example and populate staging secrets first."
    exit 1
}
if (-not (Test-Path $VenvPython)) {
    Write-Error "Missing Python virtual environment at $VenvPython."
    exit 1
}

# Load staging variables into current process environment only (overrides .env)
Get-Content $StagingEnv | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) { return }
    $idx = $line.IndexOf("=")
    if ($idx -lt 1) { return }
    $key = $line.Substring(0, $idx).Trim()
    $val = $line.Substring($idx + 1).Trim()
    [Environment]::SetEnvironmentVariable($key, $val, "Process")
}

# Safety validations (never print secret values)
if ($env:N8N_ENABLED -ne "true") {
    Write-Error "Staging requires N8N_ENABLED=true inside .env.n8n.staging."
    exit 1
}
if ([string]::IsNullOrWhiteSpace($env:N8N_SERVICE_TOKEN) -or [string]::IsNullOrWhiteSpace($env:N8N_WEBHOOK_SIGNING_SECRET)) {
    Write-Error "Staging N8N_SERVICE_TOKEN and N8N_WEBHOOK_SIGNING_SECRET must be set in .env.n8n.staging."
    exit 1
}
if ($env:DATABASE_URL -match "supabase\.co") {
    Write-Error "Refusing to start staging against production Supabase database."
    exit 1
}

New-Item -ItemType Directory -Force -Path (Join-Path $RepoRoot "storage") | Out-Null
Write-Host "Starting CIPHER n8n Staging FastAPI on http://127.0.0.1:8011 (isolated SQLite + local private storage)..."

if ($Foreground) {
    & $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8011
} else {
    $proc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011" `
        -WorkingDirectory $RepoRoot `
        -PassThru `
        -WindowStyle Hidden

    $proc.Id | Out-File -FilePath $PidFile -Encoding ascii
    Write-Host "Staging server started (PID $($proc.Id)). Run scripts\stop_n8n_staging.ps1 to stop."
}
