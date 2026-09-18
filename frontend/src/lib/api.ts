import {
  AnalyzeResponse,
  Category,
  ExportHistory,
  Folder,
  Job,
  JobStatus,
  LiveProgress,
  PaginatedResponse,
  ScrapeRun,
  Source,
} from "@/types";

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const isHttps = window.location.protocol === "https:";
    const envUrl = process.env.NEXT_PUBLIC_API_URL;

    // If website is on HTTPS and backend URL is HTTP, browser strictly blocks Mixed Content.
    // Force the same-origin Next.js reverse-proxy path to guarantee HTTPS delivery.
    if (isHttps && envUrl && envUrl.startsWith("http://")) {
      return "/api/backend";
    }

    // If user is accessing from localhost/127.0.0.1 (local dev)
    if (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1") {
      return (envUrl || "http://localhost:8000/api/v1").replace(/\/+$/, "");
    }

    // Deployed to remote (Azure VM, Docker, Custom Domain, etc.):
    // Route through relative Next.js rewrite path /api/backend.
    // This completely eliminates CORS, blocked backend ports on cloud firewalls, and mixed-content errors!
    return "/api/backend";
  }

  // Server-side (SSR, route handlers, next server)
  const serverUrl =
    process.env.BACKEND_INTERNAL_URL ||
    process.env.BACKEND_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://127.0.0.1:8000/api/v1";
  const trimmed = serverUrl.replace(/\/+$/, "");
  return trimmed.endsWith("/api/v1") ? trimmed : `${trimmed}/api/v1`;
}

