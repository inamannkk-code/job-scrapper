/**
 * Background Service Worker:
 * Manages API communication with FastAPI backend, offline storage queue,
 * badge notifications, and automatic retries.
 */

const DEFAULT_CONFIG = {
  backendUrl: "http://localhost:8000",
  apiKey: "",
  workspaceId: "00000000-0000-0000-0000-000000000001",
  autoFlushQueue: true
};

// Initialize settings
chrome.runtime.onInstalled.addListener(async () => {
  const existing = await chrome.storage.local.get(["config", "queue", "stats"]);
  if (!existing.config) {
    await chrome.storage.local.set({ config: DEFAULT_CONFIG });
  }
  if (!existing.queue) {
    await chrome.storage.local.set({ queue: [] });
  }
  if (!existing.stats) {
    await chrome.storage.local.set({ stats: { totalSent: 0, totalDuplicates: 0 } });
  }
  updateBadge();
});

// Update icon badge based on offline queue count
async function updateBadge() {
  try {
    const data = await chrome.storage.local.get(["queue"]);
    const queue = data.queue || [];
    if (queue.length > 0) {
      chrome.action.setBadgeText({ text: String(queue.length) });
      chrome.action.setBadgeBackgroundColor({ color: "#f59e0b" }); // amber
    } else {
      chrome.action.setBadgeText({ text: "" });
    }
  } catch (err) {
    console.error("Failed to update badge", err);
  }
}

// Helper to get active configuration
async function getConfig() {
  const data = await chrome.storage.local.get(["config"]);
  return Object.assign({}, DEFAULT_CONFIG, data.config || {});
}

// Helper to normalize and build candidates across hosts (localhost, 127.0.0.1) and ports (8000, 8010)
function buildCandidateUrls(rawUrl) {
  let cleaned = (rawUrl || "http://127.0.0.1:8000").trim().replace(/\/+$/, "");
  if (cleaned.endsWith("/api/v1")) {
    cleaned = cleaned.slice(0, -"/api/v1".length).replace(/\/+$/, "");
  }

  const list = [cleaned];
  if (cleaned.endsWith("/api/backend")) {
    list.push(cleaned.slice(0, -"/api/backend".length).replace(/\/+$/, ""));
  }
  if (cleaned.includes("localhost")) {
    list.push(cleaned.replace("localhost", "127.0.0.1"));
  } else if (cleaned.includes("127.0.0.1")) {
    list.push(cleaned.replace("127.0.0.1", "localhost"));
  }

  const expanded = [];
  for (const u of list) {
    expanded.push(u);
    if (!u.match(/:\d+$/) && !u.includes("/api/backend")) {
      expanded.push(`${u}:8010`);
      expanded.push(`${u}:8000`);
    } else if (u.includes(":8000")) {
      expanded.push(u.replace(":8000", ":8010"));
    } else if (u.includes(":8010")) {
      expanded.push(u.replace(":8010", ":8000"));
    }
  }

  return [...new Set(expanded)];
}

