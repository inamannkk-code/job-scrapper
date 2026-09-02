"use client";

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
  Layers,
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
import { formatCurrency, formatDate, formatSalary } from "@/lib/utils";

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
}: JobTableProps) {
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
              <TableHead>Job Position & Company</TableHead>
              <TableHead>Location / Remote</TableHead>
              <TableHead>Compensation</TableHead>
              <TableHead>Category / Folders</TableHead>
              <TableHead>Status Lifecycle</TableHead>
              <TableHead>First Detected</TableHead>
              <TableHead className="text-right">Action</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {jobs.length === 0 ? (
              <TableRow>
                <TableCell colSpan={9} className="h-32 text-center text-slate-500">
                  No jobs found matching the selected criteria.
                </TableCell>
              </TableRow>
            ) : (
              jobs.map((job) => {
                const isSelected = selectedIds.includes(job.id);
                return (
                  <TableRow
                    key={job.id}
                    data-state={isSelected ? "selected" : undefined}
                    className="group"
                  >
                    <TableCell className="px-4 text-center">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => onToggleSelect(job.id)}
                        className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                      />
                    </TableCell>
                    <TableCell className="px-2">
                      <button
                        onClick={() => onToggleFavorite(job)}
                        className="text-slate-300 hover:text-amber-500 transition-colors"
                      >
                        <Star
                          className={`h-4 w-4 ${
                            job.status === "FAVORITE" ? "fill-amber-400 text-amber-400" : ""
                          }`}
                        />
                      </button>
                    </TableCell>
                    <TableCell>
                      <div className="space-y-0.5">
                        <Link
                          href={`/jobs/${job.id}`}
                          className="font-semibold text-slate-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-blue-400 text-sm flex items-center gap-1.5"
                        >
                          <span>{job.title}</span>
                          {job.is_ai_enriched && (
                            <Sparkles className="h-3 w-3 text-amber-500 shrink-0" />
                          )}
                        </Link>
                        <div className="flex items-center gap-2 text-xs text-slate-500">
                          <span className="font-medium flex items-center gap-1">
                            <Building2 className="h-3 w-3 text-slate-400" />
                            {job.company}
                          </span>
                          <span>•</span>
                          <span>{job.experience_level}</span>
                        </div>
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="space-y-1 text-xs">
                        <div className="flex items-center gap-1 text-slate-600 dark:text-slate-300">
                          <MapPin className="h-3 w-3 text-slate-400 shrink-0" />
                          <span className="truncate max-w-[140px]">{job.location || "Remote"}</span>
                        </div>
                        <Badge variant="secondary" className="text-[10px] py-0 px-1.5 font-normal">
                          {job.remote_type}
                        </Badge>
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="text-xs">
                        {job.salary_min || job.salary_max ? (
                          <div className="font-semibold text-emerald-700 dark:text-emerald-400 font-mono">
                            {formatSalary(job.salary_min, job.salary_max, job.salary_currency, job.salary_raw)}
                          </div>
                        ) : (
                          <span className="text-slate-400 italic text-[11px]">
                            {job.salary_raw || "Not specified"}
                          </span>
                        )}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1 max-w-[180px]">
                        {job.folders && job.folders.map((f) => (
                          <span
                            key={f.id}
                            className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300 border border-blue-200 dark:border-blue-800"
                          >
                            <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: f.color }} />
                            {f.name}
                          </span>
                        ))}
                        {job.category && (
                          <Badge variant="outline" className="text-[10px] py-0 px-1.5">
                            {job.category.name}
                          </Badge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell>
                      <select
                        value={job.status}
                        onChange={(e) => onStatusChange && onStatusChange(job.id, e.target.value as JobStatus)}
                        className="text-xs font-semibold rounded-md border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 py-1 px-2 focus:ring-1 focus:ring-blue-500"
                      >
                        <option value="UNVIEWED">● Unviewed</option>
                        <option value="VIEWED">● Viewed</option>
                        <option value="FAVORITE">★ Favorite</option>
                        <option value="NOT_RELEVANT">✕ Not Relevant</option>
                        <option value="TRASH">🗑 Trash</option>
                      </select>
                    </TableCell>
                    <TableCell className="text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(job.first_seen_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      <a
                        href={job.apply_url}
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
            className="h-8 gap-1"
          >
            <ChevronLeft className="h-4 w-4" /> Previous
          </Button>
          <span className="px-2 font-medium">
            Page {page} of {totalPages || 1}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="h-8 gap-1"
          >
            Next <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
