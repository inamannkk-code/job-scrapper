import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(val?: number, currency: string = "USD"): string {
  if (val === undefined || val === null) return "-";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: currency,
    maximumFractionDigits: 0,
  }).format(val);
}

export function formatSalary(min?: number, max?: number, currency: string = "USD", raw?: string): string {
  if (min !== undefined && min !== null && max !== undefined && max !== null) {
    return `${formatCurrency(min, currency)} - ${formatCurrency(max, currency)}`;
  }
  if (min !== undefined && min !== null) {
    return `From ${formatCurrency(min, currency)}`;
  }
  if (max !== undefined && max !== null) {
    return `Up to ${formatCurrency(max, currency)}`;
  }
  return raw || "Not specified";
}

export function getUserTimezone(): string {
  if (typeof window === "undefined") return "UTC";
  try {
    const saved = localStorage.getItem("job_scraper_timezone");
    if (saved && saved !== "auto") return saved;
  } catch (e) {}
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function setUserTimezone(tz: string): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem("job_scraper_timezone", tz);
    window.dispatchEvent(new CustomEvent("job-scraper-tz-change", { detail: tz }));
  } catch (e) {}
}

export function formatDate(dateString?: string, customTz?: string): string {
  if (!dateString) return "-";
  try {
    // If dateString is in ISO format or timestamp
    let d = new Date(dateString);
    if (isNaN(d.getTime())) {
      // Try appending Z if no timezone offset
      if (!dateString.endsWith("Z") && !dateString.includes("+")) {
        d = new Date(dateString + "Z");
      }
    }
    if (isNaN(d.getTime())) return dateString;

    const tz = customTz || getUserTimezone();
    const formatter = new Intl.DateTimeFormat("en-US", {
      timeZone: tz,
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      timeZoneName: "short",
    });
    return formatter.format(d);
  } catch {
    return dateString;
  }
}

export function formatShortDate(dateString?: string, customTz?: string): string {
  if (!dateString) return "-";
  try {
    let d = new Date(dateString);
    if (isNaN(d.getTime()) && !dateString.endsWith("Z") && !dateString.includes("+")) {
      d = new Date(dateString + "Z");
    }
    if (isNaN(d.getTime())) return dateString;

    const tz = customTz || getUserTimezone();
    return new Intl.DateTimeFormat("en-US", {
      timeZone: tz,
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(d);
  } catch {
    return dateString;
  }
}

export function formatRelativeTime(dateString?: string): string {
  if (!dateString) return "-";
  try {
    let d = new Date(dateString);
    if (isNaN(d.getTime()) && !dateString.endsWith("Z") && !dateString.includes("+")) {
      d = new Date(dateString + "Z");
    }
    if (isNaN(d.getTime())) return dateString;

    const now = new Date();
    const diffMs = now.getTime() - d.getTime();
    const diffSecs = Math.floor(diffMs / 1000);
    const diffMins = Math.floor(diffSecs / 60);
    const diffHours = Math.floor(diffMins / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffSecs < 10) return "Just now";
    if (diffSecs < 60) return `${diffSecs}s ago`;
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return `${diffDays}d ago`;
    return formatDate(dateString);
  } catch {
    return dateString;
  }
}

