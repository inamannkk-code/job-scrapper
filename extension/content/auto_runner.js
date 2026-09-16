/**
 * Auto-Runner with On-Page Floating Controller:
 * Manages automated continuous capture, auto-pagination, and pause/resume.
 */

window.JobAutoRunner = {
  state: "IDLE", // IDLE, RUNNING, PAUSED, BLOCKED
  pageCount: 1,
  totalJobsCaptured: 0,
  seenJobUrls: new Set(),
  overlayEl: null,

  init: function () {
    if (document.getElementById("job-scraper-floating-runner")) return;
    this.createFloatingUI();
  },

  createFloatingUI: function () {
    const div = document.createElement("div");
    div.id = "job-scraper-floating-runner";
    div.style.cssText = `
      position: fixed;
      bottom: 24px;
      right: 24px;
      z-index: 999999;
      background: #0f172a;
      color: #f8fafc;
      padding: 12px 16px;
      border-radius: 12px;
      box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4), 0 8px 10px -6px rgba(0, 0, 0, 0.3);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 13px;
      border: 1px solid #334155;
      display: flex;
      flex-direction: column;
      gap: 8px;
      min-width: 240px;
      backdrop-filter: blur(8px);
      user-select: none;
    `;

    div.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <span style="font-weight: 700; color: #818cf8; display: flex; align-items: center; gap: 6px;">
          💼 Job Scraper Runner
        </span>
        <button id="js-runner-minimize" style="background: none; border: none; color: #94a3b8; cursor: pointer; font-size: 14px;">✕</button>
      </div>

      <div id="js-runner-status" style="font-size: 11px; color: #94a3b8;">
        Ready. Clear Cloudflare if needed, then click Play.
      </div>

      <div style="display: flex; justify-content: space-between; font-size: 11px; color: #cbd5e1; background: #1e293b; padding: 6px 10px; border-radius: 6px;">
        <span>Page: <strong id="js-runner-page">1</strong></span>
        <span>Captured: <strong id="js-runner-count" style="color: #4ade80;">0</strong></span>
      </div>

      <div style="display: flex; gap: 8px; margin-top: 4px;">
        <button id="js-runner-toggle-btn" style="
          flex: 1;
          padding: 7px 12px;
          background: #4f46e5;
          color: white;
          border: none;
          border-radius: 6px;
          font-weight: 600;
          cursor: pointer;
          font-size: 12px;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
        ">
          ▶ Start Auto-Scrape
        </button>
      </div>
    `;

    document.body.appendChild(div);
    this.overlayEl = div;

    // Attach listeners
    const toggleBtn = div.querySelector("#js-runner-toggle-btn");
    toggleBtn.addEventListener("click", () => {
      if (this.state === "RUNNING") {
        this.pause();
      } else {
        this.start();
      }
    });

    div.querySelector("#js-runner-minimize").addEventListener("click", () => {
      div.style.display = "none";
    });
  },

  updateUI: function (statusText) {
    if (!this.overlayEl) return;
    const statusEl = this.overlayEl.querySelector("#js-runner-status");
    const pageEl = this.overlayEl.querySelector("#js-runner-page");
    const countEl = this.overlayEl.querySelector("#js-runner-count");
    const toggleBtn = this.overlayEl.querySelector("#js-runner-toggle-btn");

    if (statusText) statusEl.innerText = statusText;
    if (pageEl) pageEl.innerText = this.pageCount;
    if (countEl) countEl.innerText = this.totalJobsCaptured;

    if (toggleBtn) {
      if (this.state === "RUNNING") {
        toggleBtn.innerHTML = "⏸ Pause Scraping";
        toggleBtn.style.background = "#f59e0b";
      } else {
        toggleBtn.innerHTML = "▶ Start Auto-Scrape";
        toggleBtn.style.background = "#4f46e5";
      }
    }
  },

  start: async function () {
    this.state = "RUNNING";
    this.updateUI("Scraping current page...");
    this.runLoop();
  },

  pause: function () {
    this.state = "PAUSED";
    this.updateUI("Paused by user.");
  },

  runLoop: async function () {
    while (this.state === "RUNNING") {
      // 1. Check if Cloudflare or Turnstile is blocking
      if (this.isCloudflarePresent()) {
        this.state = "BLOCKED";
        this.updateUI("⚠️ Cloudflare detected! Please verify checkmark, then click Play.");
        break;
      }

      // 2. Scrape jobs from current page
      this.updateUI(`Scraping jobs on Page ${this.pageCount}...`);
      const detection = window.JobPageDetector ? window.JobPageDetector.detect() : null;
      const jobs = detection?.jobs || [];

      // Filter previously seen jobs in this session
      const newJobs = jobs.filter(j => !this.seenJobUrls.has(j.job_url));
      newJobs.forEach(j => this.seenJobUrls.add(j.job_url));

      if (newJobs.length > 0) {
        this.updateUI(`Ingesting ${newJobs.length} new jobs...`);
        // Dispatch to background service worker
        await this.sendJobsToBackend({
          source: detection.source,
          capture_type: detection.page_type,
          jobs: newJobs
        });
        this.totalJobsCaptured += newJobs.length;
        this.updateUI(`✓ Added ${newJobs.length} jobs.`);
      }

      if (this.state !== "RUNNING") break;

      // 3. Auto-Advance Page / Scroll
      this.updateUI("Searching for next page / scroll...");
      const pagination = window.JobPaginator ? window.JobPaginator.detectPaginationType() : { type: "NONE" };

      if (pagination.type === "NONE") {
        this.state = "IDLE";
        this.updateUI(`Done! All pages scraped (${this.totalJobsCaptured} jobs).`);
        break;
      }

      this.updateUI(`Advancing via ${pagination.type}...`);
      const advanced = await window.JobPaginator.advance();
      if (!advanced) {
        this.state = "IDLE";
        this.updateUI(`Reached last page. Total: ${this.totalJobsCaptured} jobs.`);
        break;
      }

      this.pageCount++;
      this.updateUI(`Waiting for page ${this.pageCount} to stabilize...`);
      await this.sleep(2500); // Respectful rate limit delay
    }
  },

  isCloudflarePresent: function () {
    const text = document.body.innerText.toLowerCase();
    const title = document.title.toLowerCase();
    return title.includes("just a moment") ||
           title.includes("attention required") ||
           text.includes("verify you are human") ||
           text.includes("cloudflare ray id") ||
           Boolean(document.querySelector("#cf-challenge-running, #challenge-form"));
  },

  sendJobsToBackend: function (payload) {
    return new Promise((resolve) => {
      chrome.runtime.sendMessage({ type: "INGEST_JOBS", payload: payload }, (res) => {
        resolve(res);
      });
    });
  },

  sleep: function (ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
  }
};

// Initialize floating UI automatically on page load
if (document.readyState === "complete" || document.readyState === "interactive") {
  window.JobAutoRunner.init();
} else {
  window.addEventListener("DOMContentLoaded", () => window.JobAutoRunner.init());
}
