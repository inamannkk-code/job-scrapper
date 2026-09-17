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
          <Badge variant="outline" dot="neutral" className="font-mono text-[11px] animate-pulse gap-1.5">
            <Loader2 className="h-3 w-3 animate-spin" /> RUNNING
          </Badge>
        );
      case "PAUSED":
        return (
          <Badge variant="outline" dot="amber" className="font-mono text-[11px]">
            PAUSED
          </Badge>
        );
      case "IDLE":
        return (
          <Badge variant="outline" dot="emerald" className="font-mono text-[11px]">
            IDLE
          </Badge>
        );
      case "ERROR":
        return (
          <Badge variant="outline" dot="rose" className="font-mono text-[11px]">
            ERROR
          </Badge>
        );
      case "WARNING":
        return (
          <Badge variant="outline" dot="amber" className="font-mono text-[11px]">
            WARNING
          </Badge>
        );
      default:
        return <Badge variant="secondary" className="font-mono text-[11px]">{status}</Badge>;
    }
  };

  const getScheduleBadge = (src: Source) => {
    if (src.schedule_type === "NEVER" || !src.is_auto_fetch_enabled || (!src.schedule_type && !src.schedule_cron)) {
      return (
        <span className="text-xs text-neutral-400 font-mono">
          Manual
        </span>
      );
    }
    switch (src.schedule_type) {
      case "EVERY_6_HOURS":
        return (
          <Badge variant="secondary" className="font-mono text-[11px] font-normal">
            Every 6h
          </Badge>
        );
      case "EVERY_12_HOURS":
        return (
          <Badge variant="secondary" className="font-mono text-[11px] font-normal">
            Every 12h
          </Badge>
        );
      case "DAILY":
        return (
          <Badge variant="secondary" className="font-mono text-[11px] font-normal">
            Daily
          </Badge>
        );
      case "WEEKLY":
        return (
          <Badge variant="secondary" className="font-mono text-[11px] font-normal">
            Weekly
          </Badge>
        );
      default:
        return (
          <span className="flex items-center gap-1.5 text-xs text-neutral-500 font-mono">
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
          <h2 className="text-xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-100 flex items-center gap-2">
            <Globe className="h-5 w-5 text-neutral-800 dark:text-neutral-200" />
            Monitored Sources
          </h2>
          <p className="text-xs text-neutral-500 mt-0.5">
            Configure target boards, custom source aliases, category pre-filters, and automated schedules.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={loadSources} className="gap-1.5 text-xs h-9">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          <Link href="/scrape-new">
            <Button className="gap-2 text-xs h-9">
              <PlusCircle className="h-4 w-4" />
              Add New Source
            </Button>
          </Link>
        </div>
      </div>

      <Card className="border-neutral-200/80 dark:border-neutral-800 shadow-xs overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Source & Target</TableHead>
              <TableHead>Categories</TableHead>
              <TableHead>Adapter</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Schedule</TableHead>
              <TableHead>Jobs</TableHead>
              <TableHead>Last Run</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sources.length === 0 && !loading ? (
              <TableRow>
                <TableCell colSpan={8} className="h-32 text-center text-neutral-500 text-xs">
                  No sources added yet. Click &quot;Add New Source&quot; to inspect a career page.
                </TableCell>
              </TableRow>
            ) : (
              sources.map((src) => (
                <TableRow key={src.id}>
                  <TableCell>
                    <div className="space-y-0.5">
                      <div className="font-medium text-neutral-900 dark:text-neutral-100 text-sm flex items-center gap-2">
                        <span>{src.custom_name || src.name}</span>
                        {src.is_ai_enabled && (
                          <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-neutral-100 dark:bg-neutral-800 text-neutral-500 border border-neutral-200 dark:border-neutral-700">
                            AI
                          </span>
                        )}
                      </div>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-neutral-500 hover:text-neutral-900 dark:hover:text-neutral-100 hover:underline flex items-center gap-1 truncate max-w-xs"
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
                        <span className="text-xs text-neutral-400">All Categories</span>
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
                    <span className="font-mono text-neutral-900 dark:text-white text-xs">
                      {src.total_jobs}
                    </span>
                  </TableCell>
                  <TableCell className="text-xs text-neutral-500 whitespace-nowrap">
                    {formatDate(src.last_run_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      {src.current_status === "RUNNING" ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleStop(src.id)}
                          className="h-7 px-2.5 text-xs gap-1 border-amber-300/80 bg-amber-500/10 text-amber-700 dark:text-amber-400"
                        >
                          <Pause className="h-3 w-3" />
                          Stop
                        </Button>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleRun(src.id)}
                          disabled={runningId === src.id}
                          className="h-7 px-2.5 text-xs gap-1"
                        >
                          {runningId === src.id ? (
                            <Loader2 className="h-3 w-3 animate-spin text-neutral-500" />
                          ) : (
                            <Play className="h-3 w-3 fill-current text-neutral-700 dark:text-neutral-300" />
                          )}
                          Run
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDelete(src.id)}
                        className="h-7 w-7 p-0 text-neutral-400 hover:text-rose-600"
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
