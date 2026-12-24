#!/usr/bin/env bash
set -euo pipefail

# CIPHER Linux VPS Production Deployment Script
# Requires .env (CIPHER app config) and deploy/production/.env.infra (Compose infra vars).

INFRA_ENV="${INFRA_ENV:-deploy/production/.env.infra}"

if [[ ! -f ".env" ]]; then
  echo "ERROR: .env missing. Populate production .env before deploying." >&2
  exit 1
fi
if [[ ! -f "$INFRA_ENV" ]]; then
  echo "ERROR: $INFRA_ENV missing. Copy deploy/production/n8n.env.example and set domain/keys." >&2
  exit 1
fi

docker compose --env-file "$INFRA_ENV" -f docker-compose.production.yml config -q
docker compose --env-file "$INFRA_ENV" -f docker-compose.production.yml build fastapi
docker compose --env-file "$INFRA_ENV" -f docker-compose.production.yml up -d

echo "Waiting for FastAPI readiness..."
for i in $(seq 1 30); do
  if docker exec cipher-fastapi python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8010/health/ready', timeout=5)" >/dev/null 2>&1; then
    echo "CIPHER FastAPI is READY."
    exit 0
  fi
  sleep 2
done

echo "ERROR: CIPHER FastAPI did not become ready within 60s." >&2
docker compose --env-file "$INFRA_ENV" -f docker-compose.production.yml logs --tail=50 fastapi
exit 1
