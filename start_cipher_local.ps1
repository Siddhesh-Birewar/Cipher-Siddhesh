<#
.SYNOPSIS
    Starts all local CIPHER services (PostgreSQL 16, OPA, Ollama, FastAPI, Vite) in separate windows.

.EXAMPLE
    .\start_cipher_local.ps1
    .\start_cipher_local.ps1 -OpenBrowser
#>
[CmdletBinding()]
param(
    [switch]$OpenBrowser
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location -LiteralPath $root
$pgBase = Join-Path $env:LOCALAPPDATA 'CIPHER-LocalPG16'
$pgExe = Join-Path $pgBase 'pgsql\bin\postgres.exe'
$pgData = Join-Path $pgBase 'data'
$opaExe = Join-Path $root 'app\policy\.bin\opa.exe'
$opaPolicies = Join-Path $root 'app\policy\policies'
$pythonExe = Join-Path $root '.venv\Scripts\python.exe'
$frontendDir = Join-Path $root 'cipher-frontend-portal'

function Test-LocalPort {
    param([int]$Port)
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $async = $tcp.BeginConnect('127.0.0.1', $Port, $null, $null)
        $connected = $async.AsyncWaitHandle.WaitOne(300, $false)
        if ($connected -and $tcp.Connected) {
            $tcp.EndConnect($async)
            $tcp.Close()
            return $true
        }
        $tcp.Close()
        return $false
    } catch {
        return $false
    }
}

function Wait-HttpHealth {
    param(
        [string]$Name,
        [string]$Url,
        [int]$TimeoutSeconds = 30
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                Write-Host "  [OK] $Name -> $Url ($($resp.StatusCode))" -ForegroundColor Green
                return $true
            }
        } catch {
            # retry
        }
        Start-Sleep -Milliseconds 700
    }
    Write-Host "  [WARN] $Name did not respond in ${TimeoutSeconds}s -> $Url" -ForegroundColor Yellow
    return $false
}