async function fetcher<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const apiBase = getApiBaseUrl();
  const url = `${apiBase}${endpoint}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...options?.headers,
      },
    });
  } catch (networkErr: any) {
    const isLocalhost = url.includes("localhost") || url.includes("127.0.0.1");
    const isRelative = url.startsWith("/");
    let tip = "Please verify the backend service is running and accessible.";
    if (isLocalhost && typeof window !== "undefined" && window.location.hostname !== "localhost") {
      tip = "Frontend attempted to connect to localhost from a remote domain. Please configure BACKEND_URL or NEXT_PUBLIC_API_URL in your Azure environment variables.";
    } else if (isRelative) {
      tip = "Next.js proxy could not connect to the backend container. Verify BACKEND_URL in your Azure environment variables.";
    }
    console.error(`[API Network Error] ${url}:`, networkErr);
    throw new Error(`Failed to connect to backend (${url}): ${networkErr.message || "Network Error"}. ${tip}`);
  }

  if (!res.ok) {
    let errorDetail = `Request failed with status ${res.status}`;
    let diagnosticDetails: any = null;
    try {
      const errorJson = await res.json();
      if (typeof errorJson.detail === "object" && errorJson.detail !== null) {
        errorDetail = errorJson.detail.message || errorJson.detail.explanation || JSON.stringify(errorJson.detail);
        diagnosticDetails = errorJson.detail;
      } else {
        errorDetail = errorJson.detail || errorDetail;
        diagnosticDetails = errorJson.diagnostic_details || null;
      }
    } catch {
      const txt = await res.text();
      if (txt) errorDetail = txt;
    }
    const err = new Error(errorDetail) as any;
    err.statusCode = res.status;
    err.diagnosticDetails = diagnosticDetails;
    throw err;
  }

  return res.json();
}

export const api = {
  // Dashboard
  getDashboardMetrics: () => fetcher<any>("/dashboard/metrics"),
  getRecentRuns: () => fetcher<ScrapeRun[]>("/dashboard/recent-runs"),

  // Sources & Analyzer
  analyzeUrl: (url: string, is_ai_enabled: boolean = false) =>
    fetcher<AnalyzeResponse>("/sources/analyze", {
      method: "POST",
      body: JSON.stringify({ url, is_ai_enabled }),
    }),
  getSources: () => fetcher<Source[]>("/sources"),
  getSource: (id: number) => fetcher<Source>(`/sources/${id}`),
  createSource: (data: Partial<Source>) =>
    fetcher<Source>("/sources", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateSource: (id: number, data: Partial<Source>) =>
    fetcher<Source>(`/sources/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteSource: (id: number) =>
    fetcher<{ message: string }>(`/sources/${id}`, {
      method: "DELETE",
    }),
  triggerScrape: (id: number, keyword_query?: string) =>
    fetcher<{ message: string; source_id: number }>(
      `/sources/${id}/run${keyword_query ? `?keyword_query=${encodeURIComponent(keyword_query)}` : ""}`,
      { method: "POST" }
    ),
  stopScrape: (id: number) =>
    fetcher<{ message: string; source_id: number }>(`/sources/${id}/stop`, {
      method: "POST",
    }),
  getActiveRuns: () => fetcher<LiveProgress[]>("/sources/active-runs"),
  getLiveProgress: (runId: string) => fetcher<LiveProgress>(`/sources/runs/${runId}/live-progress`),

  // Jobs
  getJobs: (params: Record<string, any>) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, val]) => {
      if (val !== undefined && val !== null && val !== "") {
        query.append(key, String(val));
      }
    });
    return fetcher<PaginatedResponse<Job>>(`/jobs?${query.toString()}`);
  },
  getStatusCounts: (params?: Record<string, any>) => {
    const query = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, val]) => {
        if (
          val !== undefined &&
          val !== null &&
          val !== "" &&
          key !== "status" &&
          key !== "page" &&
          key !== "page_size"
        ) {
          query.append(key, String(val));
        }
      });
    }
    const qs = query.toString();
    return fetcher<Record<string, number>>(`/jobs/status-counts${qs ? `?${qs}` : ""}`);
  },
  getFilterSources: () =>
    fetcher<
      Array<{
        source_id: number;
        name: string;
        custom_name?: string | null;
        original_name?: string | null;
        domain?: string | null;
        favicon_url?: string | null;
        job_count: number;
      }>
    >("/jobs/filters/sources"),
  getFilterCompanies: () =>
    fetcher<Array<{ company: string; count: number }>>("/jobs/filters/companies"),
  getJob: (id: number) => fetcher<Job>(`/jobs/${id}`),
  updateJob: (id: number, data: Partial<Job>) =>
    fetcher<Job>(`/jobs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  updateJobStatus: (id: number, status: JobStatus) =>
    fetcher<Job>(`/jobs/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  bulkUpdateJobStatus: (job_ids: number[], status: JobStatus) =>
    fetcher<{ message: string }>("/jobs/bulk/status", {
      method: "PATCH",
      body: JSON.stringify({ job_ids, status }),
    }),
  deleteJob: (id: number) =>
    fetcher<{ message: string }>(`/jobs/${id}`, {
      method: "DELETE",
    }),
  bulkJobAction: (job_ids: number[], action: string, folder_id?: number) =>
    fetcher<{ message: string }>("/jobs/bulk", {
      method: "POST",
      body: JSON.stringify({ job_ids, action, folder_id }),
    }),
  enrichJob: (id: number) =>
    fetcher<Job>(`/jobs/${id}/enrich`, {
      method: "POST",
    }),
  bulkEnrichJobs: (job_ids: number[]) =>
    fetcher<{ message: string }>("/jobs/bulk/enrich", {
      method: "POST",
      body: JSON.stringify({ job_ids, action: "enrich" }),
    }),

  // Folders
  getFolders: () => fetcher<Folder[]>("/folders"),
  getFolder: (id: number) => fetcher<Folder>(`/folders/${id}`),
  createFolder: (name: string, color: string = "#3B82F6", description?: string) =>
    fetcher<Folder>("/folders", {
      method: "POST",
      body: JSON.stringify({ name, color, description }),
    }),
  renameFolder: (id: number, name: string) =>
    fetcher<Folder>(`/folders/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),
  deleteFolder: (id: number) =>
    fetcher<{ message: string }>(`/folders/${id}`, {
      method: "DELETE",
    }),
  getFolderJobs: (folderId: number, page: number = 1, pageSize: number = 25) =>
    fetcher<PaginatedResponse<Job>>(`/folders/${folderId}/jobs?page=${page}&page_size=${pageSize}`),
  assignJobsToFolder: (folderId: number, job_ids: number[]) =>
    fetcher<{ message: string }>(`/folders/${folderId}/jobs/assign`, {
      method: "POST",
      body: JSON.stringify({ job_ids, folder_id: folderId }),
    }),

  // Categories
  getCategories: () => fetcher<Category[]>("/categories"),
  createCategory: (name: string, description?: string) =>
    fetcher<Category>("/categories", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    }),
  deleteCategory: (id: number) =>
    fetcher<{ message: string }>(`/categories/${id}`, {
      method: "DELETE",
    }),
  createSubcategory: (category_id: number, name: string, description?: string) =>
    fetcher<any>("/categories/subcategories", {
      method: "POST",
      body: JSON.stringify({ category_id, name, description }),
    }),
  deleteSubcategory: (id: number) =>
    fetcher<{ message: string }>(`/categories/subcategories/${id}`, {
      method: "DELETE",
    }),

  // Exports
  createExport: (data: {
    format: string;
    scope?: string;
    job_ids?: number[];
    folder_id?: number;
    columns?: string[];
    selected_fields?: string[];
    filter_criteria?: any;
  }) =>
    fetcher<ExportHistory>("/exports", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  getExportHistory: () => fetcher<ExportHistory[]>("/exports/history"),
  getExportDownloadUrl: (id: number) => `${getApiBaseUrl()}/exports/${id}/download`,
  getDownloadUrl: (id: number) => `${getApiBaseUrl()}/exports/${id}/download`,

  // Browser Extension
  getExtensionDownloadUrl: () => `/api/download-extension`,
  downloadExtension: async () => {
    if (typeof window !== "undefined") {
      try {
        const response = await fetch("/api/download-extension");
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const blob = await response.blob();
        const blobUrl = window.URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = blobUrl;
        link.download = "universal-job-collector-extension.zip";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(blobUrl);
      } catch (err) {
        console.warn("Blob download failed, falling back to direct anchor download:", err);
        const link = document.createElement("a");
        link.href = "/api/download-extension";
        link.download = "universal-job-collector-extension.zip";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }
    }
  },
  getExtensionStatus: () => fetcher<{ status: string; ai_active: boolean }>("/extension/status"),

  // Platform & AI Settings
  getSettings: () => fetcher<any>("/settings"),
  updateSettings: (data: any) =>
    fetcher<any>("/settings", {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  testSettingsConnection: (data: any) =>
    fetcher<any>("/settings/test-connection", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // AI Configuration Settings
  getAiSettings: () =>
    fetcher<{
      is_available: boolean;
      active_provider: string;
      gemini_configured: boolean;
      gemini_model: string;
      openai_configured: boolean;
      openai_model: string;
    }>("/settings/ai"),
  updateAiSettings: (data: {
    provider?: string;
    gemini_api_key?: string;
    gemini_model?: string;
    openai_api_key?: string;
    openai_model?: string;
  }) =>
    fetcher<{
      is_available: boolean;
      active_provider: string;
      gemini_configured: boolean;
      gemini_model: string;
      openai_configured: boolean;
      openai_model: string;
    }>("/settings/ai", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};
