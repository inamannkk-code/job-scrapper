#!/usr/bin/env bash
set -e

echo "==================================================================="
echo "  Universal Job Scraper & Job Management Platform"
echo "  Deterministic Code First; AI as Optional Fallback"
echo "==================================================================="

# 1. Setup backend
cd "$(dirname "$0")/backend"
if [ ! -d ".venv" ]; then
    echo "Setting up Python virtual environment..."
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    playwright install chromium
else
    source .venv/bin/activate
fi

# 2. Seed database
echo "Initializing & Seeding database..."
python app/seed.py

# 3. Start Backend
echo "Starting Backend on http://localhost:8000..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# 4. Start Frontend
cd ../frontend
echo "Starting Next.js Frontend on http://localhost:3010..."
npm run dev &
FRONTEND_PID=$!

trap "kill $BACKEND_PID $FRONTEND_PID" EXIT
wait
