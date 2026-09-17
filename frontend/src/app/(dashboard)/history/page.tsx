"use client";

import { useEffect, useState } from "react";
import { History, CheckCircle2, XCircle, AlertTriangle, RefreshCw, Eye } from "lucide-react";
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
import { ScrapeRun } from "@/types";
import { formatDate } from "@/lib/utils";
import { diagnoseError } from "@/lib/diagnostics";
import { ErrorDiagnosticsCard } from "@/components/shared/error-diagnostics";

export default function HistoryPage() {
  const [runs, setRuns] = useState<ScrapeRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedErrorLog, setSelectedErrorLog] = useState<string | null>(null);

  const loadRuns = async () => {
    setLoading(true);
    try {
      const data = await api.getRecentRuns();
      setRuns(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRuns();
  }, []);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-100 flex items-center gap-2">
            <History className="h-5 w-5 text-neutral-800 dark:text-neutral-200" />
            Execution Audit Logs
          </h2>
          <p className="text-xs text-neutral-500 mt-0.5">
            Complete trace of background extraction runs, matched counts, new canonical records, and rate limits.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={loadRuns}
          disabled={loading}
          className="gap-1.5 text-xs h-9"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Runs
        </Button>
      </div>

      <Card className="border-neutral-200/80 dark:border-neutral-800 shadow-xs overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Run ID</TableHead>
              <TableHead>Source Target</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Discovered</TableHead>
              <TableHead>Matched Filter</TableHead>
              <TableHead>New Inserted</TableHead>
              <TableHead>Duplicates Updated</TableHead>
              <TableHead>Started</TableHead>
              <TableHead>Finished</TableHead>
              <TableHead className="text-right">Log</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {runs.length === 0 ? (
              <TableRow>
                <TableCell colSpan={10} className="h-32 text-center text-slate-500 text-xs">
                  No execution runs recorded yet.
                </TableCell>
              </TableRow>
            ) : (
              runs.map((run) => (
                <TableRow key={run.id}>
                  <TableCell className="font-mono text-xs text-slate-500">#{run.id}</TableCell>
                  <TableCell className="font-semibold text-xs text-slate-900 dark:text-slate-100">
                    {run.source_name || `Source #${run.source_id}`}
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        run.status === "COMPLETED"
                          ? "success"
                          : run.status === "RUNNING"
                          ? "warning"
                          : "destructive"
                      }
                      className="text-[10px]"
                    >
                      {run.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono text-xs">{run.discovered_count}</TableCell>
                  <TableCell className="font-mono text-xs">{run.matched_count}</TableCell>
                  <TableCell className="font-mono text-xs text-emerald-600 font-bold">
                    +{run.new_count}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-500">
                    {run.duplicate_count}
                  </TableCell>
                  <TableCell className="text-xs text-slate-500 whitespace-nowrap">
                    {formatDate(run.started_at)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-500 whitespace-nowrap">
                    {run.finished_at ? formatDate(run.finished_at) : "In progress..."}
                  </TableCell>
                  <TableCell className="text-right">
                    {run.error_log ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setSelectedErrorLog(run.error_log || "No log")}
                        className="h-7 text-xs text-red-600 hover:text-red-700 gap-1"
                      >
                        <Eye className="h-3.5 w-3.5" /> View Error
                      </Button>
                    ) : (
                      <span className="text-xs text-emerald-600">Clean</span>
                    )}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </Card>

      {/* Error Log Viewer Modal with Smart Diagnostics */}
      {selectedErrorLog && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <Card className="max-w-2xl w-full max-h-[85vh] flex flex-col bg-white dark:bg-slate-900 shadow-2xl overflow-hidden">
            <CardHeader className="flex flex-row items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <CardTitle className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                Execution Failure Diagnostic Report
              </CardTitle>
              <Button size="sm" variant="ghost" onClick={() => setSelectedErrorLog(null)}>
                Close
              </Button>
            </CardHeader>
            <CardContent className="p-4 overflow-y-auto flex-1 space-y-4">
              <ErrorDiagnosticsCard
                diagnostic={diagnoseError(selectedErrorLog)}
              />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
