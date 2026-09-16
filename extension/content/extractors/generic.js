/**
 * Level 2: Generic DOM Card Extractor
 * Identifies repeating job cards on search result and listing pages
 * using structural heuristics without hardcoding site-specific selectors.
 */
window.GenericExtractor = {
  extract: function (rootDoc = document, baseUrl = window.location.href) {
    const doc = rootDoc || document;
    const jobs = [];
    const seenUrls = new Set();

    // Strategy A: Detect repeating containers containing job links
    const jobLinkSelectors = [
      "a[href*='/job/']", "a[href*='/jobs/']", "a[href*='/career/']",
      "a[href*='/careers/']", "a[href*='/position/']", "a[href*='/positions/']",
      "a[href*='/opening/']", "a[href*='/vacancy/']", "a[data-job-id]",
      "a[id*='job']", "a[class*='job-title']", "a[class*='jobTitle']"
    ];

    const links = Array.from(doc.querySelectorAll(jobLinkSelectors.join(", ")));
    
    // Filter out generic navigation links like "/jobs" or "/careers"
    const validJobLinks = links.filter(link => {
      const rawHref = link.getAttribute("href") || link.href;
      if (!rawHref || rawHref.endsWith("/jobs") || rawHref.endsWith("/jobs/") || rawHref.endsWith("/careers") || rawHref.endsWith("/careers/")) {
        return false;
      }
      const text = (link.innerText || link.textContent || "").trim();
      return text.length >= 3 && text.length <= 150;
    });

    if (validJobLinks.length >= 2) {
      validJobLinks.forEach(link => {
        let absUrl = link.href;
        try {
          absUrl = new URL(link.getAttribute("href") || link.href, baseUrl).href;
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

  findCardContainer: function (link) {
    let curr = link.parentElement;
    let depth = 0;
    while (curr && depth < 5 && curr !== document.body) {
      // If parent has multiple child elements or class containing card/item/result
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
    const rawTitle = (link.innerText || link.textContent || "").trim();
    if (!rawTitle) return null;

    // Search card for company name
    let company = "Unknown";
    const companyEl = card.querySelector("[data-company], .company, .company-name, .employer, [class*='company'], [class*='employer'], [class*='hiring-organization']");
    if (companyEl && companyEl !== link) {
      company = companyEl.innerText.trim();
    } else {
      // Fallback: title attribute or document title
      company = (doc.title || document.title || "").split(" - ")[0] || "Company";
    }

    // Search card for location
    let location = "Not specified";
    const locEl = card.querySelector("[data-location], .location, [class*='location'], [class*='city'], .place");
    if (locEl && locEl !== link) {
      location = locEl.innerText.trim();
    }

    // Search card for salary
    let salary = null;
    const salaryRegex = /(\$|€|£|₹|USD|EUR|GBP|INR)\s?[\d,]+(\s*-\s*[\d,]+)?(\s*(k|K|k\/yr|per year|hourly|p\.a\.|\/hr))?/i;
    const cardText = card.innerText || "";
    const salaryMatch = cardText.match(salaryRegex);
    if (salaryMatch) {
      salary = salaryMatch[0].trim();
    }

    // Remote detection
    let remoteType = "UNKNOWN";
    if (/remote/i.test(cardText) || /remote/i.test(rawTitle)) {
      remoteType = "REMOTE";
    } else if (/hybrid/i.test(cardText)) {
      remoteType = "HYBRID";
    } else if (/on-site|onsite/i.test(cardText)) {
      remoteType = "ONSITE";
    }

    return {
      title: rawTitle,
      company: company,
      location: location,
      salary: salary,
      job_url: resolvedUrl || link.href,
      description: null,
      remote_type: remoteType,
      extractor: "generic-dom-cards"
    };
  },

  detectSingleJobDetail: function () {
    // Check if this page appears to be an individual job detail page
    const h1 = document.querySelector("h1");
    if (!h1) return null;

    const titleText = h1.innerText.trim();
    if (!titleText || titleText.length < 3 || titleText.length > 120) return null;

    // Check for common job description containers
    const descContainer = document.querySelector(".job-description, #job-description, [data-job-description], article, main");
    const fullText = descContainer ? descContainer.innerText : document.body.innerText;

    const hasJobKeywords = /responsibilities|qualifications|requirements|about the role|apply now|experience/i.test(fullText);
    if (!hasJobKeywords) return null;

    // Extract company
    let company = "Unknown";
    const compEl = document.querySelector(".company, .employer, [class*='company']");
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

    return {
      title: titleText,
      company: company,
      location: location,
      salary: null,
      job_url: window.location.href,
      description: descContainer ? descContainer.innerText.trim().substring(0, 3000) : null,
      remote_type: /remote/i.test(fullText) ? "REMOTE" : "UNKNOWN",
      extractor: "generic-single-detail"
    };
  }
};
