# Universal Job Scraper & Management Platform

A high-performance, enterprise-ready universal job scraping, deduplication, filtering, and job management platform.

## Architectural Philosophy
> **"Deterministic code first; AI as an optional fallback/enrichment layer."**
The platform operates 100% autonomously without external LLM APIs using dedicated ATS adapters (Greenhouse, Lever, Ashby, Workday), Schema.org JSON-LD extraction, RSS feeds, and adaptive DOM heuristics. Optional OpenAI integration (`gpt-4o-mini`) can be enabled per-source or on-demand for ambiguous edge cases.

---

## Tech Stack
- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons, shadcn/ui.
- **Backend:** Python 3.11+, FastAPI (Async), Pydantic v2, SQLAlchemy 2.0 (Async), Alembic.
- **Task Queue & Caching:** Redis 7+, Celery & Beat Scheduler.
- **Scraping Engine:** Playwright, `httpx` (HTTP/2), `beautifulsoup4`, `lxml`, `html2text`.
- **Exporting:** `openpyxl` (styled Excel workbooks), RFC 4180 CSV.
- **AI Layer (Optional):** OpenAI Structured Outputs (`gpt-4o-mini`).

---

## Quickstart with Docker Compose

1. **Clone and setup environment:**
   ```bash
   cp .env.example .env
   ```

2. **Start all services:**
   ```bash
   docker-compose up -d --build
   ```

3. **Access Services:**
   - **Frontend App:** [http://localhost:3000](http://localhost:3000)
   - **FastAPI Documentation (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## Local Development (Without Docker)

### 1. Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

# Run DB Migrations
alembic upgrade head

# Start FastAPI server
uvicorn app.main:app --reload --port 8000

# Start Celery Worker (in a separate terminal)
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Start Celery Beat Scheduler (in a separate terminal)
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Features
- **Smart URL Analyzer:** Automatically detects ATS providers (Greenhouse, Lever, Ashby, Workday), JSON-LD schemas, and HTML structures.
- **Multi-Level Deduplication:** Canonical hashing (`normalized(company) + normalized(title) + normalized(location)`) with multi-source linking.
- **Boolean Search & Keyword Filtering:** Supports `AND`, `OR`, `NOT` keyword logic before saving to database.
- **Job Management:** Multi-select actions, favorites, folder categorizations, soft deletion to trash, and full-text search.
- **High-Fidelity Exporters:** Download formatted `.xlsx` (with auto-column widths, badge colors, styled headers) and `.csv`.
- **Scheduling & Health Monitoring:** Scheduled background scrapes with automatic backoff on HTTP 429/403 and source health alerts.
