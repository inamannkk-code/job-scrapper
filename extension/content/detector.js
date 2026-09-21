/**
 * Page Detector:
 * Determines the page type (search listing vs individual job posting)
 * and selects the highest-confidence extraction strategy.
 */
window.JobPageDetector = {
  detect: function () {
    const url = window.location.href;
    const title = document.title;
    const hostname = window.location.hostname;

    const pagination = window.JobPaginationDetector ? window.JobPaginationDetector.detect() : null;
    const isSplitView = this.detectSplitViewLayout();

    // 1. Check for Split-View / Master-Detail Layout (List on left, Detail on right)
    if (isSplitView) {
      let jobs = window.GenericExtractor ? window.GenericExtractor.extract() : [];
      if (!jobs || jobs.length === 0) {
        if (window.JsonLdExtractor) jobs = window.JsonLdExtractor.extract();
      }

      return {
        strategy: "split-view-master-detail",
        level: 2,
        page_type: "split_view",
        page_label: "Split-View (Jobs left, Details right)",
        jobs: jobs || [],
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 2. Level 1: Try JSON-LD Schema.org
    let jobs = window.JsonLdExtractor ? window.JsonLdExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      const pageType = jobs.length === 1 ? "detail" : this.classifyListingType(pagination);
      return {
        strategy: "json-ld",
        level: 1,
        page_type: pageType,
        page_label: this.getPageLabel(pageType),
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 3. Level 1: Try Known ATS Extractors
    jobs = window.AtsExtractor ? window.AtsExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      const pageType = jobs.length === 1 ? "detail" : this.classifyListingType(pagination);
      return {
        strategy: "ats-specific",
        level: 1,
        page_type: pageType,
        page_label: this.getPageLabel(pageType),
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 4. Level 2: Try Generic DOM Card Heuristics
    jobs = window.GenericExtractor ? window.GenericExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      const pageType = jobs.length === 1 ? "detail" : this.classifyListingType(pagination);
      return {
        strategy: "generic-dom",
        level: 2,
        page_type: pageType,
        page_label: this.getPageLabel(pageType),
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 5. Level 3: Candidate for AI Fallback
    const cleanText = window.JobCleaner ? window.JobCleaner.getCleanPageText() : "";
    return {
      strategy: "ai-fallback",
      level: 3,
      page_type: "unknown",
      page_label: "Unstructured (AI Extraction Ready)",
      jobs: [],
      pagination: pagination,
      clean_content: cleanText,
      page_title: title,
      source: { url: url, domain: hostname }
    };
  },

  detectSplitViewLayout: function () {
    const detailSelectors = [
      "#jobsearch-ViewjobPaneWrapper", ".jobsearch-JobComponent",
      ".jobs-search__job-details", ".jobs-search-detail",
      ".job-details-pane", "[data-component='job-details']",
      "[data-testid='job-details-pane']", ".job-description-view",
      ".job-view-layout", "div[class*='job-details']",
      "div[class*='jobDetails']", "aside[class*='detail']",
      "div[class*='right-pane']", "div[class*='RightPane']",
      "[class*='job-summary']", "[class*='jobSummary']",
      "[class*='job-view']", "[class*='jobView']"
    ];

    let hasDetailPane = false;
    for (const sel of detailSelectors) {
      const el = document.querySelector(sel);
      if (el && el.innerText.length > 100) {
        hasDetailPane = true;
        break;
      }
    }

    if (!hasDetailPane) return false;

    // Check for listing cards beside it
    const cards = document.querySelectorAll(
      "a[href*='/job/'], a[href*='/jobs/'], [class*='jobCard'], [class*='job-card'], [class*='job_card'], [class*='job-item'], [class*='resultContent'], li.jobs-search-results__list-item"
    );
    return cards.length >= 2;
  },

  classifyListingType: function (pagination) {
    if (pagination && pagination.has_pagination) {
      if (pagination.type === "load_more_button") return "listing_load_more";
      if (pagination.type === "url_next") return "listing_paginated";
    }

    // Check infinite scroll capability
    if (window.JobPaginator) {
      const pType = window.JobPaginator.detectPaginationType();
      if (pType.type === "LOAD_MORE") return "listing_load_more";
      if (pType.type === "BUTTON_PAGINATION") return "listing_paginated";
      if (pType.type === "INFINITE_SCROLL") return "listing_infinite";
    }

    return "listing";
  },

  getPageLabel: function (pageType) {
    switch (pageType) {
      case "split_view": return "Split-View (Jobs left, Detail right)";
      case "listing_paginated": return "Multi-Page Listing (1-1000 Pages)";
      case "listing_load_more": return "Load More / Show More Listing";
      case "listing_infinite": return "Infinite Scroll Catalog";
      case "detail": return "Single Job Posting";
      default: return "Job Catalog Listing";
    }
  }
};