// Helper to fetch with automatic multi-host, multi-port fallback
async function fetchWithFallback(endpointPath, options = {}) {
  const config = await getConfig();
  const cleanPath = endpointPath.startsWith("/") ? endpointPath : `/${endpointPath}`;
  const baseUrls = buildCandidateUrls(config.backendUrl);

  let lastError = null;
  for (const base of baseUrls) {
    try {
      const fullUrl = `${base}${cleanPath}`;
      const resp = await fetch(fullUrl, options);
      return resp;
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError || new Error("Failed to connect to backend");
}

// Ping FastAPI backend status
async function checkBackendStatus() {
  const config = await getConfig();
  try {
    const headers = config.apiKey ? { "Authorization": `Bearer ${config.apiKey}` } : {};
    const resp = await fetchWithFallback(`/api/v1/extension/status`, { headers });
    if (resp.ok) {
      const data = await resp.json();
      return { connected: true, data: data };
    }
    return { connected: false, error: `HTTP ${resp.status}` };
  } catch (err) {
    return { connected: false, error: err.message };
  }
}

// Ingest jobs to FastAPI backend or push to offline queue
async function ingestJobs(payload) {
  const config = await getConfig();

  // Attach workspace_id if not present
  if (!payload.workspace_id) {
    payload.workspace_id = config.workspaceId;
  }

  try {
    const headers = { "Content-Type": "application/json" };
    if (config.apiKey) {
      headers["Authorization"] = `Bearer ${config.apiKey}`;
    }

    const resp = await fetchWithFallback(`/api/v1/extension/ingest`, {
      method: "POST",
      headers: headers,
      body: JSON.stringify(payload)
    });

    if (resp.ok) {
      const result = await resp.json();
      // Update global stats
      const statsData = await chrome.storage.local.get(["stats"]);
      const stats = statsData.stats || { totalSent: 0, totalDuplicates: 0 };
      stats.totalSent += (result.created || 0);
      stats.totalDuplicates += (result.duplicates || 0);
      await chrome.storage.local.set({ stats });

      return { success: true, result: result, queued: false };
    } else {
      throw new Error(`Server returned HTTP ${resp.status}`);
    }
  } catch (err) {
    console.warn("Backend unavailable, storing in offline queue:", err.message);
    // Add to local offline queue
    const queueData = await chrome.storage.local.get(["queue"]);
    const queue = queueData.queue || [];
    queue.push({
      timestamp: new Date().toISOString(),
      payload: payload,
      retryCount: 0
    });
    await chrome.storage.local.set({ queue });
    await updateBadge();

    return {
      success: false,
      queued: true,
      error: `Backend unreachable (${err.message}). Stored in offline queue.`
    };
  }
}

// Flush pending items in local queue
async function flushQueue() {
  const queueData = await chrome.storage.local.get(["queue"]);
  let queue = queueData.queue || [];
  if (queue.length === 0) return { flushed: 0, remaining: 0 };

  const remaining = [];
  let flushedCount = 0;

  for (const item of queue) {
    try {
      const config = await getConfig();
      const headers = { "Content-Type": "application/json" };
      if (config.apiKey) headers["Authorization"] = `Bearer ${config.apiKey}`;

      const resp = await fetchWithFallback(`/api/v1/extension/ingest`, {
        method: "POST",
        headers: headers,
        body: JSON.stringify(item.payload)
      });

      if (resp.ok) {
        flushedCount++;
      } else {
        item.retryCount = (item.retryCount || 0) + 1;
        remaining.push(item);
      }
    } catch (err) {
      item.retryCount = (item.retryCount || 0) + 1;
      remaining.push(item);
    }
  }

  await chrome.storage.local.set({ queue: remaining });
  await updateBadge();

  return { flushed: flushedCount, remaining: remaining.length };
}

// AI Extraction request via backend
async function requestAiExtract(aiPayload) {
  const config = await getConfig();

  if (!aiPayload.workspace_id) {
    aiPayload.workspace_id = config.workspaceId;
  }

  const headers = { "Content-Type": "application/json" };
  if (config.apiKey) headers["Authorization"] = `Bearer ${config.apiKey}`;

  const resp = await fetchWithFallback(`/api/v1/extension/ai-extract`, {
    method: "POST",
    headers: headers,
    body: JSON.stringify(aiPayload)
  });

  if (!resp.ok) {
    throw new Error(`AI extract failed: HTTP ${resp.status}`);
  }
  return await resp.json();
}

// Runtime message dispatcher
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "CHECK_BACKEND") {
    checkBackendStatus().then(sendResponse);
    return true;
  }

  if (message.type === "INGEST_JOBS") {
    ingestJobs(message.payload).then(sendResponse);
    return true;
  }

  if (message.type === "FLUSH_QUEUE") {
    flushQueue().then(sendResponse);
    return true;
  }

  if (message.type === "AI_EXTRACT") {
    requestAiExtract(message.payload)
      .then(res => sendResponse({ success: true, data: res }))
      .catch(err => sendResponse({ success: false, error: err.message }));
    return true;
  }

  if (message.type === "GET_SOURCES") {
    fetchSources().then(sendResponse);
    return true;
  }
});

// Fetch sources for extension dropdown
async function fetchSources() {
  const config = await getConfig();
  try {
    const headers = config.apiKey ? { "Authorization": `Bearer ${config.apiKey}` } : {};
    const resp = await fetchWithFallback(`/api/v1/extension/sources`, { headers });
    if (resp.ok) {
      const data = await resp.json();
      return { success: true, sources: data };
    }
    return { success: false, sources: [], error: `HTTP ${resp.status}` };
  } catch (err) {
    return { success: false, sources: [], error: err.message };
  }
}
