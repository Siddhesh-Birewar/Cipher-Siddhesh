param(
    [int]$BackendPort = 8012,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$LogDir = Join-Path $RepoRoot "local_data\logs"
$PidFile = Join-Path $RepoRoot "local_data\pids.json"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

# Ensure local-only AI & Case Memory isolation overrides host env
$env:OLLAMA_NUM_PARALLEL = "1"
$env:SARVAM_LLM_ENABLED = "false"
$env:CASE_MEMORY_BACKEND = "local"
$env:CASE_MEMORY_LOCAL_DB_PATH = Join-Path $RepoRoot "local_data\case_memory_local.sqlite3"

# 1. Check required files & services
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$OpaExe = Join-Path $RepoRoot "app\policy\.bin\opa.exe"
$CmDb = $env:CASE_MEMORY_LOCAL_DB_PATH
$FeDir = Join-Path $RepoRoot "cipher-frontend-portal"

if (-not (Test-Path $VenvPy)) { throw "Missing backend venv: $VenvPy" }
if (-not (Test-Path $OpaExe)) { throw "Missing OPA binary: $OpaExe" }
if (-not (Test-Path $CmDb)) { throw "Missing local Case Memory SQLite DB: $CmDb" }
if (-not (Test-Path (Join-Path $FeDir "node_modules"))) { throw "Missing frontend node_modules under $FeDir" }

# 2. Verify Ollama is reachable
try {
    $tags = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 5
    $names = ($tags.models | ForEach-Object { $_.name }) -join ", "
    Write-Host "[OK] Ollama reachable. Models: $names"
} catch {
    Write-Warning "Ollama not reachable on http://127.0.0.1:11434"
}

# 3. Check port conflicts
foreach ($p in @($BackendPort, $FrontendPort)) {
    $busy = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        throw "Port $p is already in use. Stop existing process or run scripts\stop_cipher_hybrid.ps1 first."
    }
}

# 4. Start FastAPI backend on loopback
$BeOut = Join-Path $LogDir "backend.out.log"
$BeErr = Join-Path $LogDir "backend.err.log"
$beProc = Start-Process -FilePath $VenvPy `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput $BeOut `
    -RedirectStandardError $BeErr `
    -PassThru -WindowStyle Hidden

# 5. Start cipher-frontend-portal Vite dev server on loopback
$FeOut = Join-Path $LogDir "frontend.out.log"
$FeErr = Join-Path $LogDir "frontend.err.log"
$feProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "$FrontendPort") `
    -WorkingDirectory $FeDir `
    -RedirectStandardOutput $FeOut `
    -RedirectStandardError $FeErr `
    -PassThru -WindowStyle Hidden

@{
    backend_pid = $beProc.Id
    backend_port = $BackendPort
    frontend_pid = $feProc.Id
    frontend_port = $FrontendPort
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# 6. Wait for frontend & backend readiness
Start-Sleep -Seconds 3
Write-Host "Backend URL : http://127.0.0.1:$BackendPort (PID $($beProc.Id))"
Write-Host "Frontend URL: http://127.0.0.1:$FrontendPort (PID $($feProc.Id))"
Write-Host "Logs        : $LogDir"
Write-Host "Stop command: .\scripts\stop_cipher_hybrid.ps1"
