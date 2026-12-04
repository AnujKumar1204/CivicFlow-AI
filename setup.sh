#!/usr/bin/env bash
# One-time setup for CivicFlow AI on macOS / Linux.
# Needs: Docker (running), Python 3.11-3.13, Node.js 22.13+ (22.x LTS or newer supported LTS).
set -euo pipefail
cd "$(dirname "$0")"

command -v docker >/dev/null || { echo "Docker not found. Install Docker and start it."; exit 1; }
command -v npm >/dev/null || { echo "Node.js not found. Install Node.js 22.13 or newer supported LTS."; exit 1; }
PY=""
for v in python3.13 python3.12 python3.11 python3; do
  if command -v "$v" >/dev/null; then PY="$v"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.11-3.13 not found."; exit 1; }
echo "Using Python: $($PY --version)"

echo "[1/5] Starting PostgreSQL + PostGIS (Docker)..."
docker compose up -d --wait

echo "[2/5] Creating Python environment and installing packages (first time: several minutes)..."
cd backend
[ -d venv ] || "$PY" -m venv venv
venv/bin/python -m pip install --upgrade pip >/dev/null
venv/bin/python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
venv/bin/python -m pip install -r requirements.txt
if [ ! -f .env ]; then
  cp .env.example .env
  venv/bin/python -c "import secrets,pathlib; p=pathlib.Path('.env'); p.write_text(p.read_text().replace('change-me-to-a-long-random-string-of-32-chars', secrets.token_urlsafe(48)))"
  echo "Created backend/.env"
fi

echo "[3/5] Creating database tables..."
venv/bin/python -m alembic upgrade head

echo "[4/5] Loading demo data..."
venv/bin/python seed_demo.py

echo "[5/5] Installing frontend packages..."
cd ../frontend
npm install
cd ..
echo "Setup complete. Run ./start.sh to launch CivicFlow AI."
