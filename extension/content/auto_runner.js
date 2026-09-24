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
  sourceId: null,
  customSourceName: null,
  targetPageLimit: 1000,
  maxJobsTarget: 200,
  category: "all",
  keywords: [],
  STORAGE_KEY: "job_auto_runner_state",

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
      background: linear-gradient(145deg, #0f172a 0%, #1e293b 100%);
      color: #f8fafc;
      padding: 14px 16px;
      border-radius: 14px;
      box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.5), 0 8px 10px -6px rgba(0, 0, 0, 0.4);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 13px;
      border: 1px solid #334155;
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-width: 295px;
      max-width: 340px;
      backdrop-filter: blur(12px);
      user-select: none;
    `;

    const sourceDisplay = this.customSourceName ? ` • ${this.customSourceName}` : "";
    const filterTag = (this.keywords && this.keywords.length > 0)
      ? this.keywords.join(", ")
      : (this.category !== "all" ? this.category : "All Roles");

    div.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <span style="font-weight: 800; color: #818cf8; display: flex; align-items: center; gap: 6px; font-size: 13px;">
          <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #10b981; box-shadow: 0 0 8px #10b981;"></span>
          💼 Job Scraper Runner<small style="color: #94a3b8; font-weight: normal; font-size: 11px;">${sourceDisplay}</small>
        </span>
        <button id="js-runner-minimize" title="Close runner" style="background: rgba(255,255,255,0.1); border: none; color: #94a3b8; cursor: pointer; font-size: 13px; width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center;">✕</button>
      </div>

      <div id="js-runner-filter-pill" style="font-size: 10px; font-weight: 700; color: #38bdf8; background: rgba(56, 189, 248, 0.1); border: 1px solid rgba(56, 189, 248, 0.3); padding: 3px 8px; border-radius: 12px; display: inline-flex; align-items: center; gap: 4px; width: fit-content;">
        🏷️ Filter: ${filterTag}
      </div>

      <div id="js-runner-status" style="font-size: 11px; color: #cbd5e1; line-height: 1.4; background: rgba(15, 23, 42, 0.6); padding: 6px 10px; border-radius: 6px; border: 1px solid #334155;">
        Ready. Clear Cloudflare if needed, then click Play.
      </div>

      <div style="display: flex; justify-content: space-between; font-size: 11px; color: #cbd5e1; background: #0f172a; padding: 6px 12px; border-radius: 6px; border: 1px solid #334155;">
        <span>Page: <strong id="js-runner-page" style="color: #38bdf8;">${this.pageCount}</strong></span>
        <span>Captured: <strong id="js-runner-count" style="color: #4ade80;">${this.totalJobsCaptured}</strong> / <strong id="js-runner-target-label" style="color: #818cf8;">${this.maxJobsTarget}</strong></span>
      </div>

      <div style="display: flex; align-items: center; justify-content: space-between; font-size: 11px; color: #94a3b8; background: #0f172a; padding: 4px 12px; border-radius: 6px; border: 1px solid #334155;">
        <span>🎯 Target Jobs:</span>
        <input id="js-runner-target-input" type="number" min="1" max="10000" value="${this.maxJobsTarget}" style="
          width: 65px;
          background: #1e293b;
          border: 1px solid #475569;
          color: #f8fafc;
          border-radius: 4px;
          padding: 2px 6px;
          font-size: 11px;
          text-align: right;
        ">
      </div>

      <div style="display: flex; gap: 8px; margin-top: 2px;">
        <button id="js-runner-toggle-btn" style="
          flex: 1;
          padding: 8px 12px;
          background: linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%);
          color: white;
          border: none;
          border-radius: 8px;
          font-weight: 700;
          cursor: pointer;
          font-size: 12px;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          box-shadow: 0 4px 12px rgba(79, 70, 229, 0.4);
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

    const targetInput = div.querySelector("#js-runner-target-input");
    if (targetInput) {
      targetInput.addEventListener("change", (e) => {
        const val = parseInt(e.target.value, 10);
        if (!isNaN(val) && val > 0) {
          this.maxJobsTarget = val;
          const targetLabel = div.querySelector("#js-runner-target-label");
          if (targetLabel) targetLabel.innerText = this.maxJobsTarget;
          this.saveState(this.state === "RUNNING");
        }
      });
    }

    div.querySelector("#js-runner-minimize").addEventListener("click", () => {
      this.pause();
      div.style.display = "none";
    });
  },

  updateUI: function (statusText) {
    if (!this.overlayEl) return;
    const statusEl = this.overlayEl.querySelector("#js-runner-status");
    const pageEl = this.overlayEl.querySelector("#js-runner-page");
    const countEl = this.overlayEl.querySelector("#js-runner-count");
    const targetLabel = this.overlayEl.querySelector("#js-runner-target-label");
    const toggleBtn = this.overlayEl.querySelector("#js-runner-toggle-btn");

    if (statusText) statusEl.innerText = statusText;
    if (pageEl) pageEl.innerText = this.pageCount;
    if (countEl) countEl.innerText = this.totalJobsCaptured;
    if (targetLabel) targetLabel.innerText = this.maxJobsTarget;

    if (toggleBtn) {
      if (this.state === "RUNNING") {
        toggleBtn.innerText = "⏸ Pause Scraping";
        toggleBtn.style.background = "#f59e0b";
      } else if (this.state === "PAUSED") {
        toggleBtn.innerText = "▶ Resume Auto-Scrape";
        toggleBtn.style.background = "linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%)";
      } else {
        toggleBtn.innerText = "▶ Start Auto-Scrape";
        toggleBtn.style.background = "linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%)";
      }
    }
  },

  matchesKeywordFilter: function (job) {
    const kwList = [...(this.keywords || [])];
    if (this.category === "tax_accounting") kwList.push("tax", "accounting", "cpa", "accountant", "bookkeeper", "audit");
    else if (this.category === "finance") kwList.push("finance", "financial", "banking", "treasury", "analyst");
    else if (this.category === "audit") kwList.push("audit", "auditor", "compliance", "risk");
    else if (this.category === "tech") kwList.push("software", "developer", "engineer", "tech");
    else if (this.category === "data") kwList.push("data", "analytics", "sql", "bi");

    if (kwList.length === 0) return true;

    const text = `${job.title || ""} ${job.company || ""} ${job.location || ""} ${job.description || ""}`.toLowerCase();
    return kwList.some(kw => text.includes(kw.toLowerCase()));
  },

  saveState: async function (isRunning) {
    const stateObj = {
      state: this.state,
      pageCount: this.pageCount,
      totalJobsCaptured: this.totalJobsCaptured,
      seenJobUrls: Array.from(this.seenJobUrls),
      sourceId: this.sourceId,
      customSourceName: this.customSourceName,
      targetPageLimit: this.targetPageLimit,
      maxJobsTarget: this.maxJobsTarget,
      category: this.category,
      keywords: this.keywords,
      host: window.location.hostname,
      domain: window.location.hostname,
      active: isRunning,
      updatedAt: Date.now()
    };
    await chrome.storage.local.set({ [this.STORAGE_KEY]: stateObj });
  },

  checkAndResumeSession: async function () {
    try {
      const data = await chrome.storage.local.get([this.STORAGE_KEY]);
      const saved = data[this.STORAGE_KEY];

      // ONLY restore if runner was active ON THIS EXACT DOMAIN
      if (saved && (saved.active || saved.state === "RUNNING") && (saved.domain === window.location.hostname || saved.host === window.location.hostname)) {
        this.pageCount = saved.pageCount || 1;
        this.totalJobsCaptured = saved.totalJobsCaptured || 0;
        this.seenJobUrls = new Set(saved.seenJobUrls || []);
        this.sourceId = saved.sourceId || null;
        this.customSourceName = saved.customSourceName || null;
        this.targetPageLimit = saved.targetPageLimit || 1000;
        this.maxJobsTarget = saved.maxJobsTarget || 200;
        this.category = saved.category || "all";
        this.keywords = saved.keywords || [];

        this.init();
        if (this.overlayEl) this.overlayEl.style.display = "flex";
        this.state = "RUNNING";
        this.updateUI(`Resuming Page ${this.pageCount}...`);

        // Wait for dynamic DOM items to stabilize before resuming scraping
        setTimeout(() => {
          this.runLoop();
        }, 1500);
      }
    } catch (err) {
      console.warn("Could not check auto-runner session:", err);
    }
  },

  start: async function (options = {}) {
    if (options && options.sourceId) this.sourceId = options.sourceId;
    if (options && options.customSourceName) this.customSourceName = options.customSourceName;
    if (options && options.targetPageLimit) this.targetPageLimit = options.targetPageLimit;
    if (options && options.maxJobsTarget) this.maxJobsTarget = options.maxJobsTarget;
    if (options && options.category) this.category = options.category;
    if (options && options.keywords) this.keywords = options.keywords;

    this.lastJobCapturedTime = Date.now();
    this.init();
    if (this.overlayEl) this.overlayEl.style.display = "flex";
    this.state = "RUNNING";
    await this.saveState(true);
    this.updateUI(`Starting Auto-Scrape on Page ${this.pageCount}...`);
    this.runLoop();
  },

  pause: async function () {
    this.state = "PAUSED";
    await this.saveState(false);
    this.updateUI("Paused by user.");
  },

  runLoop: async function () {
    if (!this.lastJobCapturedTime) {
      this.lastJobCapturedTime = Date.now();
    }

    while (this.state === "RUNNING") {
      // 1. Check if Cloudflare or Turnstile is blocking
      if (this.isCloudflarePresent()) {
        this.state = "BLOCKED";
        await this.saveState(false);
        this.updateUI("⚠️ Cloudflare challenge! Please complete verification, then click Resume.");
        break;
      }

      // Check if target jobs count has been reached
      if (this.totalJobsCaptured >= this.maxJobsTarget) {
        this.state = "IDLE";
        await this.saveState(false);
        this.updateUI(`🎯 Target reached: ${this.totalJobsCaptured} jobs captured! Done.`);
        break;
      }

      let capturedThisBatch = 0;

      // 2. Check if this page is a Split-View (Master-Detail layout)
      const isSplit = this.isSplitViewLayout();
      if (isSplit) {
        this.updateUI(`Split-View detected! Scraping cards on left & details on right...`);
        const rawSplitJobs = await this.scrapeSplitView();
        const splitJobs = rawSplitJobs.filter(j => this.matchesKeywordFilter(j));

        if (splitJobs.length > 0) {
          capturedThisBatch = splitJobs.length;
          this.lastJobCapturedTime = Date.now();
          this.updateUI(`Ingesting ${splitJobs.length} split-view jobs...`);
          await this.sendJobsToBackend({
            source: { url: window.location.href, domain: window.location.hostname },
            capture_type: "split_view",
            jobs: splitJobs,
            source_id: this.sourceId,
            custom_source_name: this.customSourceName
          });
          this.totalJobsCaptured += splitJobs.length;
          this.updateUI(`✓ Added ${splitJobs.length} jobs (Total: ${this.totalJobsCaptured}/${this.maxJobsTarget}).`);
        } else {
          this.updateUI(`No new matching split-view jobs on Page ${this.pageCount}. Checking next page/scroll...`);
        }
      } else {
        // 3. Regular Card Scrape
        this.updateUI(`Scraping jobs on Page ${this.pageCount}...`);
        const detection = window.JobPageDetector ? window.JobPageDetector.detect() : null;
        const jobs = detection?.jobs || [];

        const newJobs = jobs
          .filter(j => !this.seenJobUrls.has(j.job_url))
          .filter(j => this.matchesKeywordFilter(j));

        newJobs.forEach(j => this.seenJobUrls.add(j.job_url));

        if (newJobs.length > 0) {
          capturedThisBatch = newJobs.length;
          this.lastJobCapturedTime = Date.now();
          this.updateUI(`Enriching descriptions for ${newJobs.length} jobs...`);
          await this.enrichMissingDescriptions(newJobs);

          if (this.state !== "RUNNING") break;

          this.updateUI(`Ingesting ${newJobs.length} jobs to database...`);
          await this.sendJobsToBackend({
            source: detection.source,
            capture_type: detection.page_type,
            jobs: newJobs,
            source_id: this.sourceId,
            custom_source_name: this.customSourceName
          });

          this.totalJobsCaptured += newJobs.length;
          this.updateUI(`✓ Added ${newJobs.length} jobs (Total: ${this.totalJobsCaptured}/${this.maxJobsTarget}).`);
        } else {
          // Fallback to AI Smart Extract & Site Script Learning when standard extractions fail
          this.updateUI(`Standard crawler found 0 jobs on Page ${this.pageCount}. Invoking AI Smart Extract & Script Generator...`);
          const aiJob = await this.triggerAIExtract();

          if (aiJob && !this.seenJobUrls.has(aiJob.job_url) && this.matchesKeywordFilter(aiJob)) {
            capturedThisBatch = 1;
            this.lastJobCapturedTime = Date.now();
            this.seenJobUrls.add(aiJob.job_url);
            await this.sendJobsToBackend({
              source: { url: window.location.href, domain: window.location.hostname },
              capture_type: "ai_smart_extract",
              jobs: [aiJob],
              source_id: this.sourceId,
              custom_source_name: this.customSourceName
            });

            this.totalJobsCaptured += 1;
            this.updateUI(`🤖 AI Extracted 1 job & learned new script selectors for ${window.location.hostname}! (Total: ${this.totalJobsCaptured}/${this.maxJobsTarget}).`);
          } else {
            this.updateUI(`No new matching jobs on Page ${this.pageCount}. Checking next page...`);
          }
        }
      }

      await this.saveState(true);

      if (this.state !== "RUNNING") break;

      // 4. Check if target jobs reached
      if (this.totalJobsCaptured >= this.maxJobsTarget) {
        this.state = "IDLE";
        await this.saveState(false);
        this.updateUI(`🎯 Target reached: ${this.totalJobsCaptured} jobs captured! Done.`);
        break;
      }

      // 5. Check 2-Minute No-New-Jobs Timeout for Infinite Scroll / Finished Pages
      if (capturedThisBatch === 0) {
        const idleMs = Date.now() - (this.lastJobCapturedTime || Date.now());
        if (idleMs >= 120000) {
          this.state = "IDLE";
          await this.saveState(false);
          this.updateUI(`✓ Completed harvest! No new jobs found for >2 minutes (${this.totalJobsCaptured} total jobs captured).`);
          break;
        } else {
          const remainingSec = Math.ceil((120000 - idleMs) / 1000);
          this.updateUI(`Scrolling... No new jobs for ${Math.round(idleMs / 1000)}s (auto-stop in ${remainingSec}s)`);
        }
      }

      // 6. Check page limit (supports up to 1000 pages)
      if (this.pageCount >= this.targetPageLimit) {
        this.state = "IDLE";
        await this.saveState(false);
        this.updateUI(`Reached target limit (${this.targetPageLimit} pages). Done!`);
        break;
      }

      // 7. Auto-Advance Page (1..1000, Load More, Infinite Scroll)
      const pagination = window.JobPaginator ? window.JobPaginator.detectPaginationType() : { type: "NONE" };

      if (pagination.type === "NONE") {
        this.state = "IDLE";
        await this.saveState(false);
        this.updateUI(`All pages completed! Total: ${this.totalJobsCaptured} jobs.`);
        break;
      }

      this.pageCount++;
      // Crucial: Persist state with next pageCount BEFORE triggering navigation
      await this.saveState(true);

      this.updateUI(`Advancing via ${pagination.type}...`);
      const advanced = await window.JobPaginator.advance();
      if (!advanced) {
        this.state = "IDLE";
        await this.saveState(false);
        this.updateUI(`Reached last page. Total: ${this.totalJobsCaptured} jobs captured.`);
        break;
      }

      // Allow dynamic SPA / infinite content to load
      await this.sleep(2500);
    }
  },

  /**
   * Enriches missing/truncated job descriptions and missing salaries concurrently using active browser session.
   */
  enrichMissingDescriptions: async function (jobs) {
    const needsEnrichment = jobs.filter(j =>
      (!j.description || j.description.length < 450 || !j.salary) &&
      j.job_url &&
      j.job_url.startsWith("http")
    );

    if (needsEnrichment.length === 0) return jobs;

    const batchSize = 3;
    for (let i = 0; i < needsEnrichment.length; i += batchSize) {
      if (this.state !== "RUNNING") break;

      const batch = needsEnrichment.slice(i, i + batchSize);
      await Promise.all(batch.map(async (job) => {
        try {
          const details = await this.fetchJobDescription(job.job_url);
          if (details) {
            if (details.description && details.description.length > (job.description ? job.description.length : 0)) {
              job.description = details.description;
            }
            if (!job.salary && details.salary) {
              job.salary = details.salary;
            }
          }
        } catch (e) {
          // Non-blocking fallback
        }
      }));

      const progress = Math.min(i + batchSize, needsEnrichment.length);
      this.updateUI(`Fetched full details (${progress}/${needsEnrichment.length})...`);
      await this.sleep(300);
    }

    return jobs;
  },

  fetchJobDescription: async function (url) {
    try {
      const res = await fetch(url, {
        credentials: "include",
        headers: { "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" }
      });
      if (!res.ok) return null;
      const html = await res.text();
      const parser = new DOMParser();
      const doc = parser.parseFromString(html, "text/html");

      let extractedDesc = null;
      let extractedSalary = window.SalaryExtractor ? window.SalaryExtractor.extract(doc.body, doc.body.innerText) : null;

      // 1. JSON-LD JobPosting description
      const scripts = doc.querySelectorAll('script[type="application/ld+json"]');
      for (const s of scripts) {
        try {
          const data = JSON.parse(s.textContent);
          const postings = Array.isArray(data) ? data : (data["@graph"] || [data]);
          for (const item of postings) {
            if (item && (item["@type"] === "JobPosting" || item["@type"]?.includes("JobPosting")) && item.description) {
              const tmp = document.createElement("div");
              tmp.innerHTML = item.description;
              const clean = (tmp.innerText || tmp.textContent || "").trim();
              if (clean.length > 50) {
                extractedDesc = clean.substring(0, 20000);
                break;
              }
            }
          }
        } catch (_) {}
      }

      // 2. Standard DOM description containers
      if (!extractedDesc) {
        const descSelectors = [
          "#job-description", ".job-description", "[data-job-description]",
          "[data-automation*='jobDescription']", "[data-testid*='job-description']",
          ".jobsearch-JobComponent-description", "#jobsearch-ViewjobPaneWrapper",
          ".job-details", "#job-details", "[class*='job-description']",
          "[class*='jobDescription']", "[class*='job-details']", "[class*='job_details']",
          "[class*='job-detail']", "[class*='detail-content']", "[class*='job-summary']",
          "[class*='description']", "[class*='posting-description']",
          ".posting-page", ".job-content", "article", "main", "div.prose"
        ];

        for (const sel of descSelectors) {
          const el = doc.querySelector(sel);
          if (el) {
            const txt = (el.innerText || el.textContent || "").trim();
            if (txt.length > 120) {
              extractedDesc = txt.substring(0, 20000);
              break;
            }
          }
        }
      }

      // 3. Fallback to JobCleaner
      if (!extractedDesc && window.JobCleaner) {
        const clean = window.JobCleaner.getCleanPageText(doc.body);
        if (clean && clean.length > 120) {
          extractedDesc = clean.substring(0, 20000);
        }
      }

      // 4. AI Fallback for doubtful / truncated description (< 450 characters)
      if (!extractedDesc || extractedDesc.length < 450) {
        try {
          const aiRes = await new Promise(resolve => {
            chrome.runtime.sendMessage({
              type: "AI_EXTRACT",
              payload: {
                source_url: url,
                page_title: doc.title || "",
                content: (doc.body ? doc.body.innerText : "").substring(0, 15000)
              }
            }, res => resolve(res));
          });
          if (aiRes && aiRes.success && aiRes.data && aiRes.data.description) {
            extractedDesc = aiRes.data.description;
            if (!extractedSalary && aiRes.data.salary) {
              extractedSalary = aiRes.data.salary;
            }
          }
        } catch (_) {}
      }

      return {
        description: extractedDesc,
        salary: extractedSalary
      };
    } catch (_) {
      return null;
    }
  },

  isSplitViewLayout: function () {
    const detailPane = this.findDetailPane();
    const cards = this.getSplitViewCards();
    return Boolean(detailPane && cards.length >= 2);
  },

  findDetailPane: function () {
    const selectors = [
      "#jobsearch-ViewjobPaneWrapper", ".jobsearch-JobComponent",
      ".jobs-search__job-details", ".jobs-search-detail",
      ".job-details-pane", "[data-component='job-details']",
      "[data-testid='job-details-pane']", ".job-description-view",
      ".job-view-layout", "div[class*='job-details']",
      "div[class*='jobDetails']", "aside[class*='detail']",
      "div[class*='right-pane']", "div[class*='RightPane']"
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && this.isVisible(el) && el.innerText.length > 80) {
        return el;
      }
    }
    return null;
  },

  findListContainer: function () {
    const selectors = [
      ".jobs-search-results-list", ".jobs-search__results-list",
      "#mosaic-provider-jobcards", ".jobsearch-LeftPane",
      "ul[class*='job-list']", "div[class*='job-list']",
      "div[class*='results-list']", "div[class*='scaffold-layout__list']",
      "div[class*='left-pane']", "div[class*='LeftPane']",
      "div[class*='search-results']", "div[class*='job-results']",
      "ul.jobs-search__results-list", "[data-testid='job-list']",
      "aside[class*='list']", "section[class*='list']"
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) return el;
    }

    // Fallback: Find container holding first repeating job card element
    const firstCard = document.querySelector("a[href*='/job/'], [class*='jobCard'], [class*='job-card'], [class*='resultContent']");
    if (firstCard) {
      let curr = firstCard.parentElement;
      while (curr && curr !== document.body) {
        if (curr.scrollHeight > curr.clientHeight + 80 || (curr.children && curr.children.length >= 3)) {
          return curr;
        }
        curr = curr.parentElement;
      }
    }
    return null;
  },

  getSplitViewCards: function () {
    const listContainer = this.findListContainer();
    const scope = listContainer || document;
    const cards = Array.from(scope.querySelectorAll(
      "li[class*='job'], div[class*='job-card'], div[class*='jobCard'], div[class*='job_card'], div[class*='job-item'], div[class*='resultContent'], [data-job-id], li.jobs-search-results__list-item, div.jobsearch-SerpJobCard, li.opening, article"
    ));

    return cards.filter(c => {
      const link = c.querySelector("a[href], a[class*='title'], a[class*='job-title'], h2 a, h3 a, a");
      return Boolean(link && this.isVisible(c));
    });
  },

  scrapeSplitView: async function () {
    const detailPane = this.findDetailPane();
    if (!detailPane) return [];

    const cards = this.getSplitViewCards();
    if (cards.length === 0) return [];

    const scraped = [];
    const listContainer = this.findListContainer();

    for (let i = 0; i < cards.length; i++) {
      if (this.state !== "RUNNING") break;
      if (this.totalJobsCaptured + scraped.length >= this.maxJobsTarget) break;

      const card = cards[i];
      const link = card.querySelector("a[href*='/job/'], a[href*='/jobs/'], a[class*='title'], a[class*='job-title'], h2 a, h3 a, a");
      let absUrl = link ? link.href : window.location.href;
      try {
        const rawHref = link ? (link.getAttribute("href") || link.href) : "";
        if (rawHref) absUrl = new URL(rawHref, window.location.href).href;
      } catch (_) {}

      // Skip already seen
      if (this.seenJobUrls.has(absUrl)) continue;

      // Scroll card into view in the list pane
      card.scrollIntoView({ behavior: "smooth", block: "nearest" });
      await this.sleep(120);

      // Click card to update detail pane
      if (link) {
        link.click();
      } else {
        card.click();
      }

      // Allow 450ms for detail pane to update via dynamic AJAX/state
      await this.sleep(450);

      const job = this.extractFromDetailPane(detailPane, absUrl, card);
      if (job && job.title) {
        this.seenJobUrls.add(job.job_url);
        scraped.push(job);
        this.updateUI(`Split-View: Captured ${scraped.length}/${cards.length} (${job.title.substring(0, 20)}...)`);
      }
    }

    // Scroll list container downward to trigger dynamic loading / infinite scroll of next cards
    if (listContainer && listContainer.scrollTo) {
      listContainer.scrollBy({ top: 400, behavior: "smooth" });
      await this.sleep(600);
      listContainer.dispatchEvent(new Event("scroll", { bubbles: true }));
    }

    return scraped;
  },

  extractFromDetailPane: function (pane, fallbackUrl, card) {
    if (!pane) return null;

    // Title
    const titleEl = pane.querySelector("h1, h2, [class*='title'], [data-title]");
    const rawTitle = titleEl ? titleEl.innerText.trim() : (card && window.GenericExtractor ? window.GenericExtractor.getCleanTitle(card.querySelector("a")) : "");
    if (!rawTitle || rawTitle.length < 3) return null;

    // Company
    let company = "Unknown";
    const compEl = pane.querySelector("[class*='company'], [class*='employer'], [data-company], .employer");
    if (compEl && compEl.innerText.trim() !== rawTitle) {
      company = compEl.innerText.trim();
    } else if (card) {
      const cardComp = card.querySelector("[class*='company'], [class*='employer']");
      if (cardComp) company = cardComp.innerText.trim();
    }

    // Location
    let location = "Not specified";
    const locEl = pane.querySelector("[class*='location'], [class*='city'], [data-location]");
    if (locEl) {
      location = locEl.innerText.trim();
    } else if (card) {
      const cardLoc = card.querySelector("[class*='location']");
      if (cardLoc) location = cardLoc.innerText.trim();
    }

    const paneText = pane.innerText || "";

    // Salary
    let salary = window.SalaryExtractor ? window.SalaryExtractor.extract(pane, paneText) : null;

    // Remote
    let remoteType = "UNKNOWN";
    if (/remote/i.test(paneText) || /remote/i.test(rawTitle)) remoteType = "REMOTE";
    else if (/hybrid/i.test(paneText)) remoteType = "HYBRID";
    else if (/on-site|onsite/i.test(paneText)) remoteType = "ONSITE";

    // Employment type
    let employmentType = null;
    if (/full[\s-]time/i.test(paneText)) employmentType = "Full-time";
    else if (/part[\s-]time/i.test(paneText)) employmentType = "Part-time";
    else if (/contract(?:or)?|freelance|temporary|temp\b/i.test(paneText)) employmentType = "Contract";
    else if (/intern(?:ship)?\b/i.test(paneText)) employmentType = "Internship";

    // Description
    const descEl = pane.querySelector(
      ".job-description, #job-description, [data-job-description], div.prose, [class*='description'], [class*='details'], article, main"
    );
    let description = descEl ? descEl.innerText.trim() : (window.JobCleaner ? window.JobCleaner.getCleanPageText(pane) : paneText.trim());
    if (description.length > 15000) description = description.substring(0, 15000);

    // Apply URL
    let applyUrl = fallbackUrl;
    const applyBtn = pane.querySelector("a[href*='apply'], a[data-apply-url], a[class*='apply'], button[data-apply-url]");
    if (applyBtn) {
      const href = applyBtn.getAttribute("href") || applyBtn.getAttribute("data-apply-url");
      if (href && href.startsWith("http")) applyUrl = href;
    }

    return {
      title: rawTitle,
      company: company,
      location: location,
      salary: salary,
      job_url: applyUrl,
      description: description,
      remote_type: remoteType,
      employment_type: employmentType,
      extractor: "split-view-detail"
    };
  },

  isVisible: function (el) {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0" && rect.width > 0 && rect.height > 0;
  },

  isCloudflarePresent: function () {
    const text = (document.body ? document.body.innerText : "").toLowerCase();
    const title = (document.title || "").toLowerCase();
    return title.includes("just a moment") ||
           title.includes("attention required") ||
           text.includes("verify you are human") ||
           text.includes("cloudflare ray id") ||
           Boolean(document.querySelector("#cf-challenge-running, #challenge-form, #turnstile-wrapper"));
  },

  triggerAIExtract: async function () {
    try {
      const backendUrl = "http://localhost:8000/api/v1/extension/ai-extract";
      const pageTitle = document.title || "";
      const sourceUrl = window.location.href;
      const content = window.JobCleaner ? window.JobCleaner.getCleanPageText(document.body) : (document.body ? document.body.innerText : "");
      const htmlSnippet = document.body ? document.body.innerHTML.slice(0, 4000) : "";

      const response = await fetch(backendUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_url: sourceUrl,
          page_title: pageTitle,
          content: content,
          html_snippet: htmlSnippet,
          save_script: true
        })
      });

      if (!response.ok) return null;
      const data = await response.json();
      if (!data || !data.title) return null;

      return {
        title: data.title,
        company: data.company || "Unknown",
        location: data.location || "Not specified",
        salary: data.salary || null,
        job_url: data.apply_url || sourceUrl,
        description: data.description || content.slice(0, 5000),
        remote_type: data.remote_type || "UNKNOWN",
        employment_type: data.employment_type || null,
        extractor: "ai_smart_extract"
      };
    } catch (err) {
      console.warn("AI Smart Extract call failed:", err);
      return null;
    }
  },

  fetchLearnedSiteProfile: async function (domain) {
    try {
      const backendUrl = `http://localhost:8000/api/v1/extension/site-profile?domain=${encodeURIComponent(domain)}`;
      const res = await fetch(backendUrl);
      if (!res.ok) return null;
      const data = await res.json();
      if (data && data.found) return data.profile;
      return null;
    } catch (err) {
      console.warn("Could not fetch learned site profile:", err);
      return null;
    }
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

// Check if an existing scraping session needs to resume upon page reload/navigation
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => {
    window.JobAutoRunner.checkAndResumeSession();
  });
} else {
  window.JobAutoRunner.checkAndResumeSession();
}
