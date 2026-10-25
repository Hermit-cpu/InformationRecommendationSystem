#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

BACKEND_PID=""
FRONTEND_PID=""
cleanup() {
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT

docker compose up -d db >/dev/null
cd backend
.venv/Scripts/python -m alembic upgrade head >/dev/null
.venv/Scripts/python -m app.cli create-local-user \
  --username e2e-reader --password e2e-password-1 --display-name "E2E Reader" >/dev/null
INFOSYS_DEV_INLINE_WORKER=true .venv/Scripts/python -m uvicorn app.main:app \
  --host 127.0.0.1 --port 8000 > /tmp/infosys-e2e-backend.log 2>&1 &
BACKEND_PID=$!
cd ../frontend
pnpm dev --host 127.0.0.1 > /tmp/infosys-e2e-frontend.log 2>&1 &
FRONTEND_PID=$!

for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1 \
    && curl -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

pnpm exec playwright test --config playwright.real.config.ts
