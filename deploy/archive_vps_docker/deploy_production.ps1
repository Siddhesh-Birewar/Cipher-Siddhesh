param(
    [string]$TargetHost = "",
    [string]$SshUser = "ubuntu",
    [string]$RemoteDir = "/opt/cipher",
    [switch]$ValidateOnly
)

$ErrorActionPreference = "Stop"

Write-Host "1. Validating canonical .env with CIPHER Settings.validate_environment_separation()..."
.\.venv\Scripts\python.exe -c "from app.config import Settings; c = Settings(); c.validate_environment_separation(); print('Config OK:', c.non_secret_startup_summary())"
if ($LASTEXITCODE -ne 0) { throw "Production configuration validation failed." }

Write-Host "2. Validating docker-compose.production.yml syntax..."
$env:N8N_DB_PASSWORD = if ($env:N8N_DB_PASSWORD) { $env:N8N_DB_PASSWORD } else { "placeholder-for-syntax-check" }
$env:N8N_ENCRYPTION_KEY = if ($env:N8N_ENCRYPTION_KEY) { $env:N8N_ENCRYPTION_KEY } else { "placeholder-for-syntax-check" }
$env:CIPHER_API_DOMAIN = if ($env:CIPHER_API_DOMAIN) { $env:CIPHER_API_DOMAIN } else { "api.example.invalid" }
docker compose -f docker-compose.production.yml config -q
if ($LASTEXITCODE -ne 0) { throw "docker-compose.production.yml validation failed." }

if ($ValidateOnly -or -not $TargetHost) {
    Write-Host "Preflight validation PASSED. Supply -TargetHost <VPS_IP_OR_HOST> when a persistent Linux VPS is provisioned."
    exit 0
}

Write-Host "3. Deploying to $SshUser@$TargetHost`:$RemoteDir via SSH (using local SSH key agent)..."
ssh "$SshUser@$TargetHost" "mkdir -p $RemoteDir"
scp Dockerfile docker-compose.production.yml Caddyfile requirements.txt alembic.ini "$SshUser@$TargetHost`:$RemoteDir/"
scp -r app alembic deploy "$SshUser@$TargetHost`:$RemoteDir/"
Write-Host "Files synced. Ensure .env and deploy/production/.env.infra exist on $TargetHost, then run: ssh $SshUser@$TargetHost 'cd $RemoteDir && bash deploy/production/deploy_linux.sh'"
