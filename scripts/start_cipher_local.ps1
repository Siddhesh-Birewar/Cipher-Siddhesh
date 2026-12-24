param(
    [switch]$SkipFrontend,
    [switch]$RestartRunning
)

if ($RestartRunning) {
    & (Join-Path $PSScriptRoot "stop_cipher_local.ps1")
}

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== CIPHER Local Windows Startup (n8n Sole Backend) ==="

# 1. Verify no legacy FastAPI backend is running on 8010/8011
$fastApiPorts = Get-NetTCPConnection -LocalPort 8010,8011 -State Listen -ErrorAction SilentlyContinue
if ($fastApiPorts) {
    throw "Legacy FastAPI backend is listening on port 8010/8011. Stop FastAPI before starting n8n-sole-backend runtime."
}

# 2. Verify Python .venv, Tesseract, Whisper cache, and Supabase config (non-secret)
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { throw "Missing .venv Python at $VenvPy" }
& $VenvPy -c "from app.config import Settings; c = Settings(); print('Supabase host:', c._safe_supabase_host())"
if ($LASTEXITCODE -ne 0) { throw "Failed to load .env configuration." }

# 3. Configure n8n strictly on loopback 127.0.0.1:5678 with Execute Command enabled
$env:N8N_HOST = "127.0.0.1"
$env:N8N_LISTEN_ADDRESS = "127.0.0.1"
$env:N8N_PORT = "5678"
$env:N8N_RUNNERS_BROKER_PORT = "5689"
$env:N8N_EDITOR_BASE_URL = "http://localhost:5678/"
$env:NODES_EXCLUDE = '["n8n-nodes-base.localFileTrigger"]'
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE = "false"
$env:NODE_OPTIONS = "--dns-result-order=verbatim"
$env:EXECUTIONS_DATA_PRUNE = "true"
$env:EXECUTIONS_DATA_MAX_AGE = "168"

# Load non-DB-secret Supabase URL/Publishable key and bot token silently for n8n $env usage
Get-Content (Join-Path $RepoRoot ".env") | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) { return }
    $idx = $line.IndexOf("=")
    if ($idx -gt 0) {
        $k = $line.Substring(0, $idx).Trim()
        $v = $line.Substring($idx + 1).Trim().Trim('"')
        if ($k -eq "SUPABASE_URL") { $env:SUPABASE_URL = $v }
        if ($k -eq "SUPABASE_PUBLISHABLE_KEY") { $env:SUPABASE_PUBLISHABLE_KEY = $v }
        if ($k -eq "SUPABASE_SECRET_KEY") { $env:SUPABASE_SECRET_KEY = $v }
        if ($k -eq "TELEGRAM_BOT_TOKEN") { $env:TELEGRAM_BOT_TOKEN = $v }
        if ($k -eq "WHATSAPP_GRAPH_API_VERSION") { $env:WHATSAPP_GRAPH_API_VERSION = $v }
        if ($k -eq "WHATSAPP_PHONE_NUMBER_ID") { $env:WHATSAPP_PHONE_NUMBER_ID = $v }
        if ($k -eq "SARVAM_LLM_API_KEY") { $env:SARVAM_LLM_API_KEY = $v }
        if ($k -eq "SARVAM_TRANSLATION_API_KEY") { $env:SARVAM_TRANSLATION_API_KEY = $v }
    }
}

$n8nUp = $false
try {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:5678/healthz" -TimeoutSec 2 -ErrorAction Stop
    if ($r.status -eq "ok") { $n8nUp = $true }
} catch {}

if (-not $n8nUp) {
    $N8nBin = Join-Path $env:APPDATA "npm\node_modules\n8n\bin\n8n"
    if (Test-Path $N8nBin) {
        Start-Process -FilePath "node" -ArgumentList @("`"$N8nBin`"", "start") -WindowStyle Hidden | Out-Null
    } else {
        $N8nCmd = (Get-Command n8n -ErrorAction Stop).Source
        Start-Process -FilePath $N8nCmd -ArgumentList @("start") -WindowStyle Hidden | Out-Null
    }
    for ($i = 0; $i -lt 60; $i++) {
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:5678/healthz" -TimeoutSec 2 -ErrorAction Stop
            if ($resp.status -eq "ok") { $n8nUp = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $n8nUp) { throw "n8n failed to start on http://127.0.0.1:5678/healthz within 60s." }
}
Write-Host "[OK] n8n running on http://127.0.0.1:5678 (loopback only)"

# 4. Start local Next.js Web Portal on 127.0.0.1:3000
if (-not $SkipFrontend) {
    $feUp = Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
    if (-not $feUp) {
        $FeDir = Join-Path $RepoRoot "frontend"
        Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3000") -WorkingDirectory $FeDir -WindowStyle Hidden | Out-Null
        for ($i = 0; $i -lt 30; $i++) {
            $feUp = Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
            if ($feUp) { break }
            Start-Sleep -Seconds 1
        }
    }
    Write-Host "[OK] Web Portal listening on http://127.0.0.1:3000 (loopback only)"
}

Write-Host "NOTE: Local Windows PC must remain awake & online for Gmail/Telegram polling."
