$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== CIPHER Local Runtime Status ==="

# 1. n8n health
try {
    $h = Invoke-RestMethod -Uri "http://127.0.0.1:5678/healthz" -TimeoutSec 3
    Write-Host "[OK] n8n (127.0.0.1:5678):" ($h | ConvertTo-Json -Compress)
} catch {
    Write-Host "[DOWN] n8n (127.0.0.1:5678)"
}

# 2. Frontend port 3000
$fe = Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
if ($fe) { Write-Host "[OK] Web Portal listening on 127.0.0.1:3000" } else { Write-Host "[DOWN] Web Portal (127.0.0.1:3000)" }

# 3. Ensure FastAPI is NOT running
$fa = Get-NetTCPConnection -LocalPort 8010,8011 -State Listen -ErrorAction SilentlyContinue
if ($fa) { Write-Host "[WARN] Legacy FastAPI port 8010/8011 is active!" } else { Write-Host "[OK] Legacy FastAPI backend is stopped (retired)." }

# 4. Tesseract + Whisper cache + Supabase connectivity
tesseract --list-langs 2>&1 | Select-String -Pattern "eng|hin|mar"
$whisperCache = Test-Path (Join-Path $RepoRoot "models\whisper")
Write-Host "Whisper cache present:" $whisperCache
& (Join-Path $RepoRoot ".venv\Scripts\python.exe") -c "
import asyncio
from app.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
c = Settings()
async def chk():
    e = create_async_engine(c.database_url, connect_args={'timeout': 10})
    async with e.connect() as conn:
        v = (await conn.execute(text('SELECT version_num FROM alembic_version'))).scalar_one()
        print('[OK] Supabase connected; alembic_version =', v)
    await e.dispose()
asyncio.run(chk())
"
