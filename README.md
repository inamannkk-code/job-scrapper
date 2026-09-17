# Universal Job Scraper & Management Platform

A high-performance, enterprise-ready universal job scraping, deduplication, filtering, and job management platform.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-15+-black.svg?logo=next.js&logoColor=white)](https://nextjs.org/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5+-3178C6.svg?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An enterprise-grade, high-performance universal job scraping, deduplication, filtering, and management platform. Designed with a **"Deterministic Code First, AI Fallback"** architecture to crawl both known ATS platforms and custom corporate job boards with 100% autonomy.

Includes a companion **Chrome/Edge Manifest V3 Extension** for human-in-the-loop scraping that completely bypasses Cloudflare, Turnstile, and anti-bot protections using your legitimate browser session.

---

## Table of Contents

- [System Architecture](#system-architecture)
- [Key Features](#key-features)
- [Prerequisites](#prerequisites)
- [Local Setup Guide](#local-setup-guide)
  - [Method 1: One-Click Startup Scripts (Fastest)](#method-1-one-click-startup-scripts-fastest)
  - [Method 2: Manual Local Setup (Step-by-Step)](#method-2-manual-local-setup-step-by-step)
  - [Method 3: Full-Stack Docker Compose](#method-3-full-stack-docker-compose)
- [Companion Browser Extension Setup](#companion-browser-extension-setup)
- [Environment Configuration](#environment-configuration)
- [Running Tests](#running-tests)
- [Cloud / Azure Production Deployment](#cloud--azure-production-deployment)
- [Project Directory Structure](#project-directory-structure)
- [Troubleshooting & FAQ](#troubleshooting--faq)

---

## System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["Client & Ingestion Layer"]
        WebUI["Next.js 15 Web Console\n(:3010)"]
        BrowserExt["Chrome / Edge Extension\n(Human-in-the-loop / Bot Bypass)"]
    end

    subgraph APILayer ["Application & Routing Layer"]
        FastAPI["FastAPI Backend\n(:8000)"]
        Telemetry["TelemetryTracker\n(Real-Time Scrape Progress)"]
        CancelRegistry["Scrape Cancellation & Pause Registry"]
    end

    subgraph ScraperEngine ["Scraping & Extraction Engine"]
        ATS["ATS Adapters\n(Greenhouse, Lever, Ashby, Workday)"]
        Aggregators["Specialized Scrapers\n(ACCA Global, FindRemoteAccountingJobs)"]
        Generic["Generic Heuristic &\nSchema.org JSON-LD Scraper"]
        AIExtractor["AI Fallback Extractor\n(OpenRouter / Gemini / OpenAI)"]
        Hydrator["Description Hydration Service\n(Background Detail Extractor)"]
    end

    subgraph DataStorage ["Storage & Persistence"]
        DB[("Database\n(SQLite default / PostgreSQL)")]
        ExportStorage["Export Engine\n(Styled Excel .xlsx / RFC CSV)"]
    end

    WebUI -->|REST API| FastAPI
    BrowserExt -->|POST /api/v1/extension/ingest| FastAPI
    FastAPI --> Telemetry
    FastAPI --> CancelRegistry
    FastAPI --> ATS & Aggregators & Generic & Hydrator
    Generic -.->|Fallback if unstructured| AIExtractor
    ATS & Aggregators & Generic & Hydrator --> DB
    DB --> ExportStorage
```

---

## Key Features

- 🎯 **ATS Adapters & Custom Aggregators**: Out-of-the-box support for Greenhouse, Lever, Ashby, Workday, plus specialized scrapers for massive catalogs like **ACCA Global** (19,000+ jobs) and **FindRemoteAccountingJobs.com**.
- ⏯️ **Pause, Resume & Cancel Running Scrapes**: Real-time control directly from the UI to pause or terminate active crawler tasks at any moment.
- ⚡ **Real-Time Telemetry & Progress Bars**: Live streaming status showing current page, jobs fetched, duplicates detected, and extraction speed.
- 🛡️ **Anti-Bot Immunity via Chrome Extension**: Capture jobs from tough sites behind Cloudflare Turnstile or login walls using your browser's residential connection.
- 🧠 **Description Hydration Service**: Automatically fetches full markdown descriptions, salary bands, and clean company profiles in the background.
- 🧹 **Multi-Level Canonical Deduplication**: Prevents duplicate job entries across multiple sources using canonical hash matching.
- 📊 **Styled Excel & CSV Exports**: Instant export to beautiful, auto-formatted `.xlsx` spreadsheets (with colored status badges, currency formatting, and clickable URLs) or standard CSVs.
- 🤖 **Zero Mandatory AI Costs**: Runs 100% deterministically for free. Optional AI extraction (via OpenRouter free models, Google Gemini, or OpenAI) can be enabled if desired.

---

## Prerequisites

Before starting, ensure your system has the following installed:

| Tool | Minimum Version | Check Command | Download Link |
| :--- | :--- | :--- | :--- |
| **Python** | `3.11+` | `python --version` | [python.org](https://www.python.org/downloads/) |
| **Node.js** | `18.18+` or `20+` | `node -v` | [nodejs.org](https://nodejs.org/) |
| **npm** | `9+` | `npm -v` | Included with Node.js |
| **Git** | `2.30+` | `git --version` | [git-scm.com](https://git-scm.com/) |
| **Docker** *(Optional)* | `24+` | `docker --version` | [docker.com](https://www.docker.com/) |

> [!TIP]
> **No database installation is required for local setup!** The platform is pre-configured to use an asynchronous SQLite database (`sqlite+aiosqlite`) out of the box.

---

## Local Setup Guide

### Method 1: One-Click Startup Scripts (Fastest)

The easiest way to launch the entire platform (FastAPI backend + Next.js frontend + database initialization) is using the included launcher scripts:

#### On Windows (Command Prompt or PowerShell):
Double-click `start.bat` or run:
```cmd
start.bat
```
*Or using PowerShell:*
```powershell
.\start.ps1
```

#### On Linux or macOS:
Make the script executable and run:
```bash
chmod +x start.sh
./start.sh
```

**What the startup scripts do automatically:**
1. Creates a Python virtual environment (`.venv`) if one does not exist.
2. Installs all required backend Python dependencies and Playwright Chromium.
3. Initializes and seeds default job sources in the SQLite database.
4. Boots the **FastAPI Backend** on `http://localhost:8000`.
5. Boots the **Next.js Frontend** on `http://localhost:3010`.

---

### Method 2: Manual Local Setup (Step-by-Step)

If you prefer to configure and run the backend and frontend independently in separate terminal windows:

#### Step 1: Clone the Repository
```bash
git clone https://github.com/inamannkk-code/job-scrapper.git
cd job-scrapper
```

#### Step 2: Configure Environment Variables
Copy the sample environment file:
```bash
# On Windows (PowerShell):
Copy-Item .env.example .env

# On Linux/macOS:
cp .env.example .env
```
*(By default, `.env.example` is pre-configured to run locally with SQLite without needing any modifications!)*

#### Step 3: Set Up the Backend
Open a terminal in the `backend/` directory:

```bash
cd backend

# 1. Create a Python 3.11 virtual environment
python -m venv .venv

# 2. Activate the virtual environment
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Windows (CMD):
.\.venv\Scripts\activate.bat
# Linux / macOS:
source .venv/bin/activate

# 3. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 4. Install Playwright browser binaries (for JavaScript-heavy scraping)
playwright install chromium

# 5. Initialize & Seed Database
python app/seed.py

# 6. Start the FastAPI development server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend is now live at:
- **API Base**: `http://localhost:8000`
- **Interactive Swagger Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Alternative ReDoc Docs**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

#### Step 4: Set Up the Frontend
Open a second terminal in the `frontend/` directory:

```bash
cd frontend

# 1. Install Node dependencies
npm install

# 2. Start Next.js development server on port 3010
npm run dev
```

The web console is now live at:
- **Web App Dashboard**: [http://localhost:3010](http://localhost:3010)

---

### Method 3: Full-Stack Docker Compose

To run the full stack with PostgreSQL, Redis, Celery background workers, and Next.js containerized:

```bash
# 1. Copy environment configuration
cp .env.example .env

# 2. Build and launch all containers
docker compose up -d --build

# 3. Check container status
docker compose ps
```

Services started by Docker Compose:
- **Frontend**: `http://localhost:3010` (or `http://localhost:3000`)
- **Backend API**: `http://localhost:8010` (mapped to container port 8000)
- **PostgreSQL Database**: `localhost:5432`
- **Redis Cache & Broker**: `localhost:6379`
- **Celery Worker & Beat Scheduler**: Background task management

To view live container logs:
```bash
docker compose logs -f backend
```

To stop all containers:
```bash
docker compose down
```

---

## Companion Browser Extension Setup

The companion Chrome/Edge extension lets you scrape any page you are currently viewing in your browser, even if protected by Cloudflare Turnstile, CAPTCHAs, or login authentication.

### How to Install the Extension:

1. Open your Chromium-based browser (Google Chrome, Microsoft Edge, Brave, etc.).
2. Navigate to your browser's extension settings:
   - **Chrome / Brave**: `chrome://extensions`
   - **Edge**: `edge://extensions`
3. Toggle on **Developer mode** in the top-right corner.
4. Click the **"Load unpacked"** button in the top-left corner.
5. Select the `extension` folder from this repository:
   ```
   path/to/job-scrapper/extension
   ```
6. The **Universal Job Collector** (`💼`) icon will appear in your toolbar. Pin it!

### How to Use the Extension:
1. Ensure your local backend is running (`http://localhost:8000`).
2. Visit any job board, corporate careers page, or search results page (e.g. Greenhouse, Lever, ACCA Global, etc.).
3. Click the extension icon in your browser toolbar:
   - View detected jobs in the interactive preview checklist.
   - Click **[ Capture Selected Jobs ]** to ingest them into your local database.
   - You will see a confirmation toast: `✓ X new jobs added · Y duplicates`.
4. Open your dashboard at [http://localhost:3010](http://localhost:3010) to search, filter, and export the jobs!

---

## Environment Configuration

The application reads configuration from `.env` in the root directory (or environment variables in containers). Here is an overview of the key variables:

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | Environment mode (`development` or `production`). |
| `DATABASE_URL` | `sqlite+aiosqlite:///.../job_scraper.db` | Database connection URI (SQLite or PostgreSQL). |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL for task caching. |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Celery message broker URL. |
| `NEXT_PUBLIC_API_URL`| `http://localhost:8000/api/v1` | URL of the backend API used by the frontend. |
| `AI_PROVIDER` | `openrouter` | AI provider (`openrouter`, `gemini`, or `openai`). |
| `OPENROUTER_MODEL` | `openrouter/free` | Default free OpenRouter model for extraction fallbacks. |
| `GEMINI_API_KEY` | *(Optional)* | Google Gemini API key if using Gemini. |
| `OPENAI_API_KEY` | *(Optional)* | OpenAI API key if using GPT models. |
| `SECRET_KEY` | *(Insecure dev key)* | JWT secret key (must change in production!). |

---

## Running Tests

Automated tests are located in `backend/tests/`. You can run them using `pytest`:

```bash
cd backend

# Activate virtual environment
# Windows: .\.venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

# Run all test suites
pytest

# Run tests for specific scrapers or modules:
pytest tests/test_findremoteaccountingjobs.py
pytest tests/test_acca_scraper.py
pytest tests/test_extension_api.py
```

---

## Cloud / Azure Production Deployment

To deploy or update this project on an Azure Linux VM or any cloud VPS running Docker:

### 1. Initial Deployment
Clone the repo and run the deployment helper:
```bash
git clone https://github.com/inamannkk-code/job-scrapper.git ~/job-scrapper
cd ~/job-scrapper
chmod +x deploy-azure.sh
./deploy-azure.sh
```

### 2. Updating an Existing Deployment from GitHub
When new updates or bugfixes are pushed to GitHub, update the server cleanly:

```bash
cd ~/job-scrapper

# Step 1: Backup production .env if present
cp .env .env.backup 2>/dev/null || true

# Step 2: Fetch and reset to latest origin/main
git fetch origin main
git reset --hard origin/main
git clean -fd -e .env -e .env.backup -e *.db -e data/

# Step 3: Restore .env if needed
cp .env.backup .env 2>/dev/null || true

# Step 4: Rebuild and restart production containers
docker compose -f docker-compose.prod.yml up -d --build

# Step 5: Verify status
docker compose -f docker-compose.prod.yml ps
```

---

## Project Directory Structure

```text
job-scrapper/
├── backend/                        # FastAPI Backend Application
│   ├── app/
│   │   ├── api/v1/endpoints/       # REST API Endpoints (jobs, sources, extension, export, etc.)
│   │   ├── core/                   # Telemetry, Config, Cancellation Registry, AI Clients
│   │   ├── models/                 # SQLAlchemy DB Models (Job, Source, Folder, etc.)
│   │   ├── scrapers/               # Scraper Adapters (Generic, ACCA, FindRemote, ATS)
│   │   ├── services/               # Description Hydrator, Exporters, Deduplicator
│   │   └── seed.py                 # Initial database seeding script
│   ├── tests/                      # Automated test suite
│   ├── requirements.txt            # Python dependencies
│   └── Dockerfile                  # Backend production Dockerfile
├── frontend/                       # Next.js 15 Web Console
│   ├── src/
│   │   ├── app/                    # Next.js App Router (dashboard, jobs, sources, folders)
│   │   ├── components/             # Reusable UI components, tables, filters, modals
│   │   └── lib/                    # API client, utility functions
│   ├── package.json                # Node dependencies
│   └── Dockerfile                  # Frontend production Dockerfile
├── extension/                      # Manifest V3 Browser Extension
│   ├── background/                 # Service worker & message passing
│   ├── content/                    # Content scripts & DOM extractors
│   ├── popup/                      # Extension popup UI & controls
│   └── manifest.json               # Chrome Extension Manifest
├── docker-compose.yml              # Local multi-container development setup
├── docker-compose.prod.yml         # Production multi-container setup (with Caddy SSL)
├── start.bat                       # 1-Click Windows Command Prompt launcher
├── start.ps1                       # 1-Click Windows PowerShell launcher
├── start.sh                        # 1-Click Linux / macOS launcher
└── README.md                       # Main documentation
```

---

## Troubleshooting & FAQ

<details>
<summary><b>1. Port 8000 or 3010 is already in use</b></summary>

If port `8000` or `3010` is occupied by another process:
- **Windows**: Run `netstat -ano | findstr :8000` to find the PID, then terminate with `taskkill /PID <PID> /F`.
- **Linux/macOS**: Run `lsof -i :8000` to find the PID, then terminate with `kill -9 <PID>`.
- Or specify an alternative port:
  - Backend: `uvicorn app.main:app --port 8001`
  - Frontend: `npm run dev -- -p 3011`
</details>

<details>
<summary><b>2. Playwright says Chromium is missing</b></summary>

If a scrape fails with `Executable doesn't exist at .../chrome`, simply run:
```bash
# Inside your active Python virtual environment:
playwright install chromium
```
On Linux headless servers, also install OS-level libraries:
```bash
playwright install-deps chromium
```
</details>

<details>
<summary><b>3. Extension says "Disconnected" or fails to ingest</b></summary>

Ensure your FastAPI backend is running on `http://localhost:8000`. Test the connection by visiting [http://localhost:8000/api/v1/extension/status](http://localhost:8000/api/v1/extension/status) in your browser — it should return `{"status": "ready"}`.
</details>

<details>
<summary><b>4. How do I enable optional AI extraction?</b></summary>

By default, the scraper operates 100% deterministically without requiring any API keys. If you want AI enrichment for ambiguous layouts:
1. Add your key to `.env`:
   ```env
   AI_PROVIDER=gemini
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
2. Or use OpenAI:
   ```env
   AI_PROVIDER=openai
   OPENAI_API_KEY=your_openai_api_key_here
   ```
</details>

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
