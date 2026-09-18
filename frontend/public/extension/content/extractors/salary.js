/**
 * Level 1 & 2: Comprehensive Salary Extractor Utility
 * Combines DOM selector matching and multi-pattern regex parsing
 * to capture salaries, hourly rates, and compensation ranges accurately.
 */
window.SalaryExtractor = {
  extract: function (container, fullText = "") {
    // 1. Primary: Search for dedicated salary DOM elements
    if (container && container.querySelector) {
      const selectors = [
        "[class*='salary']", "[class*='compensation']", "[class*='pay-range']",
        "[class*='pay']", "[class*='remuneration']", "[class*='wage']", "[class*='rate']",
        "[data-test*='salary']", "[data-test*='compensation']",
        "[data-testid*='salary']", "[data-testid*='compensation']",
        "[data-qa*='salary']", "[aria-label*='salary']", "[aria-label*='compensation']",
        ".salary-snippet", ".metadata-salary", ".jobCard-primary-item", ".attribute_snippet"
      ];

      for (const sel of selectors) {
        const el = container.querySelector(sel);
        if (el) {
          const txt = (el.innerText || el.textContent || "").trim();
          if (txt.length >= 3 && txt.length <= 120 && /[\d\$€£₹¥]|usd|eur|gbp|cad|aud|inr|k\b/i.test(txt)) {
            const cleaned = txt.replace(/^(Salary|Pay|Compensation|Remuneration|Rate):\s*/i, "").trim();
            if (cleaned && cleaned.length >= 3) {
              return cleaned;
            }
          }
        }
      }
    }

    // 2. Fallback: Search combined text using comprehensive regex patterns
    const textToSearch = (container ? (container.innerText || "") : "") + " " + (fullText || "");
    if (!textToSearch.trim()) return null;

    // Pattern A: Currency symbol/code prefix or suffix with range (e.g. $80,000 - $120,000 / year, £50k to £70k, 100,000 - 150,000 USD)
    const patternA = /(?:(?:Salary|Pay|Compensation|Remuneration|Rate|Package):\s*)?(?:(?:\$|€|£|₹|¥|USD|EUR|GBP|CAD|AUD|SGD|INR)\s?[\d,]+(?:\.\d+)?(?:\s*(?:k|K)\b)?(?:\s*(?:-|to|–|—)\s*(?:\$|€|£|₹|¥|USD|EUR|GBP|CAD|AUD|SGD|INR)?\s?[\d,]+(?:\.\d+)?(?:\s*(?:k|K)\b)?)?|\b[\d,]+(?:\.\d+)?(?:\s*(?:k|K)\b)?\s*(?:-|to|–|—)\s*[\d,]+(?:\.\d+)?(?:\s*(?:k|K)\b)?\s*(?:\$|€|£|₹|¥|USD|EUR|GBP|CAD|AUD|SGD|INR))\s*(?:\/|\bper\b|\ba\b|\ban\b)?\s*(?:yr|year|annually|annual|p\.a\.|hr|hour|hourly|day|daily|month|monthly)?/i;
    const matchA = textToSearch.match(patternA);
    if (matchA && matchA[0] && matchA[0].trim().length >= 3) {
      return matchA[0].trim();
    }

    // Pattern B: 'k' range notation (e.g. "80k - 120k", "$80k-$120k", "£60k - £80k a year")
    const patternB = /(?:\$|€|£|₹|¥|USD|EUR|GBP)?\s*[\d]{2,3}\s?k\s*(?:-|to|–|—)\s*(?:\$|€|£|₹|¥|USD|EUR|GBP)?\s*[\d]{2,3}\s?k(?:\s*(?:\/|\bper\b|\ba\b|\ban\b)?\s*(?:year|yr|hr|hour|day|p\.a\.))?/i;
    const matchB = textToSearch.match(patternB);
    if (matchB && matchB[0] && matchB[0].trim().length >= 3) {
      return matchB[0].trim();
    }

    // Pattern C: European dot formatting (e.g. "€50.000 - €70.000", "50.000 EUR")
    const patternC = /(?:\$|€|£|₹|¥|USD|EUR|GBP)\s?[\d]{2,3}\.[\d]{3}(?:\s*(?:-|to|–|—)\s*(?:\$|€|£|₹|¥|USD|EUR|GBP)?\s?[\d]{2,3}\.[\d]{3})?/i;
    const matchC = textToSearch.match(patternC);
    if (matchC && matchC[0] && matchC[0].trim().length >= 3) {
      return matchC[0].trim();
    }

    // Pattern D: Hourly or Daily rate ranges (e.g. "$45.00 - $60.00/hr", "£35 - £50 per hour", "£400 - £500 a day")
    const patternD = /(?:\$|€|£|₹|¥|USD|EUR|GBP)\s?[\d]+(?:\.\d+)?\s*(?:-|to|–|—)\s*(?:\$|€|£|₹|¥|USD|EUR|GBP)?\s?[\d]+(?:\.\d+)?\s*(?:\/|\bper\b|\ba\b|\ban\b)\s*(?:hr|hour|hourly|day|daily)/i;
    const matchD = textToSearch.match(patternD);
    if (matchD && matchD[0] && matchD[0].trim().length >= 3) {
      return matchD[0].trim();
    }

    return null;
  }
};
