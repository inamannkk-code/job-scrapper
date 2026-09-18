/**
 * Pagination & "Show More" Detector
 * Identifies multi-page navigation links and dynamic "Load More" buttons
 * across job listings.
 */
window.JobPaginationDetector = {
  detect: function (rootDoc = document, currentUrl = (window.location ? window.location.href : "")) {
    const doc = rootDoc || document;
    const pageUrl = currentUrl || (window.location ? window.location.href : "");
    const currPage = this.detectCurrentPage(doc, pageUrl);
    const totalPages = this.detectTotalPages(doc);
    const targetNextPage = currPage + 1;

    // 1. Check for Next Page Link via standard rel="next" or class
    const nextLinkSelectors = [
      "a[rel='next']",
      "a.next",
      "a.next-page",
      "a.pagination-next",
      ".paginator__item--next a",
      ".paginator a.paginator__link[rel='next']",
      "a.paginator__link--next",
      "nav.paginator a[rel='next']",
      "ul.paginator a[rel='next']",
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
        if (rawHref && !rawHref.startsWith("javascript:")) {
          const abs = this.toAbsoluteUrl(rawHref, pageUrl);
          if (abs !== pageUrl) {
            return {
              has_pagination: true,
              type: "url_next",
              next_url: abs,
              current_page: currPage,
              total_pages: totalPages,
              label: (el.innerText || "Next Page").trim()
            };
          }
        }
      }
    }

    // 2. Check for Text-Based Next Links (e.g. "Next", ">>", "›", "Next >")
    const allLinks = Array.from(doc.querySelectorAll("a[href]"));
    for (const a of allLinks) {
      const txt = (a.innerText || a.textContent || "").trim();
      if (/^(next|next\s*page|next\s*›|next\s*»|›|»|>>|>)$/i.test(txt)) {
        const rawHref = a.getAttribute("href") || a.href;
        if (rawHref && !rawHref.startsWith("javascript:")) {
          const abs = this.toAbsoluteUrl(rawHref, pageUrl);
          if (abs !== pageUrl) {
            return {
              has_pagination: true,
              type: "url_next",
              next_url: abs,
              current_page: currPage,
              total_pages: totalPages,
              label: txt
            };
          }
        }
      }
    }

    // 3. Check for Numbered Page Links (e.g., current is 1, link for 2 exists)
    for (const a of allLinks) {
      const txt = (a.innerText || a.textContent || "").trim();
      if (txt === String(targetNextPage)) {
        const rawHref = a.getAttribute("href") || a.href;
        if (rawHref && !rawHref.startsWith("javascript:")) {
          const abs = this.toAbsoluteUrl(rawHref, pageUrl);
          if (abs !== pageUrl) {
            return {
              has_pagination: true,
              type: "url_next",
              next_url: abs,
              current_page: currPage,
              total_pages: totalPages,
              label: `Page ${targetNextPage}`
            };
          }
        }
      }
    }

    // 4. Check for URL Pattern Heuristics (e.g. /page-2/, /jobs/2/, or ?page=2)
    const nextRegex = new RegExp(`(?:/page[-/]${targetNextPage}/?|[?&]p(?:age)?=${targetNextPage}\\b|/jobs/${targetNextPage}/?)`, "i");
    for (const a of allLinks) {
      const rawHref = a.getAttribute("href") || a.href || "";
      if (nextRegex.test(rawHref)) {
        const abs = this.toAbsoluteUrl(rawHref, pageUrl);
        if (abs !== pageUrl) {
          return {
            has_pagination: true,
            type: "url_next",
            next_url: abs,
            current_page: currPage,
            total_pages: totalPages,
            label: `Page ${targetNextPage}`
          };
        }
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

    // 6. Check for Root / Landing Page transition to Full Catalog (e.g. / -> /jobs)
    try {
      const urlObj = new URL(pageUrl);
      if (urlObj.pathname === "/" || urlObj.pathname === "") {
        for (const a of allLinks) {
          const rawHref = a.getAttribute("href") || a.href || "";
          const txt = (a.innerText || a.textContent || "").trim().toLowerCase();
          const abs = this.toAbsoluteUrl(rawHref, pageUrl);
          if (
            abs !== pageUrl &&
            (/\/(?:jobs|careers|positions|browse-jobs|all-jobs)\/?$/i.test(abs) ||
             /browse\s+all|view\s+all\s+jobs|all\s+remote\s+jobs/i.test(txt))
          ) {
            return {
              has_pagination: true,
              type: "url_next",
              next_url: abs,
              current_page: 1,
              total_pages: totalPages || 2,
              label: (a.innerText || "Browse All Jobs").trim()
            };
          }
        }
      }
    } catch (_) {}

    return {
      has_pagination: false,
      type: "none",
      next_url: null,
      current_page: currPage,
      total_pages: totalPages || 1,
      label: null
    };
  },

  detectCurrentPage: function (rootDoc, pageUrl) {
    const doc = rootDoc || document;
    const url = pageUrl || (window.location ? window.location.href : "");

    // 1. Check URL query/path parameter
    const urlMatch = url.match(/[?&]p(?:age)?=(\d+)/i) || url.match(/page[-/=](\d+)/i);
    if (urlMatch) {
      const num = parseInt(urlMatch[1], 10);
      if (!isNaN(num) && num > 0) return num;
    }

    // 2. Check "Page X of Y" text in document
    const bodyText = doc.body ? doc.body.innerText : "";
    const pageOfMatch = bodyText.match(/Page\s+(\d+)\s+of\s+(\d+)/i);
    if (pageOfMatch) {
      const num = parseInt(pageOfMatch[1], 10);
      if (!isNaN(num) && num > 0) return num;
    }

    // 3. Check active element in pagination
    const activeEl = doc.querySelector(
      ".pagination .active, .pagination [aria-current='page'], [class*='current-page'], [class*='active-page'], .pagination strong, [aria-current='page']"
    );
    if (activeEl) {
      const num = parseInt(activeEl.innerText.trim(), 10);
      if (!isNaN(num) && num > 0) return num;
    }

    return 1;
  },

  detectTotalPages: function (rootDoc) {
    const doc = rootDoc || document;

    // 1. Check "Page X of Y" text in document
    const bodyText = doc.body ? doc.body.innerText : "";
    const pageOfMatch = bodyText.match(/Page\s+\d+\s+of\s+(\d+)/i);
    if (pageOfMatch) {
      const total = parseInt(pageOfMatch[1], 10);
      if (!isNaN(total) && total > 1) return total;
    }

    // 2. Check links with page parameter
    const allLinks = Array.from(doc.querySelectorAll("a[href]"));
    let maxPage = 1;
    allLinks.forEach(a => {
      const href = a.getAttribute("href") || a.href || "";
      const m = href.match(/[?&]p(?:age)?=(\d+)/i) || href.match(/page[-/](\d+)/i);
      if (m) {
        const pNum = parseInt(m[1], 10);
        if (!isNaN(pNum) && pNum > maxPage && pNum < 10000) {
          maxPage = pNum;
        }
      }
      const txt = (a.innerText || "").trim();
      const num = parseInt(txt, 10);
      if (!isNaN(num) && num > maxPage && num < 10000 && txt.length <= 4) {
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
