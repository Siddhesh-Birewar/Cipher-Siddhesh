$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupDir = Join-Path $env:USERPROFILE ".cipher_backups\local_daily\$Stamp"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$N8nDb = Join-Path $env:USERPROFILE ".n8n\database.sqlite"
if (Test-Path $N8nDb) {
    Copy-Item $N8nDb (Join-Path $BackupDir "n8n_database.sqlite")
}
$N8nCfg = Join-Path $env:USERPROFILE ".n8n\config"
if (Test-Path $N8nCfg) {
    Copy-Item $N8nCfg (Join-Path $BackupDir "n8n_config.json")
}
$EnvFile = Join-Path $RepoRoot ".env"
if (Test-Path $EnvFile) {
    Copy-Item $EnvFile (Join-Path $BackupDir ".env.bak")
}

$WfDir = Join-Path $RepoRoot "docs\integrations\n8n\workflows\production"
if (Test-Path $WfDir) {
    Copy-Item -Recurse $WfDir (Join-Path $BackupDir "workflows_production")
}

Write-Host "Local CIPHER backup saved to: $BackupDir"
