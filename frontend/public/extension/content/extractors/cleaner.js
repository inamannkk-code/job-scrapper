/**
 * Cleaner utility for Level 3 AI extraction:
 * Extracts concise, relevant page text while stripping noise (nav, headers, footers, scripts, ads).
 */
window.JobCleaner = {
  getCleanPageText: function (rootElement) {
    const root = rootElement || document.body;
    if (!root) return "";

    // Clone element to avoid modifying the active DOM
    const clone = root.cloneNode(true);

    // Remove unwanted non-content elements
    const unwantedSelectors = [
      "script", "style", "noscript", "svg", "canvas", "iframe",
      "nav", "header", "footer", "aside",
      "[role='navigation']", "[role='banner']", "[role='contentinfo']",
      ".header", ".footer", ".navbar", ".nav", ".menu", ".sidebar",
      ".cookie-banner", ".consent-banner", ".advertisement", ".ad",
      "#cookie-notice", "#privacy-banner"
    ];

    unwantedSelectors.forEach(sel => {
      clone.querySelectorAll(sel).forEach(el => el.remove());
    });

    // Try finding the primary job container first if present
    const mainContainer = clone.querySelector("main, article, [role='main'], #main-content, .job-description, .job-details, .posting-page");
    const target = mainContainer || clone;

    // Extract text content and normalize whitespace
    let text = target.innerText || target.textContent || "";
    text = text
      .replace(/\r\n/g, "\n")
      .replace(/\t/g, " ")
      .replace(/[ \u00a0]+/g, " ")
      .replace(/\n\s*\n\s*\n+/g, "\n\n")
      .trim();

    // Cap text to ~6000 characters to keep payload light and cost low
    if (text.length > 6000) {
      text = text.substring(0, 6000) + "\n...[truncated]";
    }

    return text;
  }
};
