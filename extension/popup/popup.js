/**
 * Popup Controller:
 * Handles detection display, dry-run inspection, job selection,
 * ingestion triggering, offline queue syncing, and settings.
 */

let currentDetection = null;
let activeJobs = [];
let currentTabId = null;

document.addEventListener("DOMContentLoaded", async () => {
  initElements();
  bindEvents();
  await loadStats();
  await checkBackend();
  await scanCurrentTab();
  await checkQueueStatus();
});

// UI Elements Map
let els = {};
function initElements() {
  els = {
    // Status
    backendDot: document.getElementById("backendStatusDot"),
    backendText: document.getElementById("backendStatusText"),
    // Views
    mainView: document.getElementById("mainView"),
    settingsView: document.getElementById("settingsView"),
    settingsBtn: document.getElementById("settingsToggleBtn"),
    backFromSettingsBtn: document.getElementById("backFromSettingsBtn"),
    // Badges & Count
    strategyBadge: document.getElementById("strategyBadge"),
    pageTypeBadge: document.getElementById("pageTypeBadge"),
    detectedCount: document.getElementById("detectedCount"),
    selectionControls: document.getElementById("selectionControls"),
    selectAllCheckbox: document.getElementById("selectAllCheckbox"),
    previewBtn: document.getElementById("previewBtn"),
    // Lists
    jobsList: document.getElementById("jobsList"),
    aiCard: document.getElementById("aiFallbackCard"),
    runAiExtractBtn: document.getElementById("runAiExtractBtn"),
    // Action
    captureBtn: document.getElementById("captureBtn"),
    resultToast: document.getElementById("resultToast"),
    // Queue & Stats
    queueBar: document.getElementById("queueBar"),
    queueCount: document.getElementById("queueCount"),
    flushQueueBtn: document.getElementById("flushQueueBtn"),
    statsSent: document.getElementById("statsSent"),
    // Modal
    modal: document.getElementById("previewModal"),
    closeModalBtn: document.getElementById("closeModalBtn"),
    jsonViewer: document.getElementById("previewJsonText"),
    // Settings Form
    backendUrlInput: document.getElementById("backendUrlInput"),
    apiKeyInput: document.getElementById("apiKeyInput"),
    workspaceIdInput: document.getElementById("workspaceIdInput"),
    testConnBtn: document.getElementById("testConnectionBtn"),
    saveSettingsBtn: document.getElementById("saveSettingsBtn"),
    settingsToast: document.getElementById("settingsToast")
  };
}

function bindEvents() {
  // Navigation
  els.settingsBtn.addEventListener("click", openSettings);
  els.backFromSettingsBtn.addEventListener("click", closeSettings);

  // Selection
  els.selectAllCheckbox.addEventListener("change", (e) => {
    const checked = e.target.checked;
    const boxes = els.jobsList.querySelectorAll('input[type="checkbox"]');
    boxes.forEach(b => b.checked = checked);
    updateCaptureButtonState();
  });

  // Modal
  els.previewBtn.addEventListener("click", openPreviewModal);
  els.closeModalBtn.addEventListener("click", () => els.modal.classList.add("hidden"));

  // Ingest Actions
  els.captureBtn.addEventListener("click", captureSelectedJobs);
  els.runAiExtractBtn.addEventListener("click", runAiExtraction);
  els.flushQueueBtn.addEventListener("click", flushPendingQueue);

  // Settings
  els.testConnBtn.addEventListener("click", testBackendConnection);
  els.saveSettingsBtn.addEventListener("click", saveSettings);
}

// Check Backend Connectivity
async function checkBackend() {
  chrome.runtime.sendMessage({ type: "CHECK_BACKEND" }, (res) => {
    if (res && res.connected) {
      els.backendDot.className = "status-dot online";
      els.backendText.innerText = "Connected";
    } else {
      els.backendDot.className = "status-dot offline";
      els.backendText.innerText = res?.error ? `Offline (${res.error})` : "Offline / Unreachable";
    }
  });
}

