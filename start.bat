@echo off
REM Starts the database, the API (port 8000) and the web app (port 5173).
cd /d "%~dp0"
docker compose up -d --wait || (echo [x] Database did not start. Is Docker Desktop running? & exit /b 1)
start "CivicFlow API" cmd /k call "%~dp0start-backend.bat"
start "CivicFlow Web" cmd /k call "%~dp0start-frontend.bat"
echo Waiting for the servers to start...
timeout /t 8 >nul
start http://localhost:5173
echo CivicFlow AI is running. Close the two server windows to stop it.
