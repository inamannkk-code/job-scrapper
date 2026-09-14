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
  });
})();
