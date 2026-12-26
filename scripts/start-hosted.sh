#!/usr/bin/env bash
set -Eeuo pipefail
: "${DATABASE_URL:?Set the private Neon PostgreSQL connection string}"
: "${SERVICE_SECRET:?Set a strong secret}"
: "${NEXTAUTH_SECRET:?Set a strong secret}"
if [[ "${DATABASE_URL}" != postgres* ]]; then echo "Hosted mode requires PostgreSQL" >&2; exit 1; fi
export NEXTAUTH_URL="${NEXTAUTH_URL:-${RENDER_EXTERNAL_URL:-}}"
: "${NEXTAUTH_URL:?Set the external URL}"
export PORT="${PORT:-10000}" HOSTNAME="0.0.0.0" DEMO_MODE="true" PUBLIC_DEMO_MODE="true"
redis-server --bind 127.0.0.1 --protected-mode yes --port 6379 --save '' --appendonly no --maxmemory 32mb --maxmemory-policy allkeys-lru &
REDIS_PID=$!
(cd /app/backend && exec uvicorn app.main:app --host 127.0.0.1 --port 8000) &
API_PID=$!
(cd /app/frontend && exec node server.js) &
WEB_PID=$!
cleanup(){ kill "$REDIS_PID" "$API_PID" "$WEB_PID" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 0' TERM INT
wait -n "$REDIS_PID" "$API_PID" "$WEB_PID"
exit 1
