@echo off
REM One-time setup for CivicFlow AI on Windows.
REM Needs: Docker Desktop (running), Python 3.11-3.13, Node.js 22.13+ (22.x LTS or newer supported LTS).
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo.
echo === CivicFlow AI setup ===

where docker >nul 2>nul || (echo [x] Docker not found. Install Docker Desktop and start it. & exit /b 1)
where npm >nul 2>nul || (echo [x] Node.js not found. Install Node.js 22.13 or newer supported LTS. & exit /b 1)

REM Pick a supported Python (3.13, 3.12 or 3.11)
set "PY="
for %%v in (3.13 3.12 3.11) do (
  if not defined PY (
    py -%%v -c "pass" >nul 2>nul && set "PY=py -%%v"
  )
)
if not defined PY set "PY=python"
echo Using Python: %PY%

echo.
echo [1/5] Starting PostgreSQL + PostGIS (Docker)...
docker compose up -d --wait || (echo [x] Could not start the database. Is Docker Desktop running? & exit /b 1)

echo.
echo [2/5] Creating Python environment and installing packages (first time: several minutes)...
cd backend
if not exist venv (%PY% -m venv venv || exit /b 1)
venv\Scripts\python -m pip install --upgrade pip >nul
venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu || exit /b 1
venv\Scripts\python -m pip install -r requirements.txt || exit /b 1

if not exist .env (
  copy .env.example .env >nul
  venv\Scripts\python -c "import secrets,pathlib; p=pathlib.Path('.env'); p.write_text(p.read_text().replace('change-me-to-a-long-random-string-of-32-chars', secrets.token_urlsafe(48)))"
  echo Created backend\.env
)

echo.
echo [3/5] Creating database tables...
venv\Scripts\python -m alembic upgrade head || exit /b 1

echo.
echo [4/5] Loading demo data...
venv\Scripts\python seed_demo.py || exit /b 1

echo.
echo [5/5] Installing frontend packages...
cd ..\frontend
call npm install || exit /b 1
cd ..

echo.
echo === Setup complete. Run start.bat to launch CivicFlow AI. ===
