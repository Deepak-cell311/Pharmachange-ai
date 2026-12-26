# Single-service public portfolio demo. Local Compose remains the reference architecture.
FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production HOSTNAME=0.0.0.0 \
    BACKEND_URL=http://127.0.0.1:8000 REDIS_URL=redis://127.0.0.1:6379/0 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends redis-server ca-certificates libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --create-home appuser
COPY --from=web /usr/local/bin/node /usr/local/bin/node
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
RUN python -m app.ml
COPY --from=web --chown=appuser:appuser /web/.next/standalone /app/frontend
COPY --from=web --chown=appuser:appuser /web/.next/static /app/frontend/.next/static
COPY --from=web --chown=appuser:appuser /web/public /app/frontend/public
COPY scripts/start-hosted.sh /app/start-hosted.sh
RUN chmod +x /app/start-hosted.sh && chown -R appuser /app
USER appuser
EXPOSE 10000
CMD ["/app/start-hosted.sh"]
