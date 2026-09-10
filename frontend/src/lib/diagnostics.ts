export type DiagnosticCategory =
  | "CLOUDFLARE"
  | "TIMEOUT"
  | "NETWORK"
  | "DATABASE"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "SSRF"
  | "RATE_LIMIT"
  | "EMPTY_CATALOG"
  | "GENERAL";

export interface DiagnosticReport {
  category: DiagnosticCategory;
  badge: string;
  badgeVariant: "destructive" | "warning" | "secondary" | "default";
  title: string;
  explanation: string;
  suggestion: string;
  statusCode?: number;
  url?: string;
  domain?: string;
  timestamp: string;
  rawError: string;
}

export function diagnoseError(err: any, contextUrl?: string): DiagnosticReport {
  const now = new Date().toLocaleTimeString();
  const rawError = typeof err === "string" ? err : err?.message || JSON.stringify(err);
  const lower = rawError.toLowerCase();
  const statusCode: number | undefined = err?.statusCode || (typeof err?.status === "number" ? err.status : undefined);

  let domain = "";
  if (contextUrl) {
    try {
      domain = new URL(contextUrl).hostname;
    } catch {
      domain = contextUrl;
    }
  }

  // Check if backend already sent structured diagnostic details
  const diag = err?.diagnosticDetails || (typeof err === "object" && err?.explanation ? err : null);
  if (diag?.block_type === "CLOUDFLARE_TURNSTILE" || diag?.category === "CLOUDFLARE_TURNSTILE") {
    return {
      category: "CLOUDFLARE",
      badge: "Cloudflare Turnstile",
      badgeVariant: "warning",
      title: "Anti-Bot Verification Detected (Cloudflare)",
      explanation:
        diag.explanation ||
        `The target website (${domain || "target domain"}) protects its job listings with Cloudflare Bot Management (Turnstile Captcha). Automated web crawlers receive an interactive verification interstitial ('Just a moment...') which prevents automated scraping.`,
      suggestion:
        diag.suggestion ||
        "Automated headless scraping is blocked on this specific domain. Search for the employer's direct ATS career board (e.g. Greenhouse, Lever, Workday) or public job platforms (e.g. JobLeads, LinkedIn).",
      statusCode: statusCode || 403,
      url: contextUrl,
      domain: domain || diag.domain,
      timestamp: now,
      rawError,
    };
  }

  if (diag?.category === "DATABASE" || lower.includes("stringdatarighttruncationerror") || lower.includes("value too long for type")) {
    return {
      category: "DATABASE",
      badge: "Database Schema Mismatch",
      badgeVariant: "destructive",
      title: "Database Column Length Exceeded",
      explanation:
        diag?.explanation ||
        "PostgreSQL rejected saving this source or job record because an ATS type or enum string exceeded the old VARCHAR(10) column limit.",
      suggestion:
        diag?.suggestion ||
        "Please run 'alembic upgrade head' or pull the latest code on your Azure server (git reset --hard origin/main && git pull origin main) so the expanded VARCHAR(64) columns are applied.",
      statusCode: statusCode || 500,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 1. Cloudflare / Anti-Bot Detection
  if (
    lower.includes("cloudflare") ||
    lower.includes("turnstile") ||
    lower.includes("just a moment") ||
    lower.includes("challenges.cloudflare.com") ||
    lower.includes("managed challenge") ||
    lower.includes("security verification")
  ) {
    return {
      category: "CLOUDFLARE",
      badge: "Cloudflare Turnstile",
      badgeVariant: "warning",
      title: "Anti-Bot Verification Detected (Cloudflare)",
      explanation: `The target website (${domain || "target domain"}) protects its job catalog with Cloudflare Bot Management (Turnstile Captcha). Automated web crawlers receive an interactive verification interstitial ('Just a moment...') instead of the HTML job listing.`,
      suggestion:
        "Automated headless scraping is blocked on this specific domain. Search for the employer's direct ATS career board (e.g. Greenhouse, Lever, Workday) or public job platforms (e.g. JobLeads, LinkedIn) which do not enforce interactive captcha challenges.",
      statusCode: statusCode || 403,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 2. Request Timeout / Gateway Timeout
  if (
    lower.includes("timeout") ||
    lower.includes("timed out") ||
    lower.includes("504") ||
    lower.includes("408") ||
    lower.includes("gateway timeout") ||
    lower.includes("took longer than")
  ) {
    return {
      category: "TIMEOUT",
      badge: "Connection Timeout",
      badgeVariant: "warning",
      title: "Request Timed Out (>25s)",
      explanation: `The target server or crawler took longer than 25-30 seconds to respond. The target website (${domain || "server"}) may be experiencing high latency, downtime, or stalling on complex JavaScript challenges.`,
      suggestion:
        "Verify that the URL opens quickly in your regular browser. If the page is very heavy or features endless scrolling, try targeting a specific category subpage instead of the root directory.",
      statusCode: statusCode || 504,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 3. Network / Connection Refused / Azure Firewall
  if (
    lower.includes("failed to fetch") ||
    lower.includes("failed to connect") ||
    lower.includes("networkerror") ||
    lower.includes("econnrefused") ||
    lower.includes("connection refused")
  ) {
    return {
      category: "NETWORK",
      badge: "Network / Port Blocked",
      badgeVariant: "destructive",
      title: "Backend API Unreachable",
      explanation:
        "The frontend could not establish a network connection with the backend API. On Azure, this typically occurs if the host port (8010) is blocked by cloud network security groups (NSG), or if the backend container is restarting.",
      suggestion:
        "Ensure your browser requests are routing through the same-origin Next.js reverse proxy (/api/backend). On Azure, run 'docker compose ps' to verify the backend container is healthy.",
      statusCode: statusCode || 502,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 4. Rate Limiting (429)
  if (lower.includes("429") || lower.includes("too many requests") || lower.includes("rate limit")) {
    return {
      category: "RATE_LIMIT",
      badge: "Rate Limited (429)",
      badgeVariant: "warning",
      title: "Rate Limit Exceeded",
      explanation: `The target server (${domain || "target"}) returned HTTP 429 Too Many Requests. Automated crawlers sent requests faster than the site's rate limit allows.`,
      suggestion:
        "Increase the 'Rate Limit Delay' setting in source configuration (e.g. to 3.0s or 5.0s) and pause ingestion for a few minutes before retrying.",
      statusCode: 429,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 5. HTTP 403 Forbidden
  if (statusCode === 403 || lower.includes("403") || lower.includes("forbidden") || lower.includes("access denied")) {
    return {
      category: "FORBIDDEN",
      badge: "HTTP 403 Forbidden",
      badgeVariant: "destructive",
      title: "Access Forbidden by Target Server",
      explanation: `The target server (${domain || "target"}) actively rejected the request. This occurs when the website detects automated crawlers, blocks cloud IP ranges, or restricts geographic access.`,
      suggestion:
        "Check whether this website requires user authentication, blocks non-residential IPs, or is restricted to certain countries.",
      statusCode: 403,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 6. HTTP 404 Not Found
  if (statusCode === 404 || lower.includes("404") || lower.includes("not found")) {
    return {
      category: "NOT_FOUND",
      badge: "HTTP 404 Not Found",
      badgeVariant: "secondary",
      title: "Page or Endpoint Not Found",
      explanation: `The requested path could not be found on ${domain || "the server"}. The job posting or careers page may have been moved, expired, or deleted.`,
      suggestion:
        "Verify the URL in your web browser. Ensure you did not include trailing characters or invalid query parameters.",
      statusCode: 404,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 7. SSRF Security Block
  if (lower.includes("ssrf") || lower.includes("private") || lower.includes("loopback") || lower.includes("reserved ip")) {
    return {
      category: "SSRF",
      badge: "SSRF Protection",
      badgeVariant: "destructive",
      title: "Security Policy Blocked URL",
      explanation:
        "The provided URL resolved to a private, loopback, or internal IP address (e.g. localhost, 127.0.0.1, 10.x.x.x, 192.168.x.x). Server-Side Request Forgery (SSRF) security filters block internal destinations.",
      suggestion: "Please enter a publicly accessible internet URL with HTTP or HTTPS.",
      statusCode: 400,
      url: contextUrl,
      domain,
      timestamp: now,
      rawError,
    };
  }

  // 8. General / Fallback
  return {
    category: "GENERAL",
    badge: statusCode ? `HTTP ${statusCode}` : "Application Error",
    badgeVariant: "destructive",
    title: "Action Execution Error",
    explanation: diag?.explanation || rawError || "An unexpected error occurred while executing this operation.",
    suggestion: diag?.suggestion || "Review the technical details below and verify your network and server logs.",
    statusCode,
    url: contextUrl,
    domain,
    timestamp: now,
    rawError,
  };
}
