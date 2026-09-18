"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Briefcase,
  Globe,
  Star,
  PlusCircle,
  Clock,
  TrendingUp,
  Activity,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileSpreadsheet,
  ArrowUpRight,
} from "lucide-react";
import { StatCard } from "@/components/shared/stat-card";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { DashboardMetrics, ScrapeRun } from "@/types";
import { formatDate } from "@/lib/utils";

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [recentRuns, setRecentRuns] = useState<ScrapeRun[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [m, r] = await Promise.all([
          api.getDashboardMetrics(),
          api.getRecentRuns(),
        ]);
        setMetrics(m);
        setRecentRuns(r);
      } catch (err) {
        console.error("Failed to load dashboard data", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Top Header & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-3 border-b border-slate-200/80 dark:border-slate-800/80">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100 flex items-center gap-2">
            <span>Overview</span>
            <span className="text-xs px-2 py-0.5 rounded-full font-mono font-bold bg-indigo-100 text-indigo-700 dark:bg-indigo-950/80 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
              Live Engine
            </span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Real-time scraping pipelines, automated deduplication, and ingestion telemetry.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link href="/scrape-new">
            <Button size="default" className="gap-2 bg-gradient-to-r from-indigo-600 to-sky-600 hover:from-indigo-700 hover:to-sky-700 text-white shadow-sm font-medium">
              <PlusCircle className="h-4 w-4" />
              <span>New Pipeline</span>
            </Button>
          </Link>
          <Link href="/exports">
            <Button variant="outline" size="default" className="gap-2 text-slate-700 dark:text-slate-200 font-medium border-slate-300 dark:border-slate-700">
              <FileSpreadsheet className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              <span>Export</span>
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <StatCard
          title="Total Positions"
          value={metrics?.total_jobs ?? 0}
          description="Deduplicated canonical records"
          icon={Briefcase}
        />
        <StatCard
          title="Ingested Today"
          value={metrics?.new_today ?? 0}
          description="Net new across all boards"
          icon={TrendingUp}
          trend="+Autonomous"
        />
        <StatCard
          title="Active Sources"
          value={metrics?.total_sources ?? 0}
          description="Monitored ATS endpoints"
          icon={Globe}
        />
        <StatCard
          title="Shortlisted"
          value={metrics?.favorites_count ?? 0}
          description="Bookmarked for review"
          icon={Star}
        />
      </div>

      {/* Analytics & System Health Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Source Health Card */}
        <Card className="rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 shadow-xs">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold uppercase tracking-wider text-neutral-500 flex items-center justify-between">
              <span>Source Status</span>
              <Activity className="h-3.5 w-3.5 text-neutral-400" />
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1 space-y-2">
            <div className="flex items-center justify-between p-2 rounded-md border border-neutral-200/70 dark:border-neutral-800 bg-neutral-50/50 dark:bg-neutral-900/40">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-emerald-500"></span>
                <span className="text-xs text-neutral-700 dark:text-neutral-300 font-medium">Healthy / Operational</span>
              </div>
              <span className="text-xs font-semibold tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.health_breakdown?.HEALTHY || 0}
              </span>
            </div>

            <div className="flex items-center justify-between p-2 rounded-md border border-neutral-200/70 dark:border-neutral-800 bg-neutral-50/50 dark:bg-neutral-900/40">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-amber-500"></span>
                <span className="text-xs text-neutral-700 dark:text-neutral-300 font-medium">Rate-Limited</span>
              </div>
              <span className="text-xs font-semibold tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.health_breakdown?.WARNING || 0}
              </span>
            </div>

            <div className="flex items-center justify-between p-2 rounded-md border border-neutral-200/70 dark:border-neutral-800 bg-neutral-50/50 dark:bg-neutral-900/40">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-red-500"></span>
                <span className="text-xs text-neutral-700 dark:text-neutral-300 font-medium">Attention Required</span>
              </div>
              <span className="text-xs font-semibold tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.health_breakdown?.ERROR || 0}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Workplace Arrangement Distribution */}
        <Card className="rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 shadow-xs">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
              Arrangement Breakdown
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1 space-y-2">
            <div className="flex items-center justify-between text-xs py-1.5 border-b border-neutral-100 dark:border-neutral-850">
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-sky-500"></span>
                <span className="text-neutral-600 dark:text-neutral-400">Remote</span>
              </div>
              <span className="font-mono text-xs font-medium tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.remote_breakdown?.REMOTE || 0}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs py-1.5 border-b border-neutral-100 dark:border-neutral-850">
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-indigo-500"></span>
                <span className="text-neutral-600 dark:text-neutral-400">Hybrid</span>
              </div>
              <span className="font-mono text-xs font-medium tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.remote_breakdown?.HYBRID || 0}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs py-1.5 border-b border-neutral-100 dark:border-neutral-850">
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-neutral-400"></span>
                <span className="text-neutral-600 dark:text-neutral-400">On-Site</span>
              </div>
              <span className="font-mono text-xs font-medium tabular-nums text-neutral-900 dark:text-neutral-100">
                {metrics?.remote_breakdown?.ONSITE || 0}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs py-1.5">
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-neutral-300 dark:bg-neutral-600"></span>
                <span className="text-neutral-500">Unspecified</span>
              </div>
              <span className="font-mono text-xs font-medium tabular-nums text-neutral-500">
                {metrics?.remote_breakdown?.UNKNOWN || 0}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Top Hiring Companies */}
        <Card className="rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 shadow-xs">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
              Top Organizations
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1 space-y-2">
            {!metrics?.top_companies?.length ? (
              <p className="text-xs text-neutral-400 py-4 text-center">No companies recorded yet.</p>
            ) : (
              metrics.top_companies.slice(0, 4).map((c, i) => (
                <div key={i} className="flex items-center justify-between text-xs py-1.5 border-b border-neutral-100 dark:border-neutral-850 last:border-none">
                  <span className="font-medium text-neutral-800 dark:text-neutral-200 truncate max-w-[170px]">
                    {c.company}
                  </span>
                  <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-400 tabular-nums">
                    {c.count}
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Scrape Execution Runs Feed */}
      <Card className="rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 shadow-xs">
        <CardHeader className="p-4 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
              Recent Scraper Runs
            </CardTitle>
            <CardDescription className="text-xs text-neutral-500 mt-0.5">
              Real-time audit log of extraction and deduplication pipelines
            </CardDescription>
          </div>
          <Link href="/history">
            <Button variant="ghost" size="sm" className="gap-1 text-xs text-neutral-600 dark:text-neutral-300">
              <span>View All</span>
              <ArrowUpRight className="h-3 w-3" />
            </Button>
          </Link>
        </CardHeader>
        <CardContent className="p-0">
          <div className="border-t border-neutral-200/80 dark:border-neutral-800 overflow-x-auto">
            <Table>
              <TableHeader className="bg-neutral-50/60 dark:bg-neutral-900/40">
                <TableRow className="border-b border-neutral-200/80 dark:border-neutral-800">
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500">Source</TableHead>
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500">Status</TableHead>
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500 text-right">Discovered</TableHead>
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500 text-right">Inserted</TableHead>
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500 text-right">Deduplicated</TableHead>
                  <TableHead className="text-[11px] font-medium h-9 text-neutral-500">Timestamp</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentRuns.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={6} className="h-20 text-center text-neutral-400 text-xs">
                      No scrape runs executed yet. Click &quot;New Pipeline&quot; to test.
                    </TableCell>
                  </TableRow>
                ) : (
                  recentRuns.slice(0, 5).map((run) => (
                    <TableRow key={run.id} className="border-b border-neutral-100 dark:border-neutral-850 hover:bg-neutral-50/50 dark:hover:bg-neutral-900/30">
                      <TableCell className="font-medium text-xs text-neutral-900 dark:text-neutral-100">
                        {run.source_name}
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
                          className="text-[10px] py-0 px-1.5"
                        >
                          {run.status.toLowerCase()}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs font-mono text-right tabular-nums text-neutral-700 dark:text-neutral-300">
                        {run.discovered_count}
                      </TableCell>
                      <TableCell className="text-xs font-mono text-right tabular-nums text-emerald-600 dark:text-emerald-400 font-medium">
                        +{run.new_count}
                      </TableCell>
                      <TableCell className="text-xs font-mono text-right tabular-nums text-neutral-500">
                        {run.duplicate_count}
                      </TableCell>
                      <TableCell className="text-xs text-neutral-500 whitespace-nowrap">
                        {formatDate(run.started_at)}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
