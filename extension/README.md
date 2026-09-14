# Universal Job Collector (Browser Extension)

A companion Chrome / Edge Manifest V3 browser extension for the **Job Scraper** platform. Designed to solve anti-bot and Cloudflare blocks by operating as a legitimate client-side capture agent with human-in-the-loop verification.

---

## Key Features

1. **Human-in-the-Loop Bot Immunity:** Operates inside your actual browser session on your residential connection. Solves Cloudflare Turnstile or login walls manually if they appear.
2. **Three-Tier Extraction Engine:**
   - **Level 1 (Structured):** Instant parsing of Schema.org `JobPosting` JSON-LD and known ATS DOM selectors (Greenhouse, Lever, Ashby, Workday).
   - **Level 2 (Generic DOM Cards):** Smart repeating-element card detection for search and listing pages without writing custom scrapers.
   - **Level 3 (AI Fallback):** Sends clean, compact text snippets (<3 KB) to your FastAPI backend AI service for unstructured edge cases.
3. **Dry-Run Inspection & Selective Capture:**
   - Interactive checkbox list of detected jobs.
   - Inspect raw JSON before submitting to your database.
4. **Offline Queue (`chrome.storage.local`):**
   - If your backend is temporarily down or unreachable, jobs are queued locally with badge notification.
   - One-click or automatic queue flushing once reconnected.
5. **Universal Ingestion Contract:**
   - Feeds directly into `POST /api/v1/extension/ingest`.
   - Uses the platform's multi-layer deduplication engine (`upsert_canonical_job`) and returns `✓ 3 new jobs added · 2 duplicates`.

---

## Installation in Chrome / Edge / Brave

1. Open your browser and navigate to:
   - **Chrome / Brave:** `chrome://extensions`
   - **Edge:** `edge://extensions`
2. Enable **"Developer mode"** (toggle in the top-right corner).
3. Click **"Load unpacked"** in the top-left corner.
4. Select the `extension` folder in this repository:
   ```
   c:\Users\inama\OneDrive\Tech Projects\Job Scraper\extension
   ```
5. The **Universal Job Collector** icon (`💼`) will appear in your browser toolbar. Pin it for easy access!

---

## Quickstart & Verification

1. Make sure your FastAPI backend is running:
   ```bash
   cd backend
   .venv\Scripts\activate
   uvicorn app.main:app --reload --port 8000
   ```
2. Click the extension icon. The status indicator should show `● Connected`.
3. Open any job board or company career page (e.g. any company's jobs on Greenhouse, Lever, Workday, or a job search site).
4. Click the extension icon:
   - Notice the detected strategy badge (e.g., `JSON-LD (Level 1)` or `Generic DOM (Level 2)`).
   - Review the detected jobs in the dry-run checklist.
   - Click **[ Capture Selected Jobs ]**.
   - You will see the confirmation toast: `✓ X new jobs added · Y duplicates`.
5. Open your Next.js dashboard (`http://localhost:3000`) and see the captured jobs immediately populated with company, title, location, and source attribution!

---

## API Contract

### Ingest Endpoint:
`POST /api/v1/extension/ingest`

**Request:**
```json
{
  "source": {
    "url": "https://example.com/jobs",
    "domain": "example.com"
  },
  "capture_type": "listing",
  "jobs": [
    {
      "title": "Senior Software Engineer",
      "company": "Example Inc",
      "location": "Remote",
      "description": "...",
      "salary": "$120k-$150k",
      "job_url": "https://example.com/job/123"
    }
  ]
}
```

**Response:**
```json
{
  "received": 1,
  "created": 1,
  "duplicates": 0,
  "failed": 0,
  "job_ids": [42],
  "message": "Processed 1 jobs: 1 created, 0 duplicates"
}
```
