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

export function formatDate(dateString?: string): string {
  if (!dateString) return "-";
  try {
    const d = new Date(dateString);
    return new Intl.DateTimeFormat("en-US", {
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
