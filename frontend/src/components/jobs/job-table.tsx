"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  Star,
  ExternalLink,
  MapPin,
  Building2,
  DollarSign,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Globe,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Job, JobStatus } from "@/types";
import { formatSalary, formatDate } from "@/lib/utils";

interface JobTableProps {
  jobs: Job[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
  selectedIds: number[];
  onToggleSelect: (id: number) => void;
  onSelectAll: (checked: boolean) => void;
  onPageChange: (newPage: number) => void;
  onToggleFavorite: (job: Job) => void;
  onStatusChange?: (jobId: number, status: JobStatus) => void;
  onSourceClick?: (sourceId: number) => void;
}

export function JobTable({
  jobs,
  total,
  page,
  pageSize,
  totalPages,
  selectedIds,
  onToggleSelect,
  onSelectAll,
  onPageChange,
  onToggleFavorite,
  onStatusChange,
  onSourceClick,
}: JobTableProps) {
  const router = useRouter();
  const isAllSelected = jobs.length > 0 && selectedIds.length === jobs.length;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-12 px-4 text-center">
                <input
                  type="checkbox"
                  checked={isAllSelected}
                  onChange={(e) => onSelectAll(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
              </TableHead>
              <TableHead className="w-10"></TableHead>
              <TableHead>Job Title & Company</TableHead>
              <TableHead>Scraped From</TableHead>
              <TableHead>Location & Type</TableHead>
              <TableHead>Salary</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Apply Link</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {jobs.length === 0 ? (
              <TableRow>
                <TableCell colSpan={8} className="h-32 text-center text-slate-500">
                  No jobs found matching the selected criteria.
                </TableCell>
              </TableRow>
            ) : (
              jobs.map((job) => {
                const isSelected = selectedIds.includes(job.id);
                const hiringCompany = job.hiring_company || job.company;
                const sourceName =
                  job.source_name ||
                  job.source_name_cached ||
                  (job as any).source?.custom_name ||
                  (job as any).source?.name ||
                  (job.job_sources &&
                    job.job_sources.length > 0 &&
                    ((job.job_sources[0] as any).source?.custom_name ||
                      (job.job_sources[0] as any).source?.name)) ||
                  "Direct Web";

                return (
                  <TableRow
                    key={job.id}
                    data-state={isSelected ? "selected" : undefined}
                    onClick={() => router.push(`/jobs/${job.id}`)}
                    className="cursor-pointer transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/60 group"
                  >
                    {/* Checkbox with stopPropagation */}
                    <TableCell
                      className="px-4 text-center"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => onToggleSelect(job.id)}
                        className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                      />
                    </TableCell>

                    {/* Favorite Star with stopPropagation */}
                    <TableCell
                      className="px-2"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        type="button"
                        onClick={() => onToggleFavorite(job)}
                        className="text-slate-300 hover:text-amber-500 transition-colors"
                      >
                        <Star
                          className={`h-4 w-4 ${
                            job.status === "FAVORITE" || (job.status as any) === "SHORTLISTED"
                              ? "fill-amber-400 text-amber-400"
                              : ""
                          }`}
                        />
                      </button>
                    </TableCell>

                    {/* Job Title & Company */}
                    <TableCell>
                      <div className="space-y-0.5">
                        <div className="font-semibold text-slate-900 dark:text-slate-100 group-hover:text-blue-600 dark:group-hover:text-blue-400 text-sm flex items-center gap-1.5 transition-colors">
                          <span className="line-clamp-1">{job.title}</span>
                          {job.is_ai_enriched && (
                            <Sparkles className="h-3 w-3 text-amber-500 shrink-0" />
                          )}
                        </div>
                        <div className="flex items-center gap-2 text-xs text-slate-500">
                          <span className="font-medium flex items-center gap-1 text-slate-600 dark:text-slate-400">
                            <Building2 className="h-3 w-3 text-slate-400" />
                            {hiringCompany}
                          </span>
                          {job.experience_level && job.experience_level !== "UNKNOWN" && (
                            <>
                              <span>•</span>
                              <span className="capitalize">{job.experience_level.toLowerCase()}</span>
                            </>
                          )}
                        </div>
                      </div>
                    </TableCell>

                    {/* Scraped From Distinct Badge */}
                    <TableCell
                      onClick={(e) => {
                        const targetSourceId = job.source_id || (job.job_sources && job.job_sources.length > 0 ? job.job_sources[0].source_id : undefined);
                        if (targetSourceId && onSourceClick) {
                          e.stopPropagation();
                          onSourceClick(targetSourceId);
                        }
                      }}
                    >
                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 border border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800 whitespace-nowrap ${
                          (job.source_id || (job.job_sources && job.job_sources.length > 0)) && onSourceClick
                            ? "hover:bg-indigo-100 hover:border-indigo-300 dark:hover:bg-indigo-900 cursor-pointer transition-all"
                            : ""
                        }`}
                        title={
                          (job.source_id || (job.job_sources && job.job_sources.length > 0)) && onSourceClick
                            ? `Click to filter jobs by ${sourceName}`
                            : undefined
                        }
                      >
                        <Globe className="w-3 h-3" />
                        {sourceName}
                      </span>
                    </TableCell>

                    {/* Location & Type */}
                    <TableCell>
                      <div className="space-y-1 text-xs">
                        <div className="flex items-center gap-1 text-slate-600 dark:text-slate-300">
                          <MapPin className="h-3 w-3 text-slate-400 shrink-0" />
                          <span className="truncate max-w-[130px]">{job.location || "Remote"}</span>
                        </div>
                        <Badge variant="secondary" className="text-[10px] py-0 px-1.5 font-normal">
                          {job.remote_type}
                        </Badge>
                      </div>
                    </TableCell>

                    {/* Salary */}
                    <TableCell>
                      <div className="text-xs">
                        {job.salary_min || job.salary_max ? (
                          <div className="font-semibold text-emerald-700 dark:text-emerald-400 font-mono">
                            {formatSalary(job.salary_min, job.salary_max, job.salary_currency, job.salary_raw)}
                          </div>
                        ) : (
                          <span className="text-slate-400 italic text-[11px]">
                            {job.salary_raw || "Not Disclosed"}
                          </span>
                        )}
                      </div>
                    </TableCell>

                    {/* Status Lifecycle Dropdown with stopPropagation */}
                    <TableCell onClick={(e) => e.stopPropagation()}>
                      <select
                        value={job.status}
                        onChange={(e) => onStatusChange && onStatusChange(job.id, e.target.value as JobStatus)}
                        className="text-xs font-semibold rounded-md border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 py-1 px-2 focus:ring-1 focus:ring-blue-500"
                      >
                        <option value="INBOX">● Inbox</option>
                        <option value="SHORTLISTED">★ Shortlisted</option>
                        <option value="IN_REVIEW">⏱ In Review</option>
                        <option value="APPLIED">✓ Applied</option>
                        <option value="ARCHIVED">☵ Archived</option>
                        <option value="NOT_RELEVANT">✕ Not Relevant</option>
                        <option value="TRASH">🗑 Trash</option>
                        {/* Legacy support */}
                        <option value="UNVIEWED">● Unviewed</option>
                        <option value="VIEWED">● Viewed</option>
                        <option value="FAVORITE">★ Favorite</option>
                      </select>
                    </TableCell>

                    {/* Apply Link with stopPropagation */}
                    <TableCell className="text-right" onClick={(e) => e.stopPropagation()}>
                      <a
                        href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 px-2.5 py-1.5 rounded-md transition-colors whitespace-nowrap"
                      >
                        Apply <ExternalLink className="h-3 w-3" />
                      </a>
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>

      {/* Pagination Footer */}
      <div className="flex items-center justify-between px-2 text-xs text-slate-500">
        <div>
          Showing {jobs.length > 0 ? (page - 1) * pageSize + 1 : 0} to{" "}
          {Math.min(page * pageSize, total)} of {total} jobs
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="h-8 gap-1 text-xs"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Previous
          </Button>

          <span className="px-2 font-medium">
            Page {page} of {totalPages || 1}
          </span>

          <Button
            variant="outline"
            size="sm"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="h-8 gap-1 text-xs"
          >
            Next <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
    </div>
  );
}
