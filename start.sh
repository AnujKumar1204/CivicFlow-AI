#!/usr/bin/env bash
# Starts the database, the API (port 8000) and the web app (port 5173). Ctrl+C stops both servers.
set -euo pipefail
cd "$(dirname "$0")"
docker compose up -d --wait
(cd backend && venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