// Scan Active Tab
async function scanCurrentTab() {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tabs || tabs.length === 0) return;
    currentTabId = tabs[0].id;

    // Send DETECT_PAGE to content script
    chrome.tabs.sendMessage(currentTabId, { type: "DETECT_PAGE" }, (response) => {
      if (chrome.runtime.lastError || !response || !response.success) {
        // Content script might not be injected yet or restricted page
        showEmptyState("Could not analyze this page. Refresh tab or navigate to a job page.");
        return;
      }

      currentDetection = response.data;
      renderDetectionResults(currentDetection);
    });
  } catch (err) {
    showEmptyState(err.message);
  }
}

// Render Extracted Results
function renderDetectionResults(data) {
  if (!data) {
    showEmptyState("No job data found on this page.");
    return;
  }

  // Set Badges
  const stratNames = {
    "json-ld": "JSON-LD (Level 1)",
    "ats-specific": "ATS Selector (Level 1)",
    "generic-dom": "Generic DOM (Level 2)",
    "ai-fallback": "AI Candidate (Level 3)"
  };
  els.strategyBadge.innerText = stratNames[data.strategy] || data.strategy;
  els.pageTypeBadge.innerText = data.page_type === "detail" ? "Single Job" : "Job List";

  activeJobs = data.jobs || [];
  els.detectedCount.innerText = activeJobs.length;

  if (activeJobs.length === 0) {
    els.jobsList.innerHTML = `
      <div class="empty-state">
        <p>No job listings recognized via Level 1 or Level 2 heuristics.</p>
      </div>
    `;
    els.selectionControls.classList.add("hidden");
    els.captureBtn.disabled = true;

    // Show Level 3 AI option
    els.aiCard.classList.remove("hidden");
    return;
  }

  els.aiCard.classList.add("hidden");
  els.selectionControls.classList.remove("hidden");
  els.jobsList.innerHTML = "";

  activeJobs.forEach((job, idx) => {
    const itemEl = document.createElement("div");
    itemEl.className = "job-card-item";
    itemEl.innerHTML = `
      <input type="checkbox" id="jobCheck_${idx}" data-index="${idx}" checked>
      <div class="job-info">
        <div class="job-item-title" title="${escapeHtml(job.title)}">${escapeHtml(job.title)}</div>
        <div class="job-item-meta">
          <span class="job-meta-pill">${escapeHtml(job.company || "Company")}</span>
          <span class="job-meta-pill">${escapeHtml(job.location || "Location")}</span>
          ${job.salary ? `<span class="job-meta-pill" style="color: #059669;">${escapeHtml(job.salary)}</span>` : ""}
          ${job.remote_type && job.remote_type !== "UNKNOWN" ? `<span class="job-meta-pill" style="color: #4f46e5;">${escapeHtml(job.remote_type)}</span>` : ""}
        </div>
      </div>
    `;

    const checkbox = itemEl.querySelector('input[type="checkbox"]');
    checkbox.addEventListener("change", updateCaptureButtonState);
    els.jobsList.appendChild(itemEl);
  });

  updateCaptureButtonState();
}

function updateCaptureButtonState() {
  const checked = els.jobsList.querySelectorAll('input[type="checkbox"]:checked');
  const count = checked.length;
  if (count > 0) {
    els.captureBtn.disabled = false;
    els.captureBtn.innerText = currentDetection?.page_type === "detail" 
      ? "Capture This Job" 
      : `Capture Selected Jobs (${count})`;
  } else {
    els.captureBtn.disabled = true;
    els.captureBtn.innerText = "No Jobs Selected";
  }
}

