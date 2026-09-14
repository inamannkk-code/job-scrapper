@echo off
echo ===================================================================
echo   Universal Job Scraper & Job Management Platform
echo   Deterministic Code First; AI as Optional Fallback
echo ===================================================================
echo.

setlocal enabledelayedexpansion
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

cd /d "%~dp0"

echo [1/3] Verifying Python and Node runtimes...
if not exist "backend\.venv\Scripts\python.exe" (
    echo Creating backend virtual environment with Python 3.11...
    cd backend
    uv venv --python 3.11
    uv pip install -r requirements.txt
    cd ..
)

echo [2/3] Initializing Database & Seed Records...
backend\.venv\Scripts\python.exe backend\app\seed.py

echo [3/3] Starting Backend (Port 8000) and Frontend (Port 3010)...
echo.
echo Starting FastAPI Backend server on http://localhost:8000
start "Job Scraper - Backend (FastAPI)" cmd /k "cd /d %~dp0\backend && .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload"

timeout /t 2 /nobreak >nul

echo Starting Next.js Frontend on http://localhost:3010
start "Job Scraper - Frontend (Next.js)" cmd /k "cd /d %~dp0\frontend && npm.cmd run dev"

timeout /t 3 /nobreak >nul

echo.
echo ===================================================================
echo   Application successfully started!
echo   - Web Console:   http://localhost:3010
echo   - API Swagger:   http://localhost:8000/docs
echo   - Extension API: http://localhost:8000/api/v1/extension/status
echo ===================================================================
echo.
pause
