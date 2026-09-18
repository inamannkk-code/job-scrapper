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
    <div className="space-y-3">
      <div className="rounded-lg border border-neutral-200/80 bg-white dark:border-neutral-800/80 dark:bg-neutral-900/60 shadow-xs overflow-hidden">
        <Table>
          <TableHeader className="bg-slate-100/70 dark:bg-slate-900/60">
            <TableRow className="border-b border-slate-200/80 dark:border-slate-800">
              <TableHead className="w-10 px-3 text-center">
                <input
                  type="checkbox"
                  checked={isAllSelected}
                  onChange={(e) => onSelectAll(e.target.checked)}
                  className="rounded border-slate-300 dark:border-slate-700 text-indigo-600 focus:ring-1 focus:ring-indigo-500 cursor-pointer"
                />
              </TableHead>
              <TableHead className="w-8 px-1"></TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3">Position & Company</TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3">Source</TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3">Location</TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3">Compensation</TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3">Status</TableHead>
              <TableHead className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 py-3 text-right pr-4">Action</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {jobs.length === 0 ? (
              <TableRow>
                <TableCell colSpan={8} className="h-28 text-center text-neutral-400 text-xs">
                  No positions match the selected filters.
                </TableCell>
              </TableRow>
            ) : (
              jobs.map((job) => {
                const isSelected = selectedIds.includes(job.id);
                const hiringCompany = job.hiring_company || job.company || "Company";
                const companyInitial = hiringCompany.charAt(0).toUpperCase();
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
                    className="cursor-pointer transition-colors border-b border-neutral-100 dark:border-neutral-850 hover:bg-neutral-50/70 dark:hover:bg-neutral-900/40 group h-11"
                  >
                    {/* Checkbox with stopPropagation */}
                    <TableCell
                      className="px-3 text-center"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => onToggleSelect(job.id)}
                        className="rounded border-neutral-300 dark:border-neutral-700 text-neutral-900 focus:ring-1 focus:ring-neutral-400 cursor-pointer"
                      />
                    </TableCell>

                    {/* Favorite Star with stopPropagation */}
                    <TableCell
                      className="px-1"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        type="button"
                        onClick={() => onToggleFavorite(job)}
                        className="text-neutral-300 hover:text-amber-500 transition-colors cursor-pointer"
                      >
                        <Star
                          className={`h-3.5 w-3.5 ${
                            job.status === "FAVORITE" || (job.status as any) === "SHORTLISTED"
                              ? "fill-amber-400 text-amber-400"
                              : ""
                          }`}
                        />
                      </button>
                    </TableCell>

                    {/* Job Title & Company Monogram */}
                    <TableCell className="py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="h-7 w-7 rounded-md bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 flex items-center justify-center font-mono text-xs font-bold shrink-0 border border-indigo-200/60 dark:border-indigo-900/60">
                          {companyInitial}
                        </div>
                        <div className="space-y-0.5 overflow-hidden">
                          <div className="font-semibold text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 flex items-center gap-1.5 transition-colors">
                            <span className="truncate max-w-[320px]">{job.title}</span>
                            {job.is_ai_enriched && (
                              <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded border border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-900 dark:bg-indigo-950 dark:text-indigo-300 shrink-0">
                                AI ENRICHED
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                            <span className="truncate max-w-[160px] font-medium text-slate-700 dark:text-slate-300">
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
                      </div>
                    </TableCell>

                    {/* Scraped From Distinct Badge */}
                    <TableCell
                      className="py-2"
                      onClick={(e) => {
                        const targetSourceId =
                          job.source_id ||
                          (job.job_sources && job.job_sources.length > 0
                            ? job.job_sources[0].source_id
                            : undefined);
                        if (targetSourceId && onSourceClick) {
                          e.stopPropagation();
                          onSourceClick(targetSourceId);
                        }
                      }}
                    >
                      <span
                        className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium border border-neutral-200/80 bg-neutral-50 text-neutral-600 dark:border-neutral-800 dark:bg-neutral-900 dark:text-neutral-400 whitespace-nowrap ${
                          (job.source_id || (job.job_sources && job.job_sources.length > 0)) && onSourceClick
                            ? "hover:border-neutral-400 cursor-pointer transition-all"
                            : ""
                        }`}
                        title={
                          (job.source_id || (job.job_sources && job.job_sources.length > 0)) && onSourceClick
                            ? `Filter jobs from ${sourceName}`
                            : undefined
                        }
                      >
                        <Globe className="w-2.5 h-2.5 opacity-60" />
                        <span className="truncate max-w-[110px]">{sourceName}</span>
                      </span>
                    </TableCell>

                    {/* Location & Arrangement */}
                    <TableCell className="py-2">
                      <div className="space-y-0.5 text-[11px]">
                        <div className="flex items-center gap-1 text-neutral-600 dark:text-neutral-400 truncate max-w-[120px]">
                          <MapPin className="h-3 w-3 opacity-60 shrink-0" />
                          <span className="truncate">{job.location || "Remote"}</span>
                        </div>
                        <div className="flex items-center gap-1 text-[10px] text-neutral-500 font-mono">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              job.remote_type === "REMOTE"
                                ? "bg-sky-500"
                                : job.remote_type === "HYBRID"
                                ? "bg-indigo-500"
                                : "bg-neutral-400"
                            }`}
                          />
                          <span>{job.remote_type.toLowerCase()}</span>
                        </div>
                      </div>
                    </TableCell>

                    {/* Salary */}
                    <TableCell className="py-2 font-mono text-xs tabular-nums text-neutral-800 dark:text-neutral-200">
                      {job.salary_min || job.salary_max ? (
                        formatSalary(job.salary_min, job.salary_max, job.salary_currency, job.salary_raw)
                      ) : (
                        <span className="text-neutral-400 italic text-[11px]">
                          {job.salary_raw || "Not Disclosed"}
                        </span>
                      )}
                    </TableCell>

                    {/* Status Dropdown */}
                    <TableCell className="py-2" onClick={(e) => e.stopPropagation()}>
                      <select
                        value={job.status}
                        onChange={(e) => onStatusChange && onStatusChange(job.id, e.target.value as JobStatus)}
                        className="text-[11px] font-medium rounded border border-neutral-200/80 dark:border-neutral-800 bg-neutral-50/60 dark:bg-neutral-900/60 py-0.5 px-1.5 text-neutral-700 dark:text-neutral-300 focus:ring-1 focus:ring-neutral-400 cursor-pointer"
                      >
                        <option value="INBOX">Inbox</option>
                        <option value="SHORTLISTED">Shortlisted</option>
                        <option value="IN_REVIEW">In Review</option>
                        <option value="APPLIED">Applied</option>
                        <option value="ARCHIVED">Archived</option>
                        <option value="NOT_RELEVANT">Not Relevant</option>
                        <option value="TRASH">Trash</option>
                        <option value="UNVIEWED">Unviewed</option>
                        <option value="VIEWED">Viewed</option>
                        <option value="FAVORITE">Favorite</option>
                      </select>
                    </TableCell>

                    {/* Apply Link */}
                    <TableCell className="text-right py-2 pr-4" onClick={(e) => e.stopPropagation()}>
                      <a
                        href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-neutral-800 dark:text-neutral-200 bg-neutral-100 hover:bg-neutral-200/80 dark:bg-neutral-800 dark:hover:bg-neutral-700/80 px-2 py-1 rounded transition-colors whitespace-nowrap"
                      >
                        <span>Apply</span>
                        <ExternalLink className="h-2.5 w-2.5 opacity-60" />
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
