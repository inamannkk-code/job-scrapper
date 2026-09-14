"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  FolderTree,
  ArrowLeft,
  Download,
  Edit3,
  Check,
  X,
  ExternalLink,
  Briefcase,
  Star,
  Eye,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { Folder, Job, JobStatus } from "@/types";
import { formatSalary, formatDate } from "@/lib/utils";

export default function FolderDetailPage() {
  const params = useParams();
  const router = useRouter();
  const folderId = Number(params.id);

  const [folder, setFolder] = useState<Folder | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  // Rename state
  const [isEditing, setIsEditing] = useState(false);
  const [editingName, setEditingName] = useState("");
  const [exporting, setExporting] = useState(false);

  const loadFolderData = async () => {
    if (!folderId) return;
    setLoading(true);
    try {
      const f = await api.getFolder(folderId);
      setFolder(f);
      setEditingName(f.name);

      const res = await api.getFolderJobs(folderId);
      setJobs(res.items);
      setTotal(res.total);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFolderData();
  }, [folderId]);

  const handleSaveRename = async () => {
    if (!editingName.trim()) return;
    try {
      await api.renameFolder(folderId, editingName.trim());
      setIsEditing(false);
      loadFolderData();
    } catch (err) {
      alert("Failed to rename folder.");
    }
  };

  const handleExport = async (format: "xlsx" | "csv") => {
    setExporting(true);
    try {
      const res = await api.createExport({
        format: format.toUpperCase(),
        scope: "folder",
        folder_id: folderId,
      });
      if (res.download_url) {
        window.open(api.getExportDownloadUrl(res.id), "_blank");
      }
    } catch (err: any) {
      alert(err.message || "Failed to generate export.");
    } finally {
      setExporting(false);
    }
  };

  const handleStatusChange = async (jobId: number, status: JobStatus) => {
    try {
      await api.updateJobStatus(jobId, status);
      setJobs((prev) =>
        prev.map((j) => (j.id === jobId ? { ...j, status } : j))
      );
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/folders">
            <Button variant="ghost" size="sm" className="h-9 w-9 p-0">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>

          <div>
            {isEditing ? (
              <div className="flex items-center gap-2">
                <Input
                  value={editingName}
                  onChange={(e) => setEditingName(e.target.value)}
                  className="h-9 text-lg font-bold"
                  autoFocus
                />
                <Button size="sm" onClick={handleSaveRename} className="h-9 bg-emerald-600 hover:bg-emerald-700 text-white">
                  <Check className="h-4 w-4" />
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setIsEditing(false)} className="h-9">
                  <X className="h-4 w-4" />
                </Button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
                  <FolderTree className="h-6 w-6" style={{ color: folder?.color || "#3B82F6" }} />
                  {folder?.name || "Folder"}
                </h2>
                <button
                  onClick={() => setIsEditing(true)}
                  className="text-slate-400 hover:text-blue-600 p-1"
                  title="Rename folder"
                >
                  <Edit3 className="h-4 w-4" />
                </button>
              </div>
            )}
            <p className="text-xs text-slate-500 mt-0.5">
              {total} saved positions in this folder • {folder?.description || "Custom collection"}
            </p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleExport("csv")}
            disabled={exporting || jobs.length === 0}
            className="text-xs h-9 gap-1.5"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </Button>
          <Button
            size="sm"
            onClick={() => handleExport("xlsx")}
            disabled={exporting || jobs.length === 0}
            className="text-xs h-9 gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white"
          >
            <Download className="h-3.5 w-3.5" />
            Export Styled Excel (.xlsx)
          </Button>
        </div>
      </div>

      {/* Jobs Table */}
      <Card className="border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Job Title & Company</TableHead>
              <TableHead>Location & Remote</TableHead>
              <TableHead>Compensation</TableHead>
              <TableHead>Category</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Direct Apply</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {jobs.length === 0 && !loading ? (
              <TableRow>
                <TableCell colSpan={6} className="h-32 text-center text-slate-500 text-xs">
                  No jobs currently assigned to this folder. Go to the <Link href="/jobs" className="text-blue-600 underline">Jobs Database</Link> to add positions.
                </TableCell>
              </TableRow>
            ) : (
              jobs.map((job) => (
                <TableRow key={job.id}>
                  <TableCell>
                    <div className="space-y-0.5">
                      <Link
                        href={`/jobs/${job.id}`}
                        className="font-semibold text-slate-900 dark:text-slate-100 hover:text-blue-600 text-sm"
                      >
                        {job.title}
                      </Link>
                      <div className="text-xs text-slate-500 font-medium">{job.company}</div>
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="space-y-1">
                      <div className="text-xs text-slate-600 dark:text-slate-400 truncate max-w-[180px]">
                        {job.location || "Remote"}
                      </div>
                      <Badge variant="outline" className="text-[10px] py-0 px-1.5">
                        {job.remote_type}
                      </Badge>
                    </div>
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-700 dark:text-slate-300">
                    {formatSalary(job.salary_min, job.salary_max, job.salary_currency, job.salary_raw)}
                  </TableCell>
                  <TableCell>
                    {job.category ? (
                      <Badge variant="secondary" className="text-xs font-normal">
                        {job.category.name}
                      </Badge>
                    ) : (
                      <span className="text-xs text-slate-400">Uncategorized</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <select
                      value={job.status}
                      onChange={(e) => handleStatusChange(job.id, e.target.value as JobStatus)}
                      className="text-xs font-medium rounded-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 py-1 px-2 focus:ring-1 focus:ring-blue-500"
                    >
                      <option value="UNVIEWED">● Unviewed</option>
                      <option value="VIEWED">● Viewed</option>
                      <option value="FAVORITE">★ Favorite</option>
                      <option value="NOT_RELEVANT">✕ Not Relevant</option>
                      <option value="TRASH">🗑 Trash</option>
                    </select>
                  </TableCell>
                  <TableCell className="text-right">
                    <a
                      href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 px-3 py-1.5 rounded-md transition-colors"
                    >
                      Apply Now <ExternalLink className="h-3 w-3" />
                    </a>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
