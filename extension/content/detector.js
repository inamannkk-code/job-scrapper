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

    // 1. Level 1: Try JSON-LD Schema.org
    let jobs = window.JsonLdExtractor ? window.JsonLdExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      return {
        strategy: "json-ld",
        level: 1,
        page_type: jobs.length === 1 ? "detail" : "listing",
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 2. Level 1: Try Known ATS Extractors
    jobs = window.AtsExtractor ? window.AtsExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      return {
        strategy: "ats-specific",
        level: 1,
        page_type: jobs.length === 1 ? "detail" : "listing",
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 3. Level 2: Try Generic DOM Card Heuristics
    jobs = window.GenericExtractor ? window.GenericExtractor.extract() : [];
    if (jobs && jobs.length > 0) {
      return {
        strategy: "generic-dom",
        level: 2,
        page_type: jobs.length === 1 ? "detail" : "listing",
        jobs: jobs,
        pagination: pagination,
        source: { url: url, domain: hostname }
      };
    }

    // 4. Level 3: Candidate for AI Fallback
    const cleanText = window.JobCleaner ? window.JobCleaner.getCleanPageText() : "";
    return {
      strategy: "ai-fallback",
      level: 3,
      page_type: "unknown",
      jobs: [],
      pagination: pagination,
      clean_content: cleanText,
      page_title: title,
      source: { url: url, domain: hostname }
    };
  }
};
