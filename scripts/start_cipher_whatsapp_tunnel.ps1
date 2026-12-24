param(
    [switch]$Headless
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== CIPHER Restricted WhatsApp Webhook Gateway & Cloudflare Quick Tunnel ==="

# 1. Locate verified Python .venv and cloudflared
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    throw "Missing Python virtual environment at $VenvPy"
}
$CloudflaredCmd = Get-Command cloudflared -ErrorAction Stop

# 2. Verify local n8n is responding on 127.0.0.1:5678 (do not manage or terminate n8n)
try {
    $n8nHealth = Invoke-RestMethod -Uri "http://127.0.0.1:5678/healthz" -TimeoutSec 3 -ErrorAction Stop
    if ($n8nHealth.status -ne "ok") {
        throw "Unexpected n8n health status"
    }
} catch {
    throw "Local n8n is not responding on http://127.0.0.1:5678/healthz. Start n8n first via .\scripts\start_cipher_local.ps1."
}
Write-Host "[OK] Local n8n is healthy on http://127.0.0.1:5678"

# 3. Verify port 5679 is available
$port5679 = Get-NetTCPConnection -LocalPort 5679 -State Listen -ErrorAction SilentlyContinue
if ($port5679) {
    $pids = ($port5679 | Select-Object -ExpandProperty OwningProcess -Unique) -join ", "
    throw "Port 127.0.0.1:5679 is already in use by PID(s): $pids. Free port 5679 (ensure N8N_RUNNERS_BROKER_PORT is not 5679) before starting the gateway."
}

# 4. Check required local .env variables without revealing their values
$envMap = @{}
$envFile = Join-Path $RepoRoot ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#")) { return }
        $idx = $line.IndexOf("=")
        if ($idx -gt 0) {
            $k = $line.Substring(0, $idx).Trim()
            $v = $line.Substring($idx + 1).Trim().Trim('"')
            $envMap[$k] = $v
        }
    }
}
$hasVt = -not [string]::IsNullOrWhiteSpace($envMap["WHATSAPP_VERIFY_TOKEN"])
$hasSec = (-not [string]::IsNullOrWhiteSpace($envMap["META_APP_SECRET"])) -or (-not [string]::IsNullOrWhiteSpace($envMap["WHATSAPP_APP_SECRET"]))
$hasPid = -not [string]::IsNullOrWhiteSpace($envMap["WHATSAPP_PHONE_NUMBER_ID"])
if (-not $hasVt) {
    throw "WHATSAPP_VERIFY_TOKEN is missing or empty in .env"
}
Write-Host "[OK] Environment check: verify_token=$hasVt app_secret=$hasSec phone_id=$hasPid"

# 5. Start restricted Python WhatsApp webhook gateway on 127.0.0.1:5679
$gwProc = $null
$cfProc = $null
$cfLog = Join-Path $env:TEMP "cipher_whatsapp_cloudflared.log"
if (Test-Path $cfLog) { Remove-Item $cfLog -Force -ErrorAction SilentlyContinue }

try {
    $gwProc = Start-Process -FilePath $VenvPy -ArgumentList @("-m", "app.integrations.whatsapp_webhook_gateway") -WorkingDirectory $RepoRoot -WindowStyle Hidden -PassThru

    $gwReady = $false
    for ($i = 0; $i -lt 30; $i++) {
        if ($gwProc.HasExited) {
            throw "WhatsApp webhook gateway exited unexpectedly (code $($gwProc.ExitCode))."
        }
        try {
            $tcp = New-Object System.Net.Sockets.TcpClient
            $tcp.Connect("127.0.0.1", 5679)
            $tcp.Close()
            $gwReady = $true
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $gwReady) {
        throw "WhatsApp webhook gateway did not accept local connections on 127.0.0.1:5679 within 15s."
    }
    Write-Host "[OK] Restricted WhatsApp webhook gateway listening on http://127.0.0.1:5679 (PID $($gwProc.Id))"

    # 6. Start Cloudflare Quick Tunnel targeting ONLY 127.0.0.1:5679
    $cfProc = Start-Process -FilePath $CloudflaredCmd.Source -ArgumentList @("tunnel", "--url", "http://127.0.0.1:5679", "--no-autoupdate", "--logfile", $cfLog) -WorkingDirectory $RepoRoot -WindowStyle Hidden -PassThru

    $tunnelHost = $null
    for ($i = 0; $i -lt 45; $i++) {
        if ($cfProc.HasExited) {
            throw "cloudflared exited unexpectedly (code $($cfProc.ExitCode))."
        }
        if (Test-Path $cfLog) {
            $raw = Get-Content $cfLog -Raw -ErrorAction SilentlyContinue
            if ($raw -match "https://([a-z0-9-]+\.trycloudflare\.com)") {
                $tunnelHost = $matches[1]
                break
            }
        }
        Start-Sleep -Seconds 1
    }
    if (-not $tunnelHost) {
        throw "Timed out waiting for Cloudflare Quick Tunnel *.trycloudflare.com hostname."
    }

    $callbackUrl = "https://$tunnelHost/webhook/whatsapp"
    Write-Host "[OK] Cloudflare Quick Tunnel active (PID $($cfProc.Id))"
    Write-Host "Public WhatsApp Callback URL: $callbackUrl"
    Write-Host "NOTE: Quick Tunnel hostname is temporary and changes on restart. Press Ctrl+C to stop gateway & tunnel only (n8n remains untouched)."

    if ($Headless) {
        return
    }

    while (-not $gwProc.HasExited -and -not $cfProc.HasExited) {
        Start-Sleep -Seconds 2
    }
    throw "Gateway or Cloudflare Quick Tunnel stopped unexpectedly."
}
finally {
    if (-not $Headless) {
        Write-Host "`nStopping restricted WhatsApp gateway and Cloudflare Quick Tunnel..."
        if ($cfProc -and -not $cfProc.HasExited) {
            Stop-Process -Id $cfProc.Id -Force -ErrorAction SilentlyContinue
        }
        if ($gwProc -and -not $gwProc.HasExited) {
            Stop-Process -Id $gwProc.Id -Force -ErrorAction SilentlyContinue
        }
        Write-Host "Stopped gateway and tunnel. Main n8n process on 127.0.0.1:5678 preserved."
    }
}
