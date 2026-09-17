/**
 * Level 1: Structured JSON-LD Schema.org / JobPosting Extractor
 */
window.JsonLdExtractor = {
  extract: function (rootDoc = document) {
    const doc = rootDoc || document;
    const jobs = [];
    const scripts = doc.querySelectorAll('script[type="application/ld+json"]');

    scripts.forEach(script => {
      try {
        const raw = script.textContent.trim();
        if (!raw) return;
        const data = JSON.parse(raw);

        const items = Array.isArray(data) ? data : (data["@graph"] || [data]);

        items.forEach(item => {
          if (this.isJobPosting(item)) {
            const parsed = this.parseJobPosting(item);
            if (parsed) {
              jobs.push(parsed);
            }
          }
        });
      } catch (e) {
        // Ignore malformed JSON-LD scripts
      }
    });

    return jobs;
  },

  isJobPosting: function (obj) {
    if (!obj || typeof obj !== "object") return false;
    const type = obj["@type"];
    if (typeof type === "string") {
      return type.toLowerCase().includes("jobposting");
    }
    if (Array.isArray(type)) {
      return type.some(t => String(t).toLowerCase().includes("jobposting"));
    }
    return false;
  },

  parseJobPosting: function (item) {
    if (!item.title && !item.name) return null;

    let company = "Unknown";
    if (item.hiringOrganization) {
      if (typeof item.hiringOrganization === "string") {
        company = item.hiringOrganization;
      } else if (item.hiringOrganization.name) {
        company = item.hiringOrganization.name;
      }
    }

    let location = "";
    if (item.jobLocation) {
      const loc = Array.isArray(item.jobLocation) ? item.jobLocation[0] : item.jobLocation;
      if (loc && loc.address) {
        if (typeof loc.address === "string") {
          location = loc.address;
        } else if (typeof loc.address === "object") {
          const parts = [
            loc.address.addressLocality,
            loc.address.addressRegion,
            loc.address.addressCountry
          ].filter(Boolean);
          location = parts.join(", ");
        }
      }
    }

    if (item.applicantLocationRequirements && !location) {
      location = item.applicantLocationRequirements.name || "Remote";
    }

    let remoteType = "UNKNOWN";
    if (item.jobLocationType === "TELECOMMUTE" || /remote/i.test(location) || /remote/i.test(item.title)) {
      remoteType = "REMOTE";
    }

    let salary = "";
    if (item.baseSalary) {
      const bs = item.baseSalary;
      const value = bs.value || bs;
      if (typeof value === "object") {
        const min = value.minValue || value.value;
        const max = value.maxValue;
        const currency = bs.currency || value.currency || "USD";
        if (min && max) {
          salary = `${currency} ${min} - ${max}`;
        } else if (min) {
          salary = `${currency} ${min}`;
        }
      } else if (typeof value === "string" || typeof value === "number") {
        salary = String(value);
      }
    }

    let jobUrl = item.url || window.location.href;
    try {
      jobUrl = new URL(jobUrl, window.location.href).href;
    } catch (_) {}

    return {
      title: item.title || item.name,
      company: company,
      location: location || "Not specified",
      salary: salary || null,
      description: item.description ? this.cleanHtml(item.description) : null,
      employment_type: Array.isArray(item.employmentType) ? item.employmentType.join(", ") : item.employmentType || null,
      remote_type: remoteType,
      job_url: jobUrl,
      extractor: "json-ld"
    };
  },

  cleanHtml: function (htmlStr) {
    if (!htmlStr) return "";
    const tmp = document.createElement("div");
    tmp.innerHTML = htmlStr;
    return (tmp.innerText || tmp.textContent || "").trim();
  }
};
