/**
 * Pagination & "Show More" Detector
 * Identifies multi-page navigation links and dynamic "Load More" buttons
 * across job listings.
 */
window.JobPaginationDetector = {
  detect: function (rootDoc = document, currentUrl = (window.location ? window.location.href : "")) {
    const doc = rootDoc || document;
    const pageUrl = currentUrl || (window.location ? window.location.href : "");

    // 1. Check for Next Page Link via standard rel="next" or class
    const nextLinkSelectors = [
      "a[rel='next']",
      "a.next",
      "a.next-page",
      "a.pagination-next",
      "a[aria-label*='next' i]",
      "a[title*='next' i]",
      ".pagination a.next",
      ".pagination .next a",
      "li.next a",
      "a[data-testid*='pagination-next' i]"
    ];

    for (const sel of nextLinkSelectors) {
      const el = doc.querySelector(sel);
      if (el) {
        const rawHref = el.getAttribute("href") || el.href;
        if (rawHref && !rawHref.startsWith("javascript:") && rawHref !== pageUrl) {
          return {
            has_pagination: true,
            type: "url_next",
            next_url: this.toAbsoluteUrl(rawHref, pageUrl),
            current_page: this.detectCurrentPage(doc, pageUrl),
            total_pages: this.detectTotalPages(doc),
            label: (el.innerText || "Next Page").trim()
          };
        }
      }
    }

    // 2. Check for Text-Based Next Links (e.g. "Next", ">>", "›", "Next >")
    const allLinks = Array.from(doc.querySelectorAll("a[href]"));
    for (const a of allLinks) {
      const txt = (a.innerText || a.textContent || "").trim();
      if (/^(next|next\s*page|next\s*›|next\s*»|›|»|>>|>)$/i.test(txt)) {
        const rawHref = a.getAttribute("href") || a.href;
        if (rawHref && !rawHref.startsWith("javascript:") && rawHref !== pageUrl) {
          return {
            has_pagination: true,
            type: "url_next",
            next_url: this.toAbsoluteUrl(rawHref, pageUrl),
            current_page: this.detectCurrentPage(doc, pageUrl),
            total_pages: this.detectTotalPages(doc),
            label: txt
          };
        }
      }
    }

    // 3. Check for Numbered Page Links (e.g., current is 1, link for 2 exists)
    const currPage = this.detectCurrentPage(doc, pageUrl);
    const targetNextPage = currPage + 1;
    for (const a of allLinks) {
      const txt = (a.innerText || a.textContent || "").trim();
      if (txt === String(targetNextPage)) {
        const rawHref = a.getAttribute("href") || a.href;
        if (rawHref && !rawHref.startsWith("javascript:") && rawHref !== pageUrl) {
          const parent = a.closest(".pagination, nav, [class*='pagination'], [class*='pager'], ul, ol");
          if (parent || rawHref.includes("page") || rawHref.includes("p=")) {
            return {
              has_pagination: true,
              type: "url_next",
              next_url: this.toAbsoluteUrl(rawHref, pageUrl),
              current_page: currPage,
              total_pages: this.detectTotalPages(doc),
              label: `Page ${targetNextPage}`
            };
          }
        }
      }
    }

    // 4. Check for URL Pattern Heuristics (e.g. /page-2/ on eTaxJobs or ?page=2)
    for (const a of allLinks) {
      const rawHref = a.getAttribute("href") || a.href || "";
      if (/(\/page-2\/|[?&]p(age)?=2\b)/i.test(rawHref)) {
        return {
          has_pagination: true,
          type: "url_next",
          next_url: this.toAbsoluteUrl(rawHref, pageUrl),
          current_page: 1,
          total_pages: this.detectTotalPages(doc),
          label: "Page 2"
        };
      }
    }

    // 5. Check for Interactive "Load More" / "Show More" Button
    const buttons = Array.from(doc.querySelectorAll("button, a, div[role='button'], span[role='button']"));
    for (const btn of buttons) {
      const txt = (btn.innerText || btn.textContent || "").trim().toLowerCase();
      if (
        (txt.includes("load more") || txt.includes("show more") || txt.includes("view more") || txt.includes("more jobs")) &&
        this.isVisible(btn)
      ) {
        return {
          has_pagination: true,
          type: "load_more_button",
          next_url: null,
          current_page: currPage,
          total_pages: null,
          label: (btn.innerText || "Load More").trim(),
          button_id: btn.id || null
        };
      }
    }

    return {
      has_pagination: false,
      type: "none",
      next_url: null,
      current_page: 1,
      total_pages: 1,
      label: null
    };
  },

  detectCurrentPage: function (rootDoc, pageUrl) {
    const doc = rootDoc || document;
    const url = pageUrl || (window.location ? window.location.href : "");

    // Check active element in pagination
    const activeEl = doc.querySelector(".pagination .active, .pagination [aria-current='page'], [class*='current-page'], [class*='active-page'], .pagination strong");
    if (activeEl) {
      const num = parseInt(activeEl.innerText.trim(), 10);
      if (!isNaN(num) && num > 0) return num;
    }
    // Check URL
    const urlMatch = url.match(/page[-/=](\d+)/i) || url.match(/[?&]p(?:age)?=(\d+)/i);
    if (urlMatch) {
      const num = parseInt(urlMatch[1], 10);
      if (!isNaN(num) && num > 0) return num;
    }
    return 1;
  },

  detectTotalPages: function (rootDoc) {
    const doc = rootDoc || document;
    const pageLinks = Array.from(doc.querySelectorAll(".pagination a, [class*='pagination'] a, nav[aria-label*='pagination' i] a"));
    let maxPage = 1;
    pageLinks.forEach(a => {
      const num = parseInt((a.innerText || "").trim(), 10);
      if (!isNaN(num) && num > maxPage && num < 1000) {
        maxPage = num;
      }
    });
    return maxPage > 1 ? maxPage : null;
  },

  toAbsoluteUrl: function (href, baseUrl) {
    try {
      const base = baseUrl || (window.location ? window.location.href : "http://localhost");
      return new URL(href, base).href;
    } catch {
      return href;
    }
  },

  isVisible: function (el) {
    if (!el) return false;
    try {
      const style = window.getComputedStyle(el);
      return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0";
    } catch {
      return true;
    }
  }
};
