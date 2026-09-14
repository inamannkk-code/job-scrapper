# PowerShell Startup Script for Universal Job Scraper Platform
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"

Write-Host "===================================================================" -ForegroundColor Cyan
Write-Host "  Universal Job Scraper & Job Management Platform" -ForegroundColor White
Write-Host "  Deterministic Code First; AI as Optional Fallback" -ForegroundColor Gray
Write-Host "===================================================================" -ForegroundColor Cyan

$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Seed Database
Write-Host "`n[1/2] Seeding initial database records..." -ForegroundColor Yellow
& "$root\backend\.venv\Scripts\python.exe" "$root\backend\app\seed.py"

# 2. Launch Backend and Frontend in separate jobs / windows
Write-Host "`n[2/2] Launching Backend and Frontend servers..." -ForegroundColor Yellow

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload"
Start-Sleep -Seconds 2

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm.cmd run dev"
Start-Sleep -Seconds 2

Write-Host "`n===================================================================" -ForegroundColor Green
Write-Host "  Platform is running live!" -ForegroundColor Green
Write-Host "  - Frontend Web UI:  http://localhost:3010" -ForegroundColor White
Write-Host "  - Backend Swagger:  http://localhost:8000/docs" -ForegroundColor White
Write-Host "  - Extension API:    http://localhost:8000/api/v1/extension/status" -ForegroundColor White
Write-Host "===================================================================" -ForegroundColor Green
