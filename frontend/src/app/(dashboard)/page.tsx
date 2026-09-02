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
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Welcome Banner & Quick Action Buttons */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Universal Job Scraper & Management Dashboard
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Deterministic code-first extraction engine with real-time deduplication and multi-source monitoring.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link href="/scrape-new">
            <Button className="gap-2 shadow-sm bg-blue-600 hover:bg-blue-700">
              <PlusCircle className="h-4 w-4" />
              Scrape New URL
            </Button>
          </Link>
          <Link href="/exports">
            <Button variant="outline" className="gap-2">
              <FileSpreadsheet className="h-4 w-4" />
              Export Data
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <StatCard
          title="Total Ingested Jobs"
          value={metrics?.total_jobs ?? 0}
          description="Canonical deduplicated positions"
          icon={Briefcase}
          iconColor="text-blue-600"
          iconBg="bg-blue-50 dark:bg-blue-950/40"
        />
        <StatCard
          title="Discovered Today"
          value={metrics?.new_today ?? 0}
          description="New positions since midnight UTC"
          icon={TrendingUp}
          trend="+100% autonomous"
          iconColor="text-emerald-600"
          iconBg="bg-emerald-50 dark:bg-emerald-950/40"
        />
        <StatCard
          title="Monitored Sources"
          value={metrics?.total_sources ?? 0}
          description="ATS boards & career sites"
          icon={Globe}
          iconColor="text-indigo-600"
          iconBg="bg-indigo-50 dark:bg-indigo-950/40"
        />
        <StatCard
          title="Saved Favorites"
          value={metrics?.favorites_count ?? 0}
          description="Bookmarked for review/apply"
          icon={Star}
          iconColor="text-amber-500"
          iconBg="bg-amber-50 dark:bg-amber-950/40"
        />
      </div>

      {/* Analytics & System Health Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Source Health Card */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center justify-between">
              <span>Source Health Breakdown</span>
              <Activity className="h-4 w-4 text-slate-400" />
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center justify-between p-2.5 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/40">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span className="text-xs font-semibold text-emerald-900 dark:text-emerald-200">Healthy</span>
              </div>
              <span className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
                {metrics?.health_breakdown?.HEALTHY || 0}
              </span>
            </div>

            <div className="flex items-center justify-between p-2.5 rounded-lg bg-amber-50/50 dark:bg-amber-950/20 border border-amber-100 dark:border-amber-900/40">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                <span className="text-xs font-semibold text-amber-900 dark:text-amber-200">Rate-Limited / Warning</span>
              </div>
              <span className="text-xs font-bold text-amber-700 dark:text-amber-400">
                {metrics?.health_breakdown?.WARNING || 0}
              </span>
            </div>

            <div className="flex items-center justify-between p-2.5 rounded-lg bg-red-50/50 dark:bg-red-950/20 border border-red-100 dark:border-red-900/40">
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-red-600" />
                <span className="text-xs font-semibold text-red-900 dark:text-red-200">Error / Blocked</span>
              </div>
              <span className="text-xs font-bold text-red-700 dark:text-red-400">
                {metrics?.health_breakdown?.ERROR || 0}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Workplace Arrangement Distribution */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Arrangement Distribution
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center justify-between text-xs py-1 border-b">
              <span className="font-medium text-slate-600 dark:text-slate-400">Fully Remote</span>
              <Badge variant="success">{metrics?.remote_breakdown?.REMOTE || 0}</Badge>
            </div>
            <div className="flex items-center justify-between text-xs py-1 border-b">
              <span className="font-medium text-slate-600 dark:text-slate-400">Hybrid</span>
              <Badge variant="purple">{metrics?.remote_breakdown?.HYBRID || 0}</Badge>
            </div>
            <div className="flex items-center justify-between text-xs py-1 border-b">
              <span className="font-medium text-slate-600 dark:text-slate-400">On-Site</span>
              <Badge variant="secondary">{metrics?.remote_breakdown?.ONSITE || 0}</Badge>
            </div>
            <div className="flex items-center justify-between text-xs py-1">
              <span className="font-medium text-slate-600 dark:text-slate-400">Unspecified</span>
              <Badge variant="outline">{metrics?.remote_breakdown?.UNKNOWN || 0}</Badge>
            </div>
          </CardContent>
        </Card>

        {/* Top Hiring Companies */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Top Ingested Companies
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {metrics?.top_companies?.length === 0 ? (
              <p className="text-xs text-slate-400 py-4 text-center">No companies recorded yet.</p>
            ) : (
              metrics?.top_companies?.map((c, i) => (
                <div key={i} className="flex items-center justify-between text-xs py-1">
                  <span className="font-semibold text-slate-800 dark:text-slate-200 truncate max-w-[160px]">
                    {c.company}
                  </span>
                  <span className="font-mono bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded text-slate-600 dark:text-slate-400 font-bold">
                    {c.count} openings
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Scrape Execution Runs Feed */}
      <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base font-bold">Recent Scraper Execution Audit Runs</CardTitle>
            <CardDescription>Real-time audit log of extraction and deduplication runs</CardDescription>
          </div>
          <Link href="/history">
            <Button variant="ghost" size="sm" className="gap-1 text-xs text-blue-600">
              View All History <ArrowUpRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          <div className="rounded-lg border overflow-hidden">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Source</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Discovered</TableHead>
                  <TableHead>Matched</TableHead>
                  <TableHead>New Inserted</TableHead>
                  <TableHead>Duplicates Updated</TableHead>
                  <TableHead>Started At</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentRuns.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={7} className="h-24 text-center text-slate-400 text-xs">
                      No scrape runs executed yet. Click &quot;Scrape New URL&quot; to test.
                    </TableCell>
                  </TableRow>
                ) : (
                  recentRuns.slice(0, 5).map((run) => (
                    <TableRow key={run.id}>
                      <TableCell className="font-semibold text-xs">{run.source_name}</TableCell>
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
                      <TableCell className="text-xs font-mono">{run.discovered_count}</TableCell>
                      <TableCell className="text-xs font-mono">{run.matched_count}</TableCell>
                      <TableCell className="text-xs font-mono text-emerald-600 font-bold">
                        +{run.new_count}
                      </TableCell>
                      <TableCell className="text-xs font-mono text-slate-500">
                        {run.duplicate_count}
                      </TableCell>
                      <TableCell className="text-xs text-slate-500 whitespace-nowrap">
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
