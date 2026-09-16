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

    // Check if page supports scroll-based infinite loading
    const scrollHeight = document.documentElement.scrollHeight || document.body.scrollHeight;
    const clientHeight = document.documentElement.clientHeight || window.innerHeight;
    if (scrollHeight > clientHeight * 1.4) {
      return { type: "INFINITE_SCROLL", element: window };
    }

    return { type: "NONE", element: null };
  },

  findNextButton: function () {
    // Common Next Page selectors
    const selectors = [
      "a[aria-label*='Next' i]", "button[aria-label*='Next' i]",
      "a[rel='next']", "link[rel='next']",
      ".pagination-next a", ".next-page", ".pagination__next",
      "[data-testid*='pagination-next']", "[data-testid*='pagination-page-next']",
      "a[class*='pagination-next']", "button[class*='pagination-next']",
      "a[class*='next']", "button[class*='next']"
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
      if ((text === "next" || text === "next >" || text === "next »" || text === ">" || text === "»" || text === "next page") && this.isVisible(el)) {
        if (!el.disabled && !el.classList.contains("disabled") && !el.getAttribute("aria-disabled")) {
          return el;
        }
      }
    }

    // Try finding the active page number link and selecting active + 1
    const activePage = document.querySelector(".pagination .active, [aria-current='page'], .current-page, li.selected");
    if (activePage) {
      const parent = activePage.parentElement;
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
    const candidates = Array.from(document.querySelectorAll("button, a, [role='button'], div.btn, span.btn"));
    const keywords = [
      "load more", "show more", "view more", "more jobs", "load more jobs",
      "see more jobs", "show more listings", "fetch more"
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
   * Advances page by clicking next / load more, or scrolling down.
   * Resolves to true if page advanced, or false if at end of pages.
   */
  advance: async function () {
    const pagination = this.detectPaginationType();
    if (pagination.type === "NONE") {
      return false;
    }

    const previousItemCount = document.querySelectorAll("a[href*='/job/'], [class*='jobCard'], [class*='result'], li.opening").length;
    const previousUrl = window.location.href;

    if (pagination.type === "LOAD_MORE" && pagination.element) {
      pagination.element.scrollIntoView({ behavior: "smooth", block: "center" });
      await this.sleep(400);
      pagination.element.click();
      return await this.waitForDomChange(previousItemCount, 5000);
    }

    if (pagination.type === "BUTTON_PAGINATION" && pagination.element) {
      pagination.element.scrollIntoView({ behavior: "smooth", block: "center" });
      await this.sleep(400);
      pagination.element.click();

      // Wait for either URL change or DOM content replacement
      return await this.waitForNavigationOrDomChange(previousUrl, previousItemCount, 6000);
    }

    if (pagination.type === "INFINITE_SCROLL") {
      // Scroll down in increments
      const scrollHeight = document.documentElement.scrollHeight || document.body.scrollHeight;
      window.scrollTo({
        top: scrollHeight - 300,
        behavior: "smooth"
      });
      await this.sleep(1000);
      window.scrollTo({
        top: scrollHeight,
        behavior: "smooth"
      });

      return await this.waitForDomChange(previousItemCount, 4000);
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