// Ingest Action
async function captureSelectedJobs() {
  const checkedBoxes = Array.from(els.jobsList.querySelectorAll('input[type="checkbox"]:checked'));
  if (checkedBoxes.length === 0) return;

  const selectedIndices = checkedBoxes.map(b => parseInt(b.dataset.index));
  const jobsToIngest = selectedIndices.map(idx => activeJobs[idx]);

  els.captureBtn.disabled = true;
  els.captureBtn.innerText = "Sending to Backend...";

  const payload = {
    source: currentDetection.source,
    capture_type: currentDetection.page_type,
    jobs: jobsToIngest
  };

  chrome.runtime.sendMessage({ type: "INGEST_JOBS", payload: payload }, async (res) => {
    els.captureBtn.disabled = false;
    updateCaptureButtonState();

    if (res && res.success) {
      const r = res.result;
      showToast(`✓ ${r.created} new jobs added · ${r.duplicates} duplicates`, "success");
      await loadStats();
    } else if (res && res.queued) {
      showToast(`📦 Saved to local queue (Backend offline)`, "success");
      await checkQueueStatus();
    } else {
      showToast(`Error: ${res?.error || "Failed to capture"}`, "error");
    }
  });
}

// Run AI Extraction (Level 3)
async function runAiExtraction() {
  els.runAiExtractBtn.disabled = true;
  els.runAiExtractBtn.innerText = "AI Parsing in progress...";

  chrome.tabs.sendMessage(currentTabId, { type: "GET_CLEAN_TEXT" }, (pageData) => {
    if (!pageData || !pageData.content) {
      els.runAiExtractBtn.disabled = false;
      els.runAiExtractBtn.innerText = "⚡ Extract via Backend AI";
      showToast("Could not extract clean text from page.", "error");
      return;
    }

    const aiPayload = {
      source_url: pageData.source_url,
      page_title: pageData.page_title,
      content: pageData.content
    };

    chrome.runtime.sendMessage({ type: "AI_EXTRACT", payload: aiPayload }, (res) => {
      els.runAiExtractBtn.disabled = false;
      els.runAiExtractBtn.innerText = "⚡ Extract via Backend AI";

      if (res && res.success && res.data) {
        const extracted = res.data;
        const jobItem = {
          title: extracted.title,
          company: extracted.company,
          location: extracted.location || "Not specified",
          salary: extracted.salary,
          employment_type: extracted.employment_type,
          remote_type: extracted.remote_type,
          description: extracted.description,
          job_url: extracted.apply_url || pageData.source_url,
          extractor: "ai-fallback"
        };

        currentDetection = {
          strategy: "ai-fallback",
          page_type: "detail",
          jobs: [jobItem],
          source: { url: pageData.source_url, domain: pageData.domain }
        };

        renderDetectionResults(currentDetection);
        showToast("✓ Successfully extracted structured role via AI!", "success");
      } else {
        showToast(`AI extraction failed: ${res?.error || "Unknown error"}`, "error");
      }
    });
  });
}

// Queue Management
async function checkQueueStatus() {
  const data = await chrome.storage.local.get(["queue"]);
  const queue = data.queue || [];
  if (queue.length > 0) {
    els.queueCount.innerText = queue.length;
    els.queueBar.classList.remove("hidden");
  } else {
    els.queueBar.classList.add("hidden");
  }
}

async function flushPendingQueue() {
  els.flushQueueBtn.disabled = true;
  els.flushQueueBtn.innerText = "Syncing...";
  chrome.runtime.sendMessage({ type: "FLUSH_QUEUE" }, async (res) => {
    els.flushQueueBtn.disabled = false;
    els.flushQueueBtn.innerText = "Sync Now";
    if (res && res.flushed > 0) {
      showToast(`✓ Flushed ${res.flushed} items to backend`, "success");
    }
    await checkQueueStatus();
    await loadStats();
  });
}

// Stats
async function loadStats() {
  const data = await chrome.storage.local.get(["stats"]);
  const stats = data.stats || { totalSent: 0 };
  els.statsSent.innerText = stats.totalSent || 0;
}

// Preview Modal
function openPreviewModal() {
  const checkedBoxes = Array.from(els.jobsList.querySelectorAll('input[type="checkbox"]:checked'));
  const selectedIndices = checkedBoxes.map(b => parseInt(b.dataset.index));
  const previewData = selectedIndices.map(idx => activeJobs[idx]);

  els.jsonViewer.innerText = JSON.stringify(previewData, null, 2);
  els.modal.classList.remove("hidden");
}

