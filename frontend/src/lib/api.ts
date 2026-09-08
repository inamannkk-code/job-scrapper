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

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

async function fetcher<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });

  if (!res.ok) {
    let errorDetail = "An unexpected error occurred.";
    try {
      const errorJson = await res.json();
      errorDetail = errorJson.detail || errorDetail;
    } catch {
      errorDetail = await res.text();
    }
    throw new Error(errorDetail);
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
  getExportDownloadUrl: (id: number) => `${API_BASE}/exports/${id}/download`,
  getDownloadUrl: (id: number) => `${API_BASE}/exports/${id}/download`,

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
