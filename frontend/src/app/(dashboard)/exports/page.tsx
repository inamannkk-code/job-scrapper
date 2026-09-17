"use client";

import { useEffect, useState } from "react";
import {
  FileSpreadsheet,
  Download,
  CheckCircle2,
  AlertCircle,
  FileText,
  Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { ExportHistory } from "@/types";
import { formatDate } from "@/lib/utils";

const AVAILABLE_FIELDS = [
  { id: "id", label: "Canonical ID" },
  { id: "title", label: "Job Title" },
  { id: "company", label: "Company Name" },
  { id: "location", label: "Location" },
  { id: "remote_type", label: "Remote Arrangement" },
  { id: "salary_min", label: "Min Salary" },
  { id: "salary_max", label: "Max Salary" },
  { id: "salary_currency", label: "Salary Currency" },
  { id: "experience_level", label: "Experience Level" },
  { id: "status", label: "Status (Viewed/Favorite)" },
  { id: "category_name", label: "Classification Category" },
  { id: "folders_str", label: "Assigned Folders" },
  { id: "tags_str", label: "Tags" },
  { id: "apply_url", label: "Active Apply URL" },
  { id: "first_seen_at", label: "First Detected Timestamp" },
];

export default function ExportsPage() {
  const [history, setHistory] = useState<ExportHistory[]>([]);
  const [format, setFormat] = useState<"XLSX" | "CSV">("XLSX");
  const [selectedFields, setSelectedFields] = useState<string[]>(
    AVAILABLE_FIELDS.map((f) => f.id)
  );
  const [generating, setGenerating] = useState(false);

  const loadHistory = async () => {
    try {
      const data = await api.getExportHistory();
      setHistory(data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleToggleField = (id: string) => {
    setSelectedFields((prev) =>
      prev.includes(id) ? prev.filter((f) => f !== id) : [...prev, id]
    );
  };

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const res = await api.createExport({
        format,
        selected_fields: selectedFields,
      });
      loadHistory();
      // Auto open download
      if (res.id) {
        window.open(api.getDownloadUrl(res.id), "_blank");
      }
    } catch (err: any) {
      alert(`Export failed: ${err.message}`);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-100 flex items-center gap-2">
          <FileSpreadsheet className="h-5 w-5 text-neutral-800 dark:text-neutral-200" />
          Data Exporters
        </h2>
        <p className="text-xs text-neutral-500 mt-0.5">
          Generate structured Excel workbooks (with auto-column widths, styled headers, colored status badges, currency formatting) or RFC 4180 CSVs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Export Configuration Card */}
        <Card className="border-neutral-200/80 dark:border-neutral-800 shadow-xs md:col-span-1">
          <CardHeader>
            <CardTitle className="text-sm font-semibold">Export Builder</CardTitle>
            <CardDescription className="text-xs">
              Customize columns and file output format
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {/* Format Selector */}
            <div className="space-y-1.5">
              <label className="font-medium text-neutral-700 dark:text-neutral-300">
                Choose Format
              </label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setFormat("XLSX")}
                  className={`p-2.5 rounded-lg border text-center font-medium transition-all ${
                    format === "XLSX"
                      ? "border-neutral-900 bg-neutral-900 text-white dark:border-neutral-100 dark:bg-neutral-100 dark:text-neutral-900 shadow-xs"
                      : "border-neutral-200 dark:border-neutral-800 text-neutral-600 dark:text-neutral-400 hover:bg-neutral-50 dark:hover:bg-neutral-850"
                  }`}
                >
                  <FileSpreadsheet className={`h-4 w-4 mx-auto mb-1 ${format === "XLSX" ? "text-white dark:text-neutral-900" : "text-neutral-500"}`} />
                  Excel (.xlsx)
                </button>
                <button
                  type="button"
                  onClick={() => setFormat("CSV")}
                  className={`p-2.5 rounded-lg border text-center font-medium transition-all ${
                    format === "CSV"
                      ? "border-neutral-900 bg-neutral-900 text-white dark:border-neutral-100 dark:bg-neutral-100 dark:text-neutral-900 shadow-xs"
                      : "border-neutral-200 dark:border-neutral-800 text-neutral-600 dark:text-neutral-400 hover:bg-neutral-50 dark:hover:bg-neutral-850"
                  }`}
                >
                  <FileText className={`h-4 w-4 mx-auto mb-1 ${format === "CSV" ? "text-white dark:text-neutral-900" : "text-neutral-500"}`} />
                  CSV (.csv)
                </button>
              </div>
            </div>

            {/* Field Checkboxes */}
            <div className="space-y-2 pt-2 border-t border-neutral-100 dark:border-neutral-800">
              <div className="flex items-center justify-between">
                <span className="font-medium text-neutral-700 dark:text-neutral-300">
                  Included Columns ({selectedFields.length})
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setSelectedFields(
                      selectedFields.length === AVAILABLE_FIELDS.length
                        ? []
                        : AVAILABLE_FIELDS.map((f) => f.id)
                    )
                  }
                  className="text-neutral-600 dark:text-neutral-400 hover:underline text-[11px]"
                >
                  {selectedFields.length === AVAILABLE_FIELDS.length
                    ? "Deselect All"
                    : "Select All"}
                </button>
              </div>

              <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                {AVAILABLE_FIELDS.map((f) => (
                  <label
                    key={f.id}
                    className="flex items-center gap-2 p-1.5 rounded hover:bg-neutral-50 dark:hover:bg-neutral-850 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selectedFields.includes(f.id)}
                      onChange={() => handleToggleField(f.id)}
                      className="rounded border-neutral-300 text-neutral-900 focus:ring-0"
                    />
                    <span className="text-neutral-700 dark:text-neutral-300">{f.label}</span>
                  </label>
                ))}
              </div>
            </div>

            <Button
              onClick={handleGenerate}
              disabled={generating || selectedFields.length === 0}
              className="w-full gap-2"
            >
              <Download className="h-4 w-4" />
              {generating ? "Generating Export..." : `Download ${format}`}
            </Button>
          </CardContent>
        </Card>

        {/* Export Download History */}
        <div className="md:col-span-2 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
            Export History ({history.length})
          </h3>

          <Card className="border-neutral-200/80 dark:border-neutral-800 shadow-xs overflow-hidden">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Filename</TableHead>
                  <TableHead>Format</TableHead>
                  <TableHead>Records</TableHead>
                  <TableHead>Generated At</TableHead>
                  <TableHead className="text-right">Download</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {history.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={5} className="h-32 text-center text-neutral-400 text-xs">
                      No exports generated yet. Click &quot;Download&quot; to create your first export.
                    </TableCell>
                  </TableRow>
                ) : (
                  history.map((h) => (
                    <TableRow key={h.id}>
                      <TableCell className="font-medium text-xs text-neutral-900 dark:text-neutral-100 flex items-center gap-2">
                        {h.format === "XLSX" ? (
                          <FileSpreadsheet className="h-4 w-4 text-emerald-600" />
                        ) : (
                          <FileText className="h-4 w-4 text-neutral-500" />
                        )}
                        <span>{h.filename}</span>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary" className="text-[10px] font-mono">
                          {h.format}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs text-neutral-700 dark:text-neutral-300">
                        {h.record_count}
                      </TableCell>
                      <TableCell className="text-xs text-neutral-500 whitespace-nowrap">
                        {formatDate(h.created_at)}
                      </TableCell>
                      <TableCell className="text-right">
                        <a href={api.getDownloadUrl(h.id)} target="_blank" rel="noreferrer">
                          <Button size="sm" variant="outline" className="h-7 text-xs gap-1">
                            <Download className="h-3 w-3" /> Download
                          </Button>
                        </a>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </Card>
        </div>
      </div>
    </div>
  );
}