function Wait-Port {
    param(
        [string]$Name,
        [int]$Port,
        [int]$TimeoutSeconds = 25
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-LocalPort -Port $Port) {
            Write-Host "  [OK] $Name listening on 127.0.0.1:$Port" -ForegroundColor Green
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    Write-Host "  [WARN] $Name not listening on 127.0.0.1:$Port after ${TimeoutSeconds}s" -ForegroundColor Yellow
    return $false
}

Write-Host "`nStarting CIPHER Local Stack..." -ForegroundColor Cyan

# Pre-flight binary checks
foreach ($item in @(
    @{ Name = 'PostgreSQL 16'; Path = $pgExe },
    @{ Name = 'OPA'; Path = $opaExe },
    @{ Name = 'Python venv'; Path = $pythonExe },
    @{ Name = 'Frontend directory'; Path = $frontendDir }
)) {
    if (-not (Test-Path $item.Path)) {
        throw "$($item.Name) not found at: $($item.Path)"
    }
}

# 1. Isolated PostgreSQL 16 (127.0.0.1:55432)
if (Test-LocalPort -Port 55432) {
    Write-Host "  [SKIP] PostgreSQL 16 already running on 127.0.0.1:55432" -ForegroundColor DarkGray
} else {
    Write-Host "  [START] PostgreSQL 16 (127.0.0.1:55432)"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', @"
`$Host.UI.RawUI.WindowTitle = 'CIPHER - PostgreSQL 16 (55432)'
& '$pgExe' -D '$pgData' -h 127.0.0.1 -p 55432
"@
}

# 2. OPA Policy Server (127.0.0.1:8181)
# IMPORTANT: Use a relative path ('app\policy\policies') from $root so OPA mounts data.json
# at `data.cipher_config` rather than `data.C.cipher_config` on Windows.
if (Test-LocalPort -Port 8181) {
    Write-Host "  [SKIP] OPA already running on 127.0.0.1:8181" -ForegroundColor DarkGray
} else {
    Write-Host "  [START] OPA Policy Server (127.0.0.1:8181)"
    Start-Process powershell -WorkingDirectory $root -ArgumentList '-NoExit', '-Command', @"
`$Host.UI.RawUI.WindowTitle = 'CIPHER - OPA (8181)'
& '.\app\policy\.bin\opa.exe' run --server --addr 127.0.0.1:8181 app\policy\policies
"@
}

# 3. Ollama Local LLM Server (127.0.0.1:11434)
if (Test-LocalPort -Port 11434) {
    Write-Host "  [SKIP] Ollama already running on 127.0.0.1:11434" -ForegroundColor DarkGray
} else {
    Write-Host "  [START] Ollama (127.0.0.1:11434, OLLAMA_NUM_PARALLEL=1)"
    Start-Process powershell -WorkingDirectory $root -ArgumentList '-NoExit', '-Command', @"
`$Host.UI.RawUI.WindowTitle = 'CIPHER - Ollama (11434)'
`$env:OLLAMA_NUM_PARALLEL = '1'
`$env:OLLAMA_KEEP_ALIVE = '15m'
ollama serve
"@
}

# Wait for PostgreSQL before launching FastAPI
Wait-Port -Name 'PostgreSQL 16' -Port 55432 -TimeoutSeconds 25 | Out-Null

# 4. FastAPI Backend (127.0.0.1:8012)
if (Test-LocalPort -Port 8012) {
    Write-Host "  [SKIP] FastAPI already running on 127.0.0.1:8012" -ForegroundColor DarkGray
} else {
    Write-Host "  [START] FastAPI Backend (127.0.0.1:8012)"
    Start-Process powershell -WorkingDirectory $root -ArgumentList '-NoExit', '-Command', @"
`$Host.UI.RawUI.WindowTitle = 'CIPHER - FastAPI (8012)'
`$env:OLLAMA_NUM_PARALLEL = '1'
`$env:OLLAMA_NUM_CTX = '4096'
`$env:OLLAMA_TIMEOUT_SECONDS = '120'
`$env:APP_ENV = 'development'
`$env:AUTH_PROVIDER = 'local'
`$env:DATABASE_URL = 'postgresql+asyncpg://postgres:cipher_local_pg16@127.0.0.1:55432/cipher_local_app'
`$env:CHECKPOINT_DATABASE_URL = 'postgresql://postgres:cipher_local_pg16@127.0.0.1:55432/cipher_local_checkpoints'
`$env:SARVAM_LLM_ENABLED = 'false'
`$env:CASE_MEMORY_BACKEND = 'local'
`$env:OLLAMA_EMBED_KEEP_ALIVE = '0'
`$env:MASTER_RUNTIME = 'langgraph'
& '$pythonExe' -m uvicorn app.main:app --host 127.0.0.1 --port 8012
"@
}

# 5. Vite Frontend (127.0.0.1:5173)
if (Test-LocalPort -Port 5173) {
    Write-Host "  [SKIP] Vite Frontend already running on 127.0.0.1:5173" -ForegroundColor DarkGray
} else {
    Write-Host "  [START] Vite Frontend (127.0.0.1:5173)"
    Start-Process powershell -WorkingDirectory $frontendDir -ArgumentList '-NoExit', '-Command', @"
`$Host.UI.RawUI.WindowTitle = 'CIPHER - Vite Frontend (5173)'
`$env:CIPHER_BACKEND_ORIGIN = 'http://127.0.0.1:8012'
npm run dev -- --host 127.0.0.1 --port 5173
"@
}

Write-Host "`nWaiting for health checks..." -ForegroundColor Cyan
$okOpa = Wait-HttpHealth -Name 'OPA' -Url 'http://127.0.0.1:8181/health' -TimeoutSeconds 20
$okOllama = Wait-HttpHealth -Name 'Ollama' -Url 'http://127.0.0.1:11434/api/tags' -TimeoutSeconds 20
$okApi = Wait-HttpHealth -Name 'FastAPI' -Url 'http://127.0.0.1:8012/health' -TimeoutSeconds 45
$okUi = Wait-HttpHealth -Name 'Vite UI' -Url 'http://127.0.0.1:5173/' -TimeoutSeconds 25

Write-Host "`nCIPHER Local URLs:" -ForegroundColor Cyan
Write-Host "  Citizen Portal:        http://127.0.0.1:5173/#/portal/login"
Write-Host "  Admin Portal:          http://127.0.0.1:5173/#/admin/login"
Write-Host "  App Admin:             http://127.0.0.1:5173/#/app-admin"
Write-Host "  Developer Observatory: http://127.0.0.1:5173/#/developer/login"
Write-Host "  Backend API Docs:      http://127.0.0.1:8012/docs"

if ($OpenBrowser -and $okUi) {
    Start-Process 'http://127.0.0.1:5173/#/portal/login'
}
