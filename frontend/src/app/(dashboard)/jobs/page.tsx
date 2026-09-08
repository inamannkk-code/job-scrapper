"use client";

import { useEffect, useState } from "react";
import { Briefcase, Download, PlusCircle, RefreshCw } from "lucide-react";
import Link from "next/link";
import { JobFilters } from "@/components/jobs/job-filters";
import { JobTable } from "@/components/jobs/job-table";
import { BulkActionBar } from "@/components/jobs/bulk-action-bar";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { Folder, Job, JobStatus, PaginatedResponse } from "@/types";

export default function JobsPage() {
  const [data, setData] = useState<PaginatedResponse<Job>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 25,
    total_pages: 0,
  });
  const [filters, setFilters] = useState<Record<string, any>>({
    page: 1,
    page_size: 25,
  });
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [folders, setFolders] = useState<Folder[]>([]);
  const [loading, setLoading] = useState(false);

  const loadJobs = async () => {
    setLoading(true);
    try {
      const res = await api.getJobs(filters);
      setData(res);
    } catch (err) {
      console.error("Failed to load jobs", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    api.getFolders().then(setFolders).catch(() => {});
  }, [filters]);

  const handleToggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedIds(data.items.map((j) => j.id));
    } else {
      setSelectedIds([]);
    }
  };

  const handleToggleFavorite = async (job: Job) => {
    try {
      const newStatus: JobStatus = job.status === "FAVORITE" ? "UNVIEWED" : "FAVORITE";
      await api.updateJobStatus(job.id, newStatus);
      loadJobs();
    } catch (err) {
      alert("Failed to update favorite status.");
    }
  };

  const handleStatusChange = async (jobId: number, newStatus: JobStatus) => {
    try {
      await api.updateJobStatus(jobId, newStatus);
      if (filters.status && filters.status !== "ALL") {
        loadJobs();
      } else {
        setData((prev) => ({
          ...prev,
          items: prev.items.map((j) => (j.id === jobId ? { ...j, status: newStatus } : j)),
        }));
      }
    } catch (err) {
      console.error("Failed to update job status", err);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <Briefcase className="h-6 w-6 text-blue-600" />
            Canonical Jobs Database
          </h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Full-text searchable, deduplicated repository with multi-source tracking and status lifecycle.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={loadJobs}
            disabled={loading}
            className="gap-1.5 text-xs h-9"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Link href="/scrape-new">
            <Button size="sm" className="gap-1.5 text-xs h-9 bg-blue-600 hover:bg-blue-700">
              <PlusCircle className="h-4 w-4" />
              Scrape New
            </Button>
          </Link>
        </div>
      </div>

      {/* Multi-Dimensional Filter Bar */}
      <JobFilters
        filters={filters}
        onFilterChange={setFilters}
        onReset={() => setFilters({ page: 1, page_size: 25 })}
      />

      {/* Main Data Table */}
      <JobTable
        jobs={data.items}
        total={data.total}
        page={data.page}
        pageSize={data.page_size}
        totalPages={data.total_pages}
        selectedIds={selectedIds}
        onToggleSelect={handleToggleSelect}
        onSelectAll={handleSelectAll}
        onPageChange={(p) => setFilters((prev) => ({ ...prev, page: p }))}
        onToggleFavorite={handleToggleFavorite}
        onStatusChange={handleStatusChange}
        onSourceClick={(sourceId) => setFilters((prev) => ({ ...prev, source_id: sourceId, page: 1 }))}
      />

      {/* Floating Bulk Action Bar */}
      <BulkActionBar
        selectedJobIds={selectedIds}
        onClearSelection={() => setSelectedIds([])}
        onActionComplete={loadJobs}
        folders={folders}
        currentStatus={filters.status}
      />
    </div>
  );
}
