# CIPHER Production FastAPI + Evidence Processing Container
FROM python:3.11.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    WHISPER_DOWNLOAD_DIR=/app/models/whisper

# Install Tesseract OCR (eng, hin, mar), ffmpeg/libgomp1 for Faster Whisper CPU INT8
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-hin \
    tesseract-ocr-mar \
    ffmpeg \
    libgomp1 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root runtime user
RUN groupadd --gid 10001 cipher && \
    useradd --uid 10001 --gid cipher --create-home --shell /bin/bash cipher

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=cipher:cipher app ./app
COPY --chown=cipher:cipher alembic ./alembic
COPY --chown=cipher:cipher alembic.ini ./alembic.ini

RUN mkdir -p /app/models/whisper /app/storage/media /app/storage/private_evidence /app/logs && \
    chown -R cipher:cipher /app

USER cipher

EXPOSE 8010

HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8010/health/ready', timeout=5)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010", "--proxy-headers", "--forwarded-allow-ips=127.0.0.1,172.16.0.0/12,10.0.0.0/8", "--timeout-keep-alive", "30"]
