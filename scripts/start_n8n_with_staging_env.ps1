param(
    [switch]$RestartRunning,
    [switch]$Foreground,
    [string]$WebhookUrl = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $RepoRoot ".env.n8n.staging"

if (-not (Test-Path $EnvFile)) {
    throw "Missing staging env file: $EnvFile"
}

$ServiceToken = ""
$HmacSecret = ""
Get-Content $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) { return }
    $idx = $line.IndexOf("=")
    if ($idx -gt 0) {
        $k = $line.Substring(0, $idx).Trim()
        $v = $line.Substring($idx + 1).Trim()
        if ($k -eq "N8N_SERVICE_TOKEN") { $ServiceToken = $v }
        if ($k -eq "N8N_WEBHOOK_SIGNING_SECRET") { $HmacSecret = $v }
    }
}

if ([string]::IsNullOrWhiteSpace($ServiceToken) -or [string]::IsNullOrWhiteSpace($HmacSecret)) {
    throw "N8N_SERVICE_TOKEN and N8N_WEBHOOK_SIGNING_SECRET must be set in .env.n8n.staging"
}

if ($RestartRunning) {
    Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object {
        $_.CommandLine -match "n8n\\bin\\n8n" -or $_.CommandLine -match "@n8n\\task-runner"
    } | ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
}

$env:NODE_FUNCTION_ALLOW_BUILTIN = "crypto"
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE = "false"
$env:CIPHER_N8N_SERVICE_TOKEN = $ServiceToken
$env:CIPHER_N8N_HMAC_SECRET = $HmacSecret
if (-not [string]::IsNullOrWhiteSpace($WebhookUrl)) {
    $env:N8N_WEBHOOK_URL = $WebhookUrl
    $env:N8N_PROXY_HOPS = "1"
    $env:N8N_EDITOR_BASE_URL = "http://localhost:5678/"
}

$N8nBin = Join-Path $env:APPDATA "npm\node_modules\n8n\bin\n8n"
if ($Foreground) {
    if (Test-Path $N8nBin) {
        & node $N8nBin start
    } else {
        $N8nCmd = (Get-Command n8n -ErrorAction Stop).Source
        & $N8nCmd start
    }
    exit $LASTEXITCODE
}
if (-not (Test-Path $N8nBin)) {
    $N8nBin = (Get-Command n8n -ErrorAction Stop).Source
    Start-Process -FilePath $N8nBin -ArgumentList @("start") -WindowStyle Hidden | Out-Null
} else {
    Start-Process -FilePath "node" -ArgumentList @("`"$N8nBin`"", "start") -WindowStyle Hidden | Out-Null
}

$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://localhost:5678/healthz" -Method Get -TimeoutSec 2
        if ($resp.status -eq "ok") {
            $ready = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

if (-not $ready) {
    throw "n8n did not become healthy on http://localhost:5678/healthz within 60s"
}

Write-Host "n8n started with staging environment variables (NODE_FUNCTION_ALLOW_BUILTIN=crypto, N8N_BLOCK_ENV_ACCESS_IN_NODE=false)."
