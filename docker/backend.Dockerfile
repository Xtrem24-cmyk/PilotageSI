# ---- Étape 1 : build du frontend ----
FROM node:22-alpine AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Étape 2 : image applicative ----
FROM python:3.13-slim AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PILOTAGESI_ENV=serveur \
    PILOTAGESI_HOST=0.0.0.0 \
    PILOTAGESI_PORT=8000 \
    PILOTAGESI_DATABASE_URL=sqlite+aiosqlite:////data/database/pilotagesi.db \
    PILOTAGESI_DATABASE_DIR=/data/database \
    PILOTAGESI_STORAGE_DIR=/data/storage \
    PILOTAGESI_SECRET_FILE=/data/.secret_key

WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY --from=frontend-build /build/dist /frontend/dist

RUN mkdir -p /data/database /data/storage/documents /data/storage/preuves \
             /data/storage/cartographies /data/storage/audits \
             /data/storage/exports /data/storage/backups

VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "/app"]
