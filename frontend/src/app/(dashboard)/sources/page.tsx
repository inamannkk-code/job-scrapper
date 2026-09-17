"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Globe,
  Play,
  Trash2,
  PlusCircle,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  ExternalLink,
  Sparkles,
  Loader2,
  Tag as TagIcon,
  RefreshCw,
  Pause,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { Source } from "@/types";
import { formatDate } from "@/lib/utils";

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[]>([]);
  const [loading, setLoading] = useState(true);
  const [runningId, setRunningId] = useState<number | null>(null);

  const loadSources = async () => {
    setLoading(true);
    try {
      const data = await api.getSources();
      setSources(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSources();
    const interval = setInterval(loadSources, 5000); // Polling for status updates
    return () => clearInterval(interval);
  }, []);

  const handleRun = async (id: number) => {
    setRunningId(id);
    try {
      await api.triggerScrape(id);
      loadSources();
    } catch (err) {
      alert("Failed to trigger scraper.");
    } finally {
      setTimeout(() => setRunningId(null), 1500);
    }
  };

  const handleStop = async (id: number) => {
    try {
      await api.stopScrape(id);
      loadSources();
    } catch (err) {
      alert("Failed to stop scraper.");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Are you sure you want to delete this source?")) return;
    try {
      await api.deleteSource(id);
      loadSources();
    } catch (err) {
      alert("Failed to delete source.");
    }
  };

  const getStatusPill = (status: string) => {
    switch (status) {
      case "RUNNING":
        return (
          <Badge className="bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300 border-blue-200 animate-pulse flex items-center gap-1">
            <Loader2 className="h-3 w-3 animate-spin" /> RUNNING
          </Badge>
        );
      case "PAUSED":
        return (
          <Badge className="bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300 border-amber-200 flex items-center gap-1">
            <Pause className="h-3 w-3" /> PAUSED
          </Badge>
        );
      case "IDLE":
        return (
          <Badge className="bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300 border-emerald-200">
            ● IDLE
          </Badge>
        );
      case "ERROR":
        return (
          <Badge variant="destructive" className="flex items-center gap-1">
            <XCircle className="h-3 w-3" /> ERROR
          </Badge>
        );
      case "WARNING":
        return (
          <Badge className="bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300 border-amber-200 flex items-center gap-1">
            <AlertTriangle className="h-3 w-3" /> WARNING
          </Badge>
        );
      default:
        return <Badge variant="secondary">{status}</Badge>;
    }
  };

  const getScheduleBadge = (src: Source) => {
    if (src.schedule_type === "NEVER" || !src.is_auto_fetch_enabled || (!src.schedule_type && !src.schedule_cron)) {
      return (
        <Badge variant="outline" className="text-slate-500 bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-800 text-[11px] font-normal flex items-center gap-1">
          ⏸ Manual Only
        </Badge>
      );
    }
    switch (src.schedule_type) {
      case "EVERY_6_HOURS":
        return (
          <Badge className="bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300 border-blue-200 text-[11px] font-normal flex items-center gap-1">
            🕒 Every 6h
          </Badge>
        );
      case "EVERY_12_HOURS":
        return (
          <Badge className="bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300 border-indigo-200 text-[11px] font-normal flex items-center gap-1">
            🕒 Every 12h
          </Badge>
        );
      case "DAILY":
        return (
          <Badge className="bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 border-emerald-200 text-[11px] font-normal flex items-center gap-1">
            🕒 Runs Daily
          </Badge>
        );
      case "WEEKLY":
        return (
          <Badge className="bg-purple-50 text-purple-700 dark:bg-purple-950/50 dark:text-purple-300 border-purple-200 text-[11px] font-normal flex items-center gap-1">
            🕒 Runs Weekly
          </Badge>
        );
      default:
        return (
          <span className="flex items-center gap-1.5 text-xs text-slate-500 font-mono">
            <Clock className="h-3 w-3" />
            {src.schedule_cron || "Manual"}
          </span>
        );
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <Globe className="h-6 w-6 text-blue-600" />
            Monitored Sources & Scraping Pipeline
          </h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Configure target boards, custom source aliases, category pre-filters, and automated schedules.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={loadSources} className="gap-1.5 text-xs h-9">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          <Link href="/scrape-new">
            <Button className="gap-2 text-xs h-9 bg-blue-600 hover:bg-blue-700">
              <PlusCircle className="h-4 w-4" />
              Add New Source
            </Button>
          </Link>
        </div>
      </div>

      <Card className="border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Source & Custom Name</TableHead>
              <TableHead>Target Categories</TableHead>
              <TableHead>Adapter</TableHead>
              <TableHead>Live Status</TableHead>
              <TableHead>Cron Schedule</TableHead>
              <TableHead>Ingested Jobs</TableHead>
              <TableHead>Last Run</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sources.length === 0 && !loading ? (
              <TableRow>
                <TableCell colSpan={8} className="h-32 text-center text-slate-500 text-xs">
                  No sources added yet. Click &quot;Add New Source&quot; to inspect a career page.
                </TableCell>
              </TableRow>
            ) : (
              sources.map((src) => (
                <TableRow key={src.id}>
                  <TableCell>
                    <div className="space-y-0.5">
                      <div className="font-semibold text-slate-900 dark:text-slate-100 text-sm flex items-center gap-2">
                        <span>{src.custom_name || src.name}</span>
                        {src.is_ai_enabled && (
                          <span title="Optional AI fallback enabled">
                            <Sparkles className="h-3 w-3 text-amber-500" />
                          </span>
                        )}
                      </div>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-blue-600 hover:underline flex items-center gap-1 truncate max-w-xs"
                      >
                        {src.url} <ExternalLink className="h-2.5 w-2.5" />
                      </a>
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1 max-w-xs">
                      {src.target_categories && src.target_categories.length > 0 ? (
                        src.target_categories.map((cat) => (
                          <Badge key={cat} variant="outline" className="text-[10px] py-0 px-1.5 font-normal">
                            {cat}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-slate-400">All Categories</span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className="font-mono text-xs">
                      {src.ats_type}
                    </Badge>
                  </TableCell>
                  <TableCell>{getStatusPill(src.current_status || src.health_status)}</TableCell>
                  <TableCell>{getScheduleBadge(src)}</TableCell>
                  <TableCell>
                    <span className="font-semibold text-slate-900 dark:text-white text-xs">
                      {src.total_jobs}
                    </span>
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">
                    {formatDate(src.last_run_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      {src.current_status === "RUNNING" ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleStop(src.id)}
                          className="h-8 px-2.5 text-xs gap-1 border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100 dark:bg-amber-950/40 dark:text-amber-300"
                        >
                          <Pause className="h-3.5 w-3.5 text-amber-600 fill-amber-600" />
                          Pause / Stop
                        </Button>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleRun(src.id)}
                          disabled={runningId === src.id}
                          className="h-8 px-2.5 text-xs gap-1 hover:bg-blue-50 hover:text-blue-600"
                        >
                          {runningId === src.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" />
                          ) : (
                            <Play className="h-3.5 w-3.5 text-blue-600 fill-blue-600" />
                          )}
                          Run
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDelete(src.id)}
                        className="h-8 w-8 p-0 text-slate-400 hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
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
