#!/usr/bin/env bash
set -euo pipefail

echo "=== Container Status ==="
docker compose -f docker-compose.production.yml ps

echo "=== FastAPI /health/ready ==="
docker exec cipher-fastapi python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8010/health/ready', timeout=5).read().decode())"

echo "=== Tesseract Languages ==="
docker exec cipher-fastapi tesseract --list-langs

echo "=== n8n PostgreSQL ==="
docker exec cipher-n8n-postgres pg_isready -U "${N8N_DB_USER:-n8n}" -d "${N8N_DB_NAME:-n8n}"
