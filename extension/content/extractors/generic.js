/**
 * Level 2: Generic DOM Card Extractor
 * Identifies repeating job cards on search result and listing pages
 * using structural heuristics without hardcoding site-specific selectors.
 */
window.GenericExtractor = {
  getCleanTitle: function (link) {
    if (!link) return "";
    // Priority 1: Inner heading element inside the anchor
    const heading = link.querySelector("h1, h2, h3, h4, [class*='title'], [data-title], strong");
    if (heading) {
      const hText = (heading.innerText || heading.textContent || "").trim();
      if (hText.length >= 3 && hText.length <= 180) {
        return hText;
      }
    }
    // Priority 2: Filter lines of text inside the link to find the true title
    const lines = (link.innerText || link.textContent || "")
      .split("\n")
      .map(l => l.trim())
      .filter(l => (
        l.length >= 3 &&
        l.length <= 180 &&
        !/^(today|yesterday|\d+\s*(?:days?|hours?|mins?)\s*ago|remote|hybrid|on-site|full[\s-]time|part[\s-]time|contract|permanent|\$|€|£|₹|apply|save|view|featured|urgently hiring|share|share job|save job|read more|apply now|favorite search|create alert|sort)/i.test(l)
      ));

    if (lines.length > 0) {
      return lines[0];
    }

    const fallbackText = (link.innerText || link.textContent || "").trim();
    if (/^(save job|share job|apply now|read more|save|share|apply)$/i.test(fallbackText)) {
      return "";
    }

    return fallbackText.slice(0, 150);
  },

  extract: function (rootDoc = document, baseUrl = (window.location ? window.location.href : "")) {
    const doc = rootDoc || document;
    const jobs = [];
    const seenUrls = new Set();

    // Strategy A: Detect repeating containers containing job links
    const jobLinkSelectors = [
      "a[href*='/job/']", "a[href*='/jobs/']", "a[href*='/career/']",
      "a[href*='/careers/']", "a[href*='/position/']", "a[href*='/positions/']",
      "a[href*='/opening/']", "a[href*='/vacancy/']", "a[data-job-id]",
      "a[id*='job']", "a[class*='job-title']", "a[class*='jobTitle']",
      "a[class*='job-card']", "a[class*='jobCard']", "a[class*='job_card']",
      "a[href*='job-results']", "a[href*='job-details']", "a[href*='job_details']",
      "a[href*='#/job']", "a[href*='#job']", "a[href*='jobId=']", "a[href*='job_id=']",
      "a[href*='position_id=']", "a[href*='/viewjob']", "a[href*='/rc/clk']",
      "a[data-jk]", "a[data-qa*='job-title']", "a[data-testid*='job-title']"
    ];

    let links = Array.from(doc.querySelectorAll(jobLinkSelectors.join(", ")));

    // Fallback search: If link query returned < 2 links, look for links inside repeating card elements
    if (links.length < 2) {
      const cardContainers = Array.from(doc.querySelectorAll(
        "[class*='job-card'], [class*='jobCard'], [class*='resultContent'], [class*='jobItem'], [class*='job-item'], [class*='job_item'], li[class*='job'], article[class*='job'], div[class*='job-list'] > div"
      ));
      cardContainers.forEach(card => {
        const candidateLink = card.querySelector("a[href]");
        if (candidateLink && !links.includes(candidateLink)) {
          links.push(candidateLink);
        }
      });
    }

    // Filter out generic navigation links like "/jobs" or "/careers"
    const validJobLinks = links.filter(link => {
      const rawHref = link.getAttribute("href") || link.href;
      if (!rawHref) return false;
      const lower = rawHref.toLowerCase();
      if (
        lower === "#" || lower.startsWith("javascript:") ||
        lower.endsWith("/jobs") || lower.endsWith("/jobs/") ||
        lower.endsWith("/careers") || lower.endsWith("/careers/") ||
        lower.endsWith("/positions") || lower.endsWith("/positions/")
      ) {
        return false;
      }

      // Ensure title candidate has reasonable length
      const titleCandidate = this.getCleanTitle(link);
      return titleCandidate.length >= 3 && titleCandidate.length <= 180;
    });

    if (validJobLinks.length >= 2) {
      validJobLinks.forEach(link => {
        let absUrl = link.href;
        try {
          absUrl = new URL(link.getAttribute("href") || link.href, baseUrl || window.location.href).href;
        } catch {
          absUrl = link.href;
        }

        if (seenUrls.has(absUrl)) return;
        seenUrls.add(absUrl);

        const card = this.findCardContainer(link, doc);
        const job = this.extractFromCard(card, link, absUrl, doc);
        if (job && job.title) {
          jobs.push(job);
        }
      });

      if (jobs.length > 0) return jobs;
    }

    // Strategy B: Detect individual job posting page if not a list
    const singleJob = this.detectSingleJobDetail();
    if (singleJob) {
      jobs.push(singleJob);
    }

    return jobs;
  },

  findCardContainer: function (link, rootDoc) {
    const doc = rootDoc || document;
    let curr = link.parentElement;
    let depth = 0;
    while (curr && depth < 5 && curr !== doc.body) {
      const tag = curr.tagName.toLowerCase();
      const cls = (curr.className || "").toString().toLowerCase();
      if (tag === "li" || tag === "article" || cls.includes("card") || cls.includes("item") || cls.includes("result") || cls.includes("row")) {
        return curr;
      }
      curr = curr.parentElement;
      depth++;
    }
    return link.parentElement || link;
  },

  extractFromCard: function (card, link, resolvedUrl, rootDoc) {
    const doc = rootDoc || document;
    const rawTitle = this.getCleanTitle(link);
    if (!rawTitle || rawTitle.length < 3) return null;
    if (/^(save job|share job|apply now|read more|save|share|apply|favorite search|create alert|sort)$/i.test(rawTitle.trim())) {
      return null;
    }

    const searchScope = (card && card !== link) ? card : link;

    // Search card for company name
    let company = "Unknown";
    const companyEl = searchScope.querySelector(
      "[data-company], .company, .company-name, .employer, [class*='company'], [class*='employer'], [class*='hiring-organization']"
    );
    if (companyEl && companyEl !== link && companyEl.innerText.trim() !== rawTitle) {
      company = companyEl.innerText.trim();
    } else {
      company = (doc.title || document.title || "").split(" - ")[0] || "Company";
    }

    // Search card for location
    let location = "Not specified";
    const locEl = searchScope.querySelector("[data-location], .location, [class*='location'], [class*='city'], .place");
    if (locEl && locEl !== link && locEl.innerText.trim() !== rawTitle) {
      location = locEl.innerText.trim();
    } else {
      const allText = searchScope.innerText || "";
      if (/remote/i.test(allText)) {
        location = "Remote";
      }
    }

    // Search card for salary
    const cardText = searchScope ? (searchScope.innerText || "") : "";
    let salary = window.SalaryExtractor ? window.SalaryExtractor.extract(searchScope, cardText) : null;

    // Remote detection
    let remoteType = "UNKNOWN";
    if (/remote/i.test(cardText) || /remote/i.test(rawTitle)) {
      remoteType = "REMOTE";
    } else if (/hybrid/i.test(cardText)) {
      remoteType = "HYBRID";
    } else if (/on-site|onsite/i.test(cardText)) {
      remoteType = "ONSITE";
    }

    // Extract description: check for card snippet or description container
    let description = null;
    const descSelectors = [
      ".job-snippet", ".job-description", ".summary", ".description",
      "[data-test='job-snippet']", ".jobCard-snippet", ".job-desc",
      "p.snippet", ".result-item-description", "div[class*='description']",
      "div[class*='snippet']"
    ];
    for (const sel of descSelectors) {
      const el = searchScope.querySelector(sel);
      if (el && el !== link && el.innerText.trim().length > 20) {
        description = el.innerText.trim();
        break;
      }
    }

    // Fallback: Check if there is an active split-view / side drawer detail on the page matching this job
    if (!description) {
      const sidePane = doc.querySelector(
        "#jobsearch-ViewjobPaneWrapper, .jobsearch-JobComponent, .job-details-pane, [data-component='job-details'], .job-description-view"
      );
      if (sidePane && (sidePane.innerText.includes(rawTitle) || (company !== "Unknown" && sidePane.innerText.includes(company)))) {
        description = sidePane.innerText.trim().substring(0, 5000);
      }
    }

    // Fallback 2: If card has clean informative text lines beyond title and meta, use as card summary
    if (!description && searchScope) {
      const cardLines = (searchScope.innerText || "")
        .split("\n")
        .map(l => l.trim())
        .filter(l => (
          l.length > 3 &&
          l !== rawTitle &&
          l !== company &&
          l !== location &&
          (!salary || !l.includes(salary)) &&
          !/^(read more|apply now|save job|share job|favorite search|interface navigation|view job|click here|apply)/i.test(l)
        ));
      if (cardLines.length > 0) {
        description = cardLines.join(" • ");
      }
    }

    // Employment type detection
    let employmentType = null;
    if (/full[\s-]time/i.test(cardText)) {
      employmentType = "Full-time";
    } else if (/part[\s-]time/i.test(cardText)) {
      employmentType = "Part-time";
    } else if (/contract(?:or)?|freelance|temporary|temp\b/i.test(cardText)) {
      employmentType = "Contract";
    } else if (/intern(?:ship)?\b/i.test(cardText)) {
      employmentType = "Internship";
    }

    return {
      title: rawTitle,
      company: company,
      location: location,
      salary: salary,
      job_url: resolvedUrl || link.href,
      description: description,
      remote_type: remoteType,
      employment_type: employmentType,
      extractor: "generic-dom-cards"
    };
  },

  detectSingleJobDetail: function () {
    // Check if this page appears to be an individual job detail page
    const h1 = document.querySelector("h1");
    if (!h1) return null;

    const titleText = h1.innerText.trim();
    if (!titleText || titleText.length < 3 || titleText.length > 150) return null;

    // Check for common job description containers
    const descContainer = document.querySelector(
      ".job-description, #job-description, [data-job-description], " +
      ".job-details, #job-details, [class*='job-description'], div.prose, .prose, " +
      "[class*='description'], [class*='job-body'], [data-testid*='job-description'], article, main"
    );
    const fullText = descContainer ? descContainer.innerText : document.body.innerText;

    const hasJobKeywords = /responsibilities|qualifications|requirements|about the role|apply now|experience|overview|compensation/i.test(fullText);
    if (!hasJobKeywords) return null;

    // Extract company
    let company = "Unknown";
    const compEl = document.querySelector(".company, .employer, [class*='company'], [class*='employer']");
    if (compEl && compEl !== h1) {
      company = compEl.innerText.trim();
    } else {
      const parts = document.title.split(/[-|–]/);
      if (parts.length > 1) {
        company = parts[1].trim();
      }
    }

    // Extract location
    const locEl = document.querySelector(".location, [class*='location']");
    const location = locEl ? locEl.innerText.trim() : "Not specified";

    let descText = null;
    if (descContainer && descContainer.innerText.trim().length > 50) {
      descText = descContainer.innerText.trim();
    } else if (window.JobCleaner) {
      descText = window.JobCleaner.getCleanPageText(document.body);
    } else {
      descText = fullText.trim();
    }

    // Detect salary from detail page
    let salary = window.SalaryExtractor ? window.SalaryExtractor.extract(descContainer || document.body, fullText) : null;

    // Detect employment type from detail page
    let employmentType = null;
    if (/full[\s-]time/i.test(fullText)) {
      employmentType = "Full-time";
    } else if (/part[\s-]time/i.test(fullText)) {
      employmentType = "Part-time";
    } else if (/contract(?:or)?|freelance|temporary|temp\b/i.test(fullText)) {
      employmentType = "Contract";
    } else if (/intern(?:ship)?\b/i.test(fullText)) {
      employmentType = "Internship";
    }

    return {
      title: titleText,
      company: company,
      location: location,
      salary: salary,
      job_url: window.location.href,
      description: descText ? descText.substring(0, 15000) : null,
      remote_type: /remote/i.test(fullText) ? "REMOTE" : "UNKNOWN",
      employment_type: employmentType,
      extractor: "generic-single-detail"
    };
  }
};
