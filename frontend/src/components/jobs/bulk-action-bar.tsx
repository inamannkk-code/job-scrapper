"use client";

import { useState } from "react";
import {
  Eye,
  Star,
  Trash2,
  FolderPlus,
  FileSpreadsheet,
  X,
  XCircle,
  Download,
  Plus,
  RotateCcw,
  AlertTriangle,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Folder } from "@/types";
import { api } from "@/lib/api";

interface BulkActionBarProps {
  selectedJobIds: number[];
  onClearSelection: () => void;
  onActionComplete: () => void;
  folders: Folder[];
  currentStatus?: string;
}

export function BulkActionBar({
  selectedJobIds,
  onClearSelection,
  onActionComplete,
  folders,
  currentStatus,
}: BulkActionBarProps) {
  const [loading, setLoading] = useState(false);
  const [showFolderSelect, setShowFolderSelect] = useState(false);
  const [showExportSelect, setShowExportSelect] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const [creatingFolder, setCreatingFolder] = useState(false);

  if (selectedJobIds.length === 0) return null;

  const isTrashView = currentStatus === "TRASH";

  const handleAction = async (action: string, folderId?: number) => {
    if (action === "hard_delete") {
      const confirmDelete = window.confirm(
        `Are you sure you want to permanently delete ${selectedJobIds.length} selected job(s)? This action cannot be undone.`
      );
      if (!confirmDelete) return;
    }

    setLoading(true);
    try {
      await api.bulkJobAction(selectedJobIds, action, folderId);
      onActionComplete();
      onClearSelection();
    } catch (err) {
      alert("Failed to execute bulk action.");
    } finally {
      setLoading(false);
      setShowFolderSelect(false);
    }
  };

  const handleCreateAndAssignFolder = async () => {
    if (!newFolderName.trim()) return;
    setCreatingFolder(true);
    try {
      const f = await api.createFolder(newFolderName.trim());
      await api.bulkJobAction(selectedJobIds, "add_folder", f.id);
      setNewFolderName("");
      setShowFolderSelect(false);
      onActionComplete();
      onClearSelection();
    } catch (err) {
      alert("Failed to create and assign folder.");
    } finally {
      setCreatingFolder(false);
    }
  };

  const handleExportSelected = async (format: "XLSX" | "CSV") => {
    setLoading(true);
    try {
      const res = await api.createExport({
        format,
        scope: "selected",
        job_ids: selectedJobIds,
      });
      if (res.download_url) {
        window.open(api.getExportDownloadUrl(res.id), "_blank");
      }
    } catch (err) {
      alert("Export failed.");
    } finally {
      setLoading(false);
      setShowExportSelect(false);
    }
  };

  return (
    <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 bg-slate-900 text-white dark:bg-slate-950 px-6 py-3 rounded-2xl shadow-2xl border border-slate-700 flex items-center gap-3 animate-in slide-in-from-bottom duration-200">
      <div className="flex items-center gap-2 border-r border-slate-700 pr-3">
        <span className="h-6 w-6 rounded-full bg-blue-600 text-white flex items-center justify-center text-xs font-bold">
          {selectedJobIds.length}
        </span>
        <span className="text-xs font-medium text-slate-300">Selected</span>
      </div>

      <div className="flex items-center gap-2 flex-wrap">
        {isTrashView ? (
          <>
            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              onClick={() => handleAction("restore_from_trash")}
              className="h-8 text-xs gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Restore Selected
            </Button>

            <Button
              size="sm"
              variant="destructive"
              disabled={loading}
              onClick={() => handleAction("hard_delete")}
              className="h-8 text-xs gap-1.5 bg-rose-600 hover:bg-rose-700 text-white"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Permanently
            </Button>
          </>
        ) : (
          <>
            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              onClick={() => handleAction("favorite")}
              className="h-8 text-xs gap-1.5 bg-amber-500/20 text-amber-300 hover:bg-amber-500/30 border border-amber-500/30"
            >
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
              Favorite
            </Button>

            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              onClick={() => handleAction("mark_viewed")}
              className="h-8 text-xs gap-1.5 bg-slate-800 text-slate-200 hover:bg-slate-700"
            >
              <Eye className="h-3.5 w-3.5" />
              Mark Viewed
            </Button>

            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              onClick={() => handleAction("mark_not_relevant")}
              className="h-8 text-xs gap-1.5 bg-slate-800 text-slate-200 hover:bg-slate-700"
            >
              <XCircle className="h-3.5 w-3.5" />
              Not Relevant
            </Button>

            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              onClick={() => handleAction("enrich")}
              className="h-8 text-xs gap-1.5 bg-purple-500/20 text-purple-300 hover:bg-purple-500/30 border border-purple-500/30"
              title="Batch-enrich selected jobs with AI"
            >
              <Sparkles className="h-3.5 w-3.5 text-purple-400" />
              AI Enrich
            </Button>

            {/* Move to Folder Dropdown */}
            <div className="relative">
              <Button
                size="sm"
                variant="secondary"
                disabled={loading}
                onClick={() => setShowFolderSelect(!showFolderSelect)}
                className="h-8 text-xs gap-1.5 bg-slate-800 text-slate-200 hover:bg-slate-700"
              >
                <FolderPlus className="h-3.5 w-3.5" />
                Move to Folder...
              </Button>

              {showFolderSelect && (
                <div className="absolute bottom-10 left-0 w-64 bg-slate-800 border border-slate-700 rounded-xl p-2 shadow-xl z-50 text-xs space-y-2">
                  <div className="font-semibold text-slate-300 px-2 py-1 border-b border-slate-700">
                    Choose Folder
                  </div>
                  <div className="max-h-40 overflow-y-auto space-y-1">
                    {folders.map((f) => (
                      <button
                        key={f.id}
                        onClick={() => handleAction("add_folder", f.id)}
                        className="w-full text-left px-2.5 py-1.5 rounded hover:bg-slate-700 flex items-center gap-2 text-slate-200"
                      >
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: f.color }} />
                        <span className="truncate">{f.name}</span>
                      </button>
                    ))}
                  </div>

                  {/* Inline Create Folder */}
                  <div className="pt-2 border-t border-slate-700 flex items-center gap-1">
                    <input
                      type="text"
                      placeholder="New folder name..."
                      value={newFolderName}
                      onChange={(e) => setNewFolderName(e.target.value)}
                      className="bg-slate-900 border border-slate-600 rounded px-2 py-1 text-xs text-white w-full"
                    />
                    <Button
                      size="sm"
                      onClick={handleCreateAndAssignFolder}
                      disabled={creatingFolder || !newFolderName.trim()}
                      className="h-7 px-2 text-xs bg-blue-600 hover:bg-blue-700"
                    >
                      <Plus className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              )}
            </div>

            {/* Export Selected Dropdown */}
            <div className="relative">
              <Button
                size="sm"
                variant="secondary"
                disabled={loading}
                onClick={() => setShowExportSelect(!showExportSelect)}
                className="h-8 text-xs gap-1.5 bg-emerald-600/30 text-emerald-300 hover:bg-emerald-600/40 border border-emerald-500/30"
              >
                <Download className="h-3.5 w-3.5" />
                Export Selected
              </Button>

              {showExportSelect && (
                <div className="absolute bottom-10 right-0 w-44 bg-slate-800 border border-slate-700 rounded-xl p-1.5 shadow-xl z-50 text-xs space-y-1">
                  <button
                    onClick={() => handleExportSelected("XLSX")}
                    className="w-full text-left px-3 py-2 rounded hover:bg-slate-700 text-slate-200 font-medium flex items-center gap-2"
                  >
                    <FileSpreadsheet className="h-4 w-4 text-emerald-400" />
                    Excel (.xlsx)
                  </button>
                  <button
                    onClick={() => handleExportSelected("CSV")}
                    className="w-full text-left px-3 py-2 rounded hover:bg-slate-700 text-slate-200 font-medium flex items-center gap-2"
                  >
                    <FileSpreadsheet className="h-4 w-4 text-blue-400" />
                    CSV (.csv)
                  </button>
                </div>
              )}
            </div>

            <Button
              size="sm"
              variant="ghost"
              disabled={loading}
              onClick={() => handleAction("move_to_trash")}
              className="h-8 text-xs text-rose-400 hover:bg-rose-950/40 hover:text-rose-300 gap-1"
              title="Move to Trash"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Trash
            </Button>
          </>
        )}
      </div>

      <button
        onClick={onClearSelection}
        className="p-1 rounded-full text-slate-400 hover:text-white hover:bg-slate-800"
        title="Clear selection"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}
