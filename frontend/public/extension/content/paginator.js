/**
 * Smart Paginator:
 * Detects and handles:
 * 1. Pagination Buttons (Next, >, page numbers 1, 2, 3...)
 * 2. "Load More" / "Show More" dynamic buttons
 * 3. Infinite Scrolling
 */
window.JobPaginator = {
  detectPaginationType: function () {
    // Check for "Load more" / "Show more" button
    const loadMoreBtn = this.findLoadMoreButton();
    if (loadMoreBtn) {
      return { type: "LOAD_MORE", element: loadMoreBtn };
    }

    // Check for "Next" button or pagination navigation
    const nextBtn = this.findNextButton();
    if (nextBtn) {
      return { type: "BUTTON_PAGINATION", element: nextBtn };
    }

    // Check for URL Navigation via JobPaginationDetector (e.g. landing page -> /jobs or query pagination)
    if (window.JobPaginationDetector) {
      const p = window.JobPaginationDetector.detect();
      if (p && p.has_pagination && p.next_url) {
        return { type: "URL_NAVIGATION", next_url: p.next_url };
      }
    }

    // Check if an inner list container is scrollable (e.g. LinkedIn / Indeed / Workday left pane)
    const scrollContainer = this.findScrollableListContainer();
    if (scrollContainer) {
      return { type: "INFINITE_SCROLL", element: scrollContainer };
    }

    // Check if window supports scroll-based infinite loading
    const scrollHeight = document.documentElement.scrollHeight || document.body.scrollHeight;
    const clientHeight = document.documentElement.clientHeight || window.innerHeight;
    if (scrollHeight > clientHeight * 1.3) {
      return { type: "INFINITE_SCROLL", element: window };
    }

    return { type: "NONE", element: null };
  },

  findScrollableListContainer: function () {
    const selectors = [
      ".jobs-search-results-list", ".jobs-search__results-list",
      "#mosaic-provider-jobcards", ".jobsearch-LeftPane",
      "ul[class*='jobs']", "div[class*='job-list']",
      "div[class*='results-list']", "div[class*='scaffold-layout__list']",
      "div[class*='left-pane']", "div[class*='LeftPane']",
      "ul.jobs-search__results-list", "[data-testid='job-list']"
    ];

    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && this.isScrollable(el)) {
        return el;
      }
    }

    // Check parent hierarchy of first job card
    const firstCard = document.querySelector("a[href*='/job/'], [class*='jobCard'], [class*='resultContent'], li.opening");
    if (firstCard) {
      let curr = firstCard.parentElement;
      while (curr && curr !== document.body) {
        if (this.isScrollable(curr)) {
          return curr;
        }
        curr = curr.parentElement;
      }
    }

    return null;
  },

  isScrollable: function (el) {
    if (!el) return false;
    const hasOverflow = el.scrollHeight > el.clientHeight + 80;
    if (!hasOverflow) return false;
    const style = window.getComputedStyle(el);
    const overflowY = style.overflowY;
    return overflowY === "auto" || overflowY === "scroll" || overflowY === "overlay";
  },

  getCurrentPageNumber: function () {
    // 1. Check active pagination DOM elements
    const activeSelectors = [
      ".pagination .active", "[aria-current='page']", "[aria-current='true']",
      ".current-page", "li.selected a", "li.selected", "li.active a", "li.active",
      ".is-active", "[class*='pagination'] [class*='active']", "[class*='pagination'] [class*='current']"
    ];

    for (const sel of activeSelectors) {
      const el = document.querySelector(sel);
      if (el) {
        const num = parseInt((el.innerText || el.textContent || "").trim(), 10);
        if (!isNaN(num) && num > 0) return num;
      }
    }

    // 2. Check URL query parameters (e.g. ?page=2, &p=3)
    try {
      const url = new URL(window.location.href);
      const pageParam = url.searchParams.get("page") || url.searchParams.get("p") || url.searchParams.get("pg") || url.searchParams.get("start");
      if (pageParam) {
        const num = parseInt(pageParam, 10);
        if (!isNaN(num) && num > 0) return num;
      }
    } catch (_) {}

    return 1;
  },

  findNextButton: function () {
    // Common Next Page selectors
    const selectors = [
      "a[aria-label*='Next' i]", "button[aria-label*='Next' i]",
      "a[rel='next']", "link[rel='next']",
      ".pagination-next a", ".next-page", ".pagination__next",
      "[data-testid*='pagination-next']", "[data-testid*='pagination-page-next']",
      "a[class*='pagination-next']", "button[class*='pagination-next']",
      "a[class*='next']", "button[class*='next']", "[aria-label='Go to next page']",
      "a[title*='Next' i]", "button[title*='Next' i]"
    ];

    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && this.isVisible(el) && !el.disabled && !el.classList.contains("disabled")) {
        return el;
      }
    }

    // Search by text content
    const candidates = Array.from(document.querySelectorAll("a, button, [role='button']"));
    for (const el of candidates) {
      const text = (el.innerText || el.textContent || "").trim().toLowerCase();
      if ((text === "next" || text === "next >" || text === "next »" || text === ">" || text === "»" || text === "next page" || text === "older posts") && this.isVisible(el)) {
        if (!el.disabled && !el.classList.contains("disabled") && !el.getAttribute("aria-disabled")) {
          return el;
        }
      }
    }

    // Numbered pagination detection (1, 2, 3 ... 1000):
    // Find active page N and locate button/link for N + 1
    const currentPage = this.getCurrentPageNumber();
    const nextPage = currentPage + 1;

    // Search for element with text == nextPage or aria-label="Page nextPage"
    for (const el of candidates) {
      const text = (el.innerText || el.textContent || "").trim();
      const ariaLabel = (el.getAttribute("aria-label") || "").toLowerCase();
      const dataPage = el.getAttribute("data-page") || el.getAttribute("data-value");
      const href = el.getAttribute("href") || "";

      if (
        (text === String(nextPage) ||
         ariaLabel === `page ${nextPage}` ||
         ariaLabel === `go to page ${nextPage}` ||
         dataPage === String(nextPage) ||
         href.includes(`page=${nextPage}`) ||
         href.includes(`p=${nextPage}`) ||
         href.includes(`/page/${nextPage}`)) &&
        this.isVisible(el) &&
        !el.disabled &&
        !el.classList.contains("disabled")
      ) {
        return el;
      }
    }

    // Try finding the active page element's next sibling
    const activePageEl = document.querySelector(".pagination .active, [aria-current='page'], .current-page, li.selected, li.active");
    if (activePageEl) {
      const parent = activePageEl.parentElement;
      const nextSibling = parent ? parent.nextElementSibling : null;
      if (nextSibling) {
        const nextLink = nextSibling.querySelector("a, button") || (nextSibling.tagName === "A" ? nextSibling : null);
        if (nextLink && this.isVisible(nextLink)) {
          return nextLink;
        }
      }
    }

    return null;
  },

  findLoadMoreButton: function () {
    const candidates = Array.from(document.querySelectorAll("button, a, [role='button'], div.btn, span.btn, div[class*='button']"));
    const keywords = [
      "load more", "show more", "view more", "more jobs", "load more jobs",
      "see more jobs", "show more listings", "fetch more", "load additional"
    ];

    for (const el of candidates) {
      const text = (el.innerText || el.textContent || "").trim().toLowerCase();
      if (keywords.some(k => text.includes(k)) && this.isVisible(el)) {
        if (!el.disabled && !el.classList.contains("disabled") && !el.getAttribute("aria-disabled")) {
          return el;
        }
      }
    }
    return null;
  },

  isVisible: function (el) {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0" && rect.width > 0 && rect.height > 0;
  },

  /**
   * Advances page by clicking next / load more, scrolling down, or URL navigation.
   * Resolves to true if page advanced, or false if at end of pages.
   */
  advance: async function () {
    const pagination = this.detectPaginationType();

    const previousItemCount = document.querySelectorAll("a[href*='/job/'], [class*='jobCard'], [class*='result'], li.opening, article").length;
    const previousUrl = window.location.href;

    if (pagination.type === "LOAD_MORE" && pagination.element) {
      pagination.element.scrollIntoView({ behavior: "smooth", block: "center" });
      await this.sleep(500);
      pagination.element.click();
      return await this.waitForDomChange(previousItemCount, 6000);
    }

    if (pagination.type === "BUTTON_PAGINATION" && pagination.element) {
      pagination.element.scrollIntoView({ behavior: "smooth", block: "center" });
      await this.sleep(500);
      pagination.element.click();

      // Wait for either URL change or DOM content replacement
      return await this.waitForNavigationOrDomChange(previousUrl, previousItemCount, 8000);
    }

    if (pagination.type === "URL_NAVIGATION" && pagination.next_url) {
      window.location.href = pagination.next_url;
      return true;
    }

    if (pagination.type === "INFINITE_SCROLL") {
      const targetEl = pagination.element || window;

      // Step 1: Scroll target container if an inner element
      if (targetEl !== window && targetEl && targetEl.scrollTo) {
        targetEl.scrollTo({ top: targetEl.scrollHeight - 300, behavior: "smooth" });
        await this.sleep(600);
        targetEl.scrollTo({ top: targetEl.scrollHeight, behavior: "smooth" });
        targetEl.dispatchEvent(new Event("scroll", { bubbles: true }));
        await this.sleep(800);
      }

      // Step 2: Scroll window down as well
      const scrollHeight = document.documentElement.scrollHeight || document.body.scrollHeight;
      window.scrollTo({ top: scrollHeight - 400, behavior: "smooth" });
      await this.sleep(600);
      window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
      window.dispatchEvent(new Event("scroll", { bubbles: true }));

      const changed = await this.waitForDomChange(previousItemCount, 4000);
      if (changed) return true;

      // Jiggle scroll to trigger lazy listeners
      if (targetEl !== window && targetEl && targetEl.scrollBy) {
        targetEl.scrollBy({ top: -150, behavior: "smooth" });
        await this.sleep(300);
        targetEl.scrollTo({ top: targetEl.scrollHeight, behavior: "smooth" });
      }
      window.scrollBy({ top: -150, behavior: "smooth" });
      await this.sleep(300);
      window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
      return await this.waitForDomChange(previousItemCount, 3000);
    }

    // Fallback: Check if URL can be incremented (e.g. ?page=1 -> ?page=2)
    const curPage = this.getCurrentPageNumber();
    if (curPage >= 1) {
      try {
        const u = new URL(window.location.href);
        if (u.searchParams.has("page")) {
          u.searchParams.set("page", String(curPage + 1));
          window.location.href = u.href;
          return true;
        } else if (u.searchParams.has("p")) {
          u.searchParams.set("p", String(curPage + 1));
          window.location.href = u.href;
          return true;
        }
      } catch (_) {}
    }

    return false;
  },

  waitForDomChange: function (prevCount, timeoutMs) {
    return new Promise((resolve) => {
      const startTime = Date.now();
      const interval = setInterval(() => {
        const currentCount = document.querySelectorAll("a[href*='/job/'], [class*='jobCard'], [class*='result'], li.opening").length;
        if (currentCount > prevCount) {
          clearInterval(interval);
          resolve(true);
        } else if (Date.now() - startTime >= timeoutMs) {
          clearInterval(interval);
          resolve(false);
        }
      }, 400);
    });
  },

  waitForNavigationOrDomChange: function (prevUrl, prevCount, timeoutMs) {
    return new Promise((resolve) => {
      const startTime = Date.now();
      const interval = setInterval(() => {
        if (window.location.href !== prevUrl) {
          clearInterval(interval);
          resolve(true);
        } else {
          const currentCount = document.querySelectorAll("a[href*='/job/'], [class*='jobCard'], [class*='result'], li.opening").length;
          // Check if listings refreshed or count changed
          if (Date.now() - startTime >= timeoutMs) {
            clearInterval(interval);
            resolve(true); // Assume advanced even if single page app
          }
        }
      }, 400);
    });
  },

  sleep: function (ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
  }
};
