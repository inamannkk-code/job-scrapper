"use client";

import { useEffect, useState } from "react";
import {
  FileSpreadsheet,
  Download,
  CheckCircle2,
  AlertCircle,
  FileText,
  Clock,
  Sparkles,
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
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
          <FileSpreadsheet className="h-6 w-6 text-blue-600" />
          High-Fidelity Exporters & Downloads
        </h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Generate structured Excel workbooks (with auto-column widths, styled headers, colored status badges, currency formatting) or RFC 4180 CSVs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Export Configuration Card */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm md:col-span-1">
          <CardHeader>
            <CardTitle className="text-base font-bold">Export Builder</CardTitle>
            <CardDescription className="text-xs">
              Customize columns and file output format
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {/* Format Selector */}
            <div className="space-y-1.5">
              <label className="font-semibold text-slate-700 dark:text-slate-300">
                Choose Format
              </label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setFormat("XLSX")}
                  className={`p-2.5 rounded-lg border text-center font-semibold transition-all ${
                    format === "XLSX"
                      ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300"
                      : "border-slate-200 dark:border-slate-700 text-slate-600"
                  }`}
                >
                  <FileSpreadsheet className="h-4 w-4 mx-auto mb-1 text-emerald-600" />
                  Excel (.xlsx)
                </button>
                <button
                  type="button"
                  onClick={() => setFormat("CSV")}
                  className={`p-2.5 rounded-lg border text-center font-semibold transition-all ${
                    format === "CSV"
                      ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300"
                      : "border-slate-200 dark:border-slate-700 text-slate-600"
                  }`}
                >
                  <FileText className="h-4 w-4 mx-auto mb-1 text-blue-600" />
                  CSV (.csv)
                </button>
              </div>
            </div>

            {/* Field Checkboxes */}
            <div className="space-y-2 pt-2 border-t">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-700 dark:text-slate-300">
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
                  className="text-blue-600 hover:underline text-[11px]"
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
                    className="flex items-center gap-2 p-1.5 rounded hover:bg-slate-50 dark:hover:bg-slate-800 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selectedFields.includes(f.id)}
                      onChange={() => handleToggleField(f.id)}
                      className="rounded border-slate-300 text-blue-600"
                    />
                    <span className="text-slate-700 dark:text-slate-300">{f.label}</span>
                  </label>
                ))}
              </div>
            </div>

            <Button
              onClick={handleGenerate}
              disabled={generating || selectedFields.length === 0}
              className="w-full gap-2 bg-emerald-600 hover:bg-emerald-700 text-white"
            >
              <Download className="h-4 w-4" />
              {generating ? "Generating Styled Export..." : `Generate & Download ${format}`}
            </Button>
          </CardContent>
        </Card>

        {/* Export Download History */}
        <div className="md:col-span-2 space-y-3">
          <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400">
            Export History & Generated Files ({history.length})
          </h3>

          <Card className="border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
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
                    <TableCell colSpan={5} className="h-32 text-center text-slate-400 text-xs">
                      No exports generated yet. Click &quot;Generate &amp; Download&quot; to create your first export.
                    </TableCell>
                  </TableRow>
                ) : (
                  history.map((h) => (
                    <TableRow key={h.id}>
                      <TableCell className="font-semibold text-xs text-slate-900 dark:text-slate-100 flex items-center gap-2">
                        {h.format === "XLSX" ? (
                          <FileSpreadsheet className="h-4 w-4 text-emerald-600" />
                        ) : (
                          <FileText className="h-4 w-4 text-blue-600" />
                        )}
                        <span>{h.filename}</span>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary" className="text-[10px]">
                          {h.format}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs font-bold text-slate-700 dark:text-slate-300">
                        {h.record_count}
                      </TableCell>
                      <TableCell className="text-xs text-slate-500 whitespace-nowrap">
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
