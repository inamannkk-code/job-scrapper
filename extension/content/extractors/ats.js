/**
 * Level 1: Known ATS DOM Extractor (Greenhouse, Lever, Ashby, Workday, etc.)
 */
window.AtsExtractor = {
  detectAts: function () {
    const host = window.location.hostname.toLowerCase();
    const html = document.documentElement.outerHTML;

    if (host.includes("greenhouse.io") || document.querySelector("#app_body, .opening, [data-mapped-fields]")) {
      return "greenhouse";
    }
    if (host.includes("lever.co") || document.querySelector(".posting, .posting-title, .lever-jobs")) {
      return "lever";
    }
    if (host.includes("ashbyhq.com") || document.querySelector("[data-ashby-job-board], .ashby-job-posting-wrapper")) {
      return "ashby";
    }
    if (host.includes("myworkdayjobs.com") || document.querySelector("[data-automation-id='jobResults'], [data-automation-id='jobPostingHeader']")) {
      return "workday";
    }
    return null;
  },

  extract: function () {
    const ats = this.detectAts();
    if (!ats) return [];

    switch (ats) {
      case "greenhouse":
        return this.extractGreenhouse();
      case "lever":
        return this.extractLever();
      case "ashby":
        return this.extractAshby();
      case "workday":
        return this.extractWorkday();
      default:
        return [];
    }
  },

  extractGreenhouse: function () {
    const jobs = [];
    // Check for listing items
    const openings = document.querySelectorAll(".opening");
    if (openings.length > 0) {
      openings.forEach(op => {
        const link = op.querySelector("a");
        const loc = op.querySelector(".location");
        if (link) {
          jobs.push({
            title: link.innerText.trim(),
            company: document.title.split("at ")[1] || "Company",
            location: loc ? loc.innerText.trim() : "Not specified",
            job_url: link.href,
            salary: null,
            description: null,
            remote_type: /remote/i.test(loc?.innerText || "") ? "REMOTE" : "UNKNOWN",
            extractor: "ats-greenhouse"
          });
        }
      });
      return jobs;
    }

    // Single job detail on Greenhouse
    const titleEl = document.querySelector(".app-title, h1.job-title");
    const compEl = document.querySelector(".company-name");
    const locEl = document.querySelector(".location");
    const bodyEl = document.querySelector("#content, #job-description");
    if (titleEl) {
      jobs.push({
        title: titleEl.innerText.trim(),
        company: compEl ? compEl.innerText.trim() : "Company",
        location: locEl ? locEl.innerText.trim() : "Not specified",
        job_url: window.location.href,
        salary: null,
        description: bodyEl ? bodyEl.innerText.trim() : null,
        remote_type: /remote/i.test(locEl?.innerText || "") ? "REMOTE" : "UNKNOWN",
        extractor: "ats-greenhouse-detail"
      });
    }

    return jobs;
  },

  extractLever: function () {
    const jobs = [];
    const postings = document.querySelectorAll(".posting");
    if (postings.length > 0) {
      postings.forEach(p => {
        const titleEl = p.querySelector("h5, [data-qa='posting-name'], .posting-title");
        const link = p.querySelector("a.posting-title, a.posting-btn-submit, a");
        const loc = p.querySelector(".sort-by-location, .posting-categories .location");
        const workplaceType = p.querySelector(".workplaceTypes");
        if (link && (titleEl || link.innerText)) {
          jobs.push({
            title: (titleEl ? titleEl.innerText : link.innerText).trim(),
            company: document.title.split(" - ")[0] || "Company",
            location: loc ? loc.innerText.trim() : "Not specified",
            job_url: link.href,
            salary: null,
            description: null,
            remote_type: /remote/i.test((loc?.innerText || "") + (workplaceType?.innerText || "")) ? "REMOTE" : "UNKNOWN",
            extractor: "ats-lever"
          });
        }
      });
      return jobs;
    }

    // Detail page
    const detailTitle = document.querySelector(".posting-headline h2");
    const detailLoc = document.querySelector(".posting-categories .location");
    const detailBody = document.querySelector(".section-wrapper.page-full-width");
    if (detailTitle) {
      jobs.push({
        title: detailTitle.innerText.trim(),
        company: document.title.split(" - ")[0] || "Company",
        location: detailLoc ? detailLoc.innerText.trim() : "Not specified",
        job_url: window.location.href,
        salary: null,
        description: detailBody ? detailBody.innerText.trim() : null,
        remote_type: /remote/i.test(detailLoc?.innerText || "") ? "REMOTE" : "UNKNOWN",
        extractor: "ats-lever-detail"
      });
    }

    return jobs;
  },

  extractAshby: function () {
    const jobs = [];
    const links = document.querySelectorAll("a[href*='/job/'], a[href*='/jobs/']");
    links.forEach(a => {
      const heading = a.querySelector("h3, h4, h2") || a;
      const text = heading.innerText.trim();
      if (text && text.length > 3 && !jobs.some(j => j.job_url === a.href)) {
        jobs.push({
          title: text,
          company: document.title.split(" ")[0] || "Company",
          location: "See posting",
          job_url: a.href,
          salary: null,
          description: null,
          remote_type: /remote/i.test(a.innerText) ? "REMOTE" : "UNKNOWN",
          extractor: "ats-ashby"
        });
      }
    });
    return jobs;
  },

  extractWorkday: function () {
    const jobs = [];
    const items = document.querySelectorAll("[data-automation-id='jobResults'] li, ul[role='list'] li");
    items.forEach(li => {
      const link = li.querySelector("a[data-automation-id='jobTitle'], a");
      if (link && link.href) {
        const title = link.innerText.trim();
        const loc = li.querySelector("[data-automation-id='locations'], .location");
        if (title) {
          jobs.push({
            title: title,
            company: document.title.split(" - ")[0] || "Company",
            location: loc ? loc.innerText.trim() : "Not specified",
            job_url: link.href,
            salary: null,
            description: null,
            remote_type: /remote/i.test(li.innerText) ? "REMOTE" : "UNKNOWN",
            extractor: "ats-workday"
          });
        }
      }
    });
    return jobs;
  }
};
