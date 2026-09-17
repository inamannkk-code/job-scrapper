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
    <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-50 bg-neutral-900/95 text-white dark:bg-neutral-950/95 backdrop-blur-md px-3 py-1.5 rounded-lg shadow-xl border border-neutral-700/80 flex items-center gap-2 animate-in fade-in slide-in-from-bottom-2 duration-150 select-none">
      <div className="flex items-center gap-1.5 border-r border-neutral-700/80 pr-2.5">
        <span className="px-1.5 py-0.2 rounded font-mono text-[11px] bg-neutral-800 border border-neutral-700 text-neutral-200 tabular-nums">
          {selectedJobIds.length}
        </span>
        <span className="text-[11px] font-medium text-neutral-400">Selected</span>
      </div>

      <div className="flex items-center gap-1 flex-wrap">
        {isTrashView ? (
          <>
            <Button
              size="sm"
              variant="outline"
              disabled={loading}
              onClick={() => handleAction("restore_from_trash")}
              className="h-7 text-[11px] gap-1 bg-emerald-950/40 text-emerald-300 hover:bg-emerald-900/50 border-emerald-700/60"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Restore</span>
            </Button>

            <Button
              size="sm"
              variant="destructive"
              disabled={loading}
              onClick={() => handleAction("hard_delete")}
              className="h-7 text-[11px] gap-1"
            >
              <Trash2 className="h-3 w-3" />
              <span>Permanent Delete</span>
            </Button>
          </>
        ) : (
          <>
            <button
              type="button"
              disabled={loading}
              onClick={() => handleAction("favorite")}
              className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-neutral-200 flex items-center gap-1 transition-colors cursor-pointer"
            >
              <Star className="h-3 w-3 text-amber-400 fill-amber-400" />
              <span>Shortlist</span>
            </button>

            <button
              type="button"
              disabled={loading}
              onClick={() => handleAction("mark_viewed")}
              className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-neutral-300 flex items-center gap-1 transition-colors cursor-pointer"
            >
              <Eye className="h-3 w-3 opacity-70" />
              <span>Mark Reviewed</span>
            </button>

            <button
              type="button"
              disabled={loading}
              onClick={() => handleAction("enrich")}
              className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-neutral-200 flex items-center gap-1 transition-colors cursor-pointer"
              title="Batch-enrich selected jobs with AI"
            >
              <span className="text-[9px] font-mono border border-neutral-700 px-1 py-0.2 rounded text-neutral-400">AI</span>
              <span>Enrich</span>
            </button>

            {/* Move to Folder Dropdown */}
            <div className="relative">
              <button
                type="button"
                disabled={loading}
                onClick={() => setShowFolderSelect(!showFolderSelect)}
                className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-neutral-300 flex items-center gap-1 transition-colors cursor-pointer"
              >
                <FolderPlus className="h-3 w-3 opacity-70" />
                <span>Move to...</span>
              </button>

              {showFolderSelect && (
                <div className="absolute bottom-9 left-0 w-56 bg-neutral-900 border border-neutral-700 rounded-md p-2 shadow-2xl z-50 text-xs space-y-2">
                  <div className="font-semibold text-neutral-300 text-[11px] px-1 pb-1 border-b border-neutral-800">
                    Select Target Folder
                  </div>
                  <div className="max-h-36 overflow-y-auto space-y-0.5">
                    {folders.map((f) => (
                      <button
                        key={f.id}
                        onClick={() => handleAction("add_folder", f.id)}
                        className="w-full text-left px-2 py-1 rounded hover:bg-neutral-800 flex items-center gap-2 text-neutral-200 text-xs cursor-pointer"
                      >
                        <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: f.color }} />
                        <span className="truncate">{f.name}</span>
                      </button>
                    ))}
                  </div>

                  {/* Inline Create Folder */}
                  <div className="pt-1.5 border-t border-neutral-800 flex items-center gap-1">
                    <input
                      type="text"
                      placeholder="New folder..."
                      value={newFolderName}
                      onChange={(e) => setNewFolderName(e.target.value)}
                      className="bg-neutral-950 border border-neutral-700 rounded px-2 py-1 text-xs text-white w-full"
                    />
                    <Button
                      size="sm"
                      onClick={handleCreateAndAssignFolder}
                      disabled={creatingFolder || !newFolderName.trim()}
                      className="h-6 px-2 text-xs"
                    >
                      <Plus className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              )}
            </div>

            {/* Export Selected Dropdown */}
            <div className="relative">
              <button
                type="button"
                disabled={loading}
                onClick={() => setShowExportSelect(!showExportSelect)}
                className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-neutral-300 flex items-center gap-1 transition-colors cursor-pointer"
              >
                <Download className="h-3 w-3 opacity-70" />
                <span>Export</span>
              </button>

              {showExportSelect && (
                <div className="absolute bottom-9 right-0 w-36 bg-neutral-900 border border-neutral-700 rounded-md p-1 shadow-2xl z-50 text-xs space-y-0.5">
                  <button
                    onClick={() => handleExportSelected("XLSX")}
                    className="w-full text-left px-2.5 py-1.5 rounded hover:bg-neutral-800 text-neutral-200 font-medium flex items-center gap-2 text-xs cursor-pointer"
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" />
                    <span>Excel (.xlsx)</span>
                  </button>
                  <button
                    onClick={() => handleExportSelected("CSV")}
                    className="w-full text-left px-2.5 py-1.5 rounded hover:bg-neutral-800 text-neutral-200 font-medium flex items-center gap-2 text-xs cursor-pointer"
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5 text-blue-400" />
                    <span>CSV (.csv)</span>
                  </button>
                </div>
              )}
            </div>

            <button
              type="button"
              disabled={loading}
              onClick={() => handleAction("move_to_trash")}
              className="h-7 px-2 text-[11px] font-medium rounded hover:bg-neutral-800 text-red-400 flex items-center gap-1 transition-colors cursor-pointer"
              title="Move to Trash"
            >
              <Trash2 className="h-3 w-3" />
              <span>Trash</span>
            </button>
          </>
        )}
      </div>

      <button
        type="button"
        onClick={onClearSelection}
        className="p-1 rounded text-neutral-400 hover:text-white hover:bg-neutral-800 cursor-pointer ml-1"
        title="Deselect all"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