// Toast
function showToast(msg, type = "success") {
  els.resultToast.className = `toast ${type}`;
  els.resultToast.innerText = msg;
  els.resultToast.classList.remove("hidden");
  setTimeout(() => {
    els.resultToast.classList.add("hidden");
  }, 4500);
}

// Settings Navigation & Handlers
async function openSettings() {
  const data = await chrome.storage.local.get(["config"]);
  const config = data.config || {};
  els.backendUrlInput.value = config.backendUrl || "http://localhost:8000";
  els.apiKeyInput.value = config.apiKey || "";
  els.workspaceIdInput.value = config.workspaceId || "00000000-0000-0000-0000-000000000001";

  els.mainView.classList.remove("active");
  els.settingsView.classList.add("active");
}

function closeSettings() {
  els.settingsView.classList.remove("active");
  els.mainView.classList.add("active");
  checkBackend();
}

async function saveSettings() {
  const config = {
    backendUrl: els.backendUrlInput.value.trim() || "http://localhost:8000",
    apiKey: els.apiKeyInput.value.trim(),
    workspaceId: els.workspaceIdInput.value.trim() || "00000000-0000-0000-0000-000000000001"
  };
  await chrome.storage.local.set({ config });
  els.settingsToast.className = "toast success";
  els.settingsToast.innerText = "Settings saved!";
  els.settingsToast.classList.remove("hidden");
  setTimeout(() => els.settingsToast.classList.add("hidden"), 2000);
}

async function testBackendConnection() {
  els.testConnBtn.disabled = true;
  els.testConnBtn.innerText = "Testing...";
  let rawUrl = (els.backendUrlInput.value.trim() || "http://127.0.0.1:8000").replace(/\/+$/, "");
  if (rawUrl.endsWith("/api/v1")) {
    rawUrl = rawUrl.slice(0, -"/api/v1".length).replace(/\/+$/, "");
  }

  const candidateBases = [rawUrl];
  if (rawUrl.includes("localhost")) {
    candidateBases.push(rawUrl.replace("localhost", "127.0.0.1"));
  } else if (rawUrl.includes("127.0.0.1")) {
    candidateBases.push(rawUrl.replace("127.0.0.1", "localhost"));
  }

  const expanded = [];
  for (const u of candidateBases) {
    expanded.push(u);
    if (u.includes(":8000")) expanded.push(u.replace(":8000", ":8010"));
    else if (u.includes(":8010")) expanded.push(u.replace(":8010", ":8000"));
  }
  const finalCandidates = [...new Set(expanded)];

  let connected = false;
  let lastError = null;
  let matchedBase = null;

  for (const base of finalCandidates) {
    const url = `${base}/api/v1/extension/status`;
    try {
      const headers = {};
      if (els.apiKeyInput.value.trim()) {
        headers["Authorization"] = `Bearer ${els.apiKeyInput.value.trim()}`;
      }
      const resp = await fetch(url, { headers });
      if (resp.ok) {
        const data = await resp.json();
        els.settingsToast.className = "toast success";
        els.settingsToast.innerText = `Connected to ${base}! AI: ${data.ai_active ? "Yes" : "No"}`;
        connected = true;
        matchedBase = base;
        break;
      } else {
        lastError = `HTTP ${resp.status}`;
      }
    } catch (err) {
      lastError = err.message;
    }
  }

  if (connected && matchedBase && matchedBase !== rawUrl) {
    els.backendUrlInput.value = matchedBase;
  }

  if (!connected) {
    els.settingsToast.className = "toast error";
    els.settingsToast.innerText = `Failed to connect: ${lastError}`;
  }

  els.testConnBtn.disabled = false;
  els.testConnBtn.innerText = "Test Connection";
  els.settingsToast.classList.remove("hidden");
}

function showEmptyState(msg) {
  els.strategyBadge.innerText = "Inactive";
  els.pageTypeBadge.innerText = "None";
  els.detectedCount.innerText = "0";
  els.jobsList.innerHTML = `<div class="empty-state"><p>${escapeHtml(msg)}</p></div>`;
  els.selectionControls.classList.add("hidden");
  els.captureBtn.disabled = true;
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
