export type ScraperType = "ATS" | "GENERIC";

export type ATSType =
  | "GREENHOUSE"
  | "LEVER"
  | "ASHBY"
  | "WORKDAY"
  | "ULTIPRO"
  | "PAYCOM"
  | "DARWINBOX"
  | "SMARTRECRUITERS"
  | "WORKABLE"
  | "BAMBOOHR"
  | "EAZERECRUIT"
  | "NEXTJS"
  | "HASH_SPA"
  | "AGGREGATOR"
  | "SINGLE_PAGE"
  | "GENERIC"
  | "UNKNOWN";

export type ScheduleType =
  | "NEVER"
  | "EVERY_6_HOURS"
  | "EVERY_12_HOURS"
  | "DAILY"
  | "WEEKLY";

export type HealthStatus = "HEALTHY" | "WARNING" | "ERROR" | "PAUSED";

export type SourceCurrentStatus = "IDLE" | "RUNNING" | "QUEUED" | "WARNING" | "ERROR" | "PAUSED";

export type RemoteType = "REMOTE" | "HYBRID" | "ONSITE" | "UNKNOWN";

export type JobStatus =
  | "INBOX"
  | "SHORTLISTED"
  | "IN_REVIEW"
  | "APPLIED"
  | "ARCHIVED"
  | "NOT_RELEVANT"
  | "TRASH"
  | "UNVIEWED"
  | "VIEWED"
  | "FAVORITE";

export type ExperienceLevel = "ENTRY" | "MID" | "SENIOR" | "LEAD" | "EXECUTIVE" | "UNKNOWN";

export interface Folder {
  id: number;
  name: string;
  color: string;
  description?: string;
  created_at: string;
  updated_at?: string;
  job_count?: number;
}

export interface Tag {
  id: number;
  name: string;
  created_at: string;
}

export interface Subcategory {
  id: number;
  category_id: number;
  name: string;
  description?: string;
  created_at: string;
}

export interface Category {
  id: number;
  name: string;
  description?: string;
  created_at: string;
  subcategories: Subcategory[];
}

export interface JobSource {
  id: number;
  job_id: number;
  source_id: number;
  external_job_id?: string;
  source_url: string;
  extracted_metadata?: Record<string, any>;
  detected_at: string;
}

export interface Job {
  id: number;
  title: string;
  company: string;
  hiring_company?: string;
  workspace_id?: string;
  source_id?: number;
  source_name?: string;
  source_name_cached?: string;
  source_url?: string;
  location?: string;
  country?: string;
  state?: string;
  city?: string;
  remote_type: RemoteType;
  employment_type?: string;
  experience_level: ExperienceLevel;
  salary_min?: number;
  salary_max?: number;
  salary_currency?: string;
  salary_raw?: string;
  category_id?: number;
  subcategory_id?: number;
  description_markdown?: string;
  apply_url: string;
  status: JobStatus;
  is_ai_enriched: boolean;
  confidence_score: number;
  dedup_hash: string;
  first_seen_at: string;
  last_updated_at: string;
  category?: Category;
  subcategory?: Subcategory;
  folders: Folder[];
  tags: Tag[];
  job_sources: JobSource[];
}

export interface Source {
  id: number;
  name: string;
  custom_name?: string;
  url: string;
  scraper_type: ScraperType;
  ats_type: ATSType;
  target_categories?: string[];
  target_keywords?: Record<string, any>;
  current_status: SourceCurrentStatus;
  schedule_type?: ScheduleType;
  is_auto_fetch_enabled?: boolean;
  schedule_cron?: string;
  is_ai_enabled: boolean;
  rate_limit_delay_seconds: number;
  job_limit?: number | null;
  health_status: HealthStatus;
  last_run_at?: string;
  created_at: string;
  total_jobs: number;
}

export type ScrapeStatus = "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";

export interface ScrapeRun {
  id: number;
  source_id: number;
  source_name?: string;
  source?: Source;
  status: ScrapeStatus;
  discovered_count: number;
  matched_count: number;
  new_count: number;
  duplicate_count: number;
  error_count: number;
  error_log?: string;
  started_at: string;
  finished_at?: string;
}

export interface ExportHistory {
  id: number;
  filename: string;
  format: "XLSX" | "CSV";
  status: "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";
  record_count: number;
  error_message?: string;
  created_at: string;
  download_url?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DiagnosticDetails {
  is_blocked?: boolean;
  block_type?: "CLOUDFLARE_TURNSTILE" | "TIMEOUT" | "CAPTCHA" | "HTTP_ERROR" | "EMPTY_CATALOG" | "DATABASE" | "NETWORK";
  status_code?: number;
  domain?: string;
  reason?: string;
  explanation?: string;
  suggestion?: string;
  url?: string;
}

export interface AnalyzeResponse {
  url: string;
  scraper_type: ScraperType;
  ats_type: ATSType;
  detected_strategy: string;
  is_supported_ats: boolean;
  page_title: string;
  discovered_jobs_count: number;
  sample_jobs: Array<{
    title: string;
    company: string;
    location?: string;
    remote_type?: string;
    salary_raw?: string;
    apply_url: string;
    confidence_score: number;
  }>;
  confidence_score: number;
  metadata: Record<string, any>;
  warning_reason?: string;
  diagnostic_details?: DiagnosticDetails;
}

export interface LiveProgress {
  run_id: string;
  source_id: number;
  source_name: string;
  status: string;
  elapsed_seconds: number;
  pages_scanned: number;
  current_job_title?: string;
  jobs_discovered: number;
  jobs_matching: number;
  jobs_new: number;
  jobs_duplicate: number;
  errors_count: number;
}

export interface DashboardMetrics {
  total_jobs: number;
  total_sources?: number;
  active_sources: number;
  unviewed_jobs: number;
  favorite_jobs: number;
  favorites_count?: number;
  new_today?: number;
  remote_jobs: number;
  hybrid_jobs: number;
  onsite_jobs: number;
  top_companies: Array<{ company: string; count: number }>;
  source_health_summary: Record<string, number>;
  health_breakdown?: Record<string, number>;
  remote_breakdown?: Record<string, number>;
}
