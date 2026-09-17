/**
 * Content Script:
 * Listens for commands from popup/background worker, runs extraction,
 * and passes structured results back to extension runtime.
 */
(function () {
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === "DETECT_PAGE") {
      try {
        const result = window.JobPageDetector ? window.JobPageDetector.detect() : null;
        sendResponse({ success: true, data: result });
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true; // Keep channel open for async response
    }

    if (message.type === "GET_CLEAN_TEXT") {
      try {
        const text = window.JobCleaner ? window.JobCleaner.getCleanPageText() : "";
        sendResponse({
          success: true,
          content: text,
          page_title: document.title,
          source_url: window.location.href,
          domain: window.location.hostname
        });
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true;
    }

    if (message.type === "CAPTURE_CURRENT_SELECTION") {
      // Allows user to highlight text or click a specific job element
      try {
        const selectedText = window.getSelection().toString().trim();
        sendResponse({
          success: true,
          selected_text: selectedText,
          source_url: window.location.href
        });
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true;
    }

    if (message.type === "FETCH_NEXT_PAGE") {
      const targetUrl = message.target_url;
      if (!targetUrl) {
        sendResponse({ success: false, error: "No target URL provided" });
        return true;
      }

      fetch(targetUrl, { headers: { "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" } })
        .then(res => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          return res.text();
        })
        .then(html => {
          const parser = new DOMParser();
          const doc = parser.parseFromString(html, "text/html");

          // Extract jobs from parsed document
          let jobs = [];
          if (window.JsonLdExtractor) {
            jobs = window.JsonLdExtractor.extract(doc);
          }
          if (!jobs || jobs.length === 0) {
            if (window.GenericExtractor) {
              jobs = window.GenericExtractor.extract(doc, targetUrl);
            }
          }

          // Detect next pagination from parsed document
          let nextPagination = null;
          if (window.JobPaginationDetector) {
            nextPagination = window.JobPaginationDetector.detect(doc, targetUrl);
          }

          sendResponse({
            success: true,
            page_url: targetUrl,
            jobs: jobs || [],
            pagination: nextPagination
          });
        })
        .catch(err => {
          sendResponse({ success: false, error: err.message });
        });
      return true;
    }

    if (message.type === "CLICK_LOAD_MORE") {
      try {
        const buttons = Array.from(document.querySelectorAll("button, a, div[role='button'], span[role='button']"));
        let targetBtn = null;
        if (message.button_id) {
          targetBtn = document.getElementById(message.button_id);
        }
        if (!targetBtn) {
          targetBtn = buttons.find(b => {
            const txt = (b.innerText || b.textContent || "").trim().toLowerCase();
            return (
              (txt.includes("load more") || txt.includes("show more") || txt.includes("view more") || txt.includes("more jobs")) &&
              b.offsetParent !== null
            );
          });
        }

        if (!targetBtn) {
          sendResponse({ success: false, error: "Load More button not found" });
          return true;
        }

        targetBtn.scrollIntoView({ behavior: "smooth", block: "center" });
        targetBtn.click();

        // Allow 1200ms for dynamic DOM rendering
        setTimeout(() => {
          const fresh = window.JobPageDetector ? window.JobPageDetector.detect() : null;
          sendResponse({ success: true, data: fresh });
        }, 1200);
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true;
    }

    if (message.type === "START_AUTO_RUNNER") {
      try {
        if (window.JobAutoRunner) {
          window.JobAutoRunner.start({
            sourceId: message.source_id,
            customSourceName: message.custom_source_name,
            targetPageLimit: message.target_page_limit || 1000,
            maxJobsTarget: message.max_jobs_target || 200,
            category: message.category || "all",
            keywords: message.keywords || []
          });
          sendResponse({ success: true, state: window.JobAutoRunner.state });
        } else {
          sendResponse({ success: false, error: "Auto runner not initialized" });
        }
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true;
    }

    if (message.type === "PAUSE_AUTO_RUNNER") {
      try {
        if (window.JobAutoRunner) {
          window.JobAutoRunner.pause();
          sendResponse({ success: true, state: window.JobAutoRunner.state });
        } else {
          sendResponse({ success: false, error: "Auto runner not initialized" });
        }
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
      return true;
    }

    if (message.type === "GET_RUNNER_STATUS") {
      sendResponse({
        success: true,
        state: window.JobAutoRunner ? window.JobAutoRunner.state : "IDLE",
        pageCount: window.JobAutoRunner ? window.JobAutoRunner.pageCount : 1,
        totalCaptured: window.JobAutoRunner ? window.JobAutoRunner.totalJobsCaptured : 0
      });
      return true;
    }
  });
})();
