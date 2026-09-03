"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Globe,
  Search,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Sparkles,
  Play,
  Save,
  Clock,
  Layers,
  ArrowRight,
  ShieldCheck,
  Loader2,
  Filter,
  Check,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import { AnalyzeResponse, LiveProgress } from "@/types";

const PRESET_CATEGORIES = [
  "Tax",
  "Accounting",
  "Audit",
  "Finance",
  "Engineering",
  "Operations",
  "HR",
  "Legal",
  "Sales",
  "Marketing",
  "IT",
];

export function URLAnalyzer() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [customName, setCustomName] = useState("");
  const [selectedCategories, setSelectedCategories] = useState<string[]>(["Tax", "Accounting", "Finance"]);
  const [includeKeywords, setIncludeKeywords] = useState("");
  const [excludeKeywords, setExcludeKeywords] = useState("");
  const [isAiEnabled, setIsAiEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [savingSource, setSavingSource] = useState(false);
  const [cronSchedule, setCronSchedule] = useState("0 */6 * * *"); // default every 6 hours

  // Live Scraping Progress Telemetry
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [liveProgress, setLiveProgress] = useState<LiveProgress | null>(null);
  const [scrapeSuccess, setScrapeSuccess] = useState(false);
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  // Poll live progress when a scrape is active
  useEffect(() => {
    if (!activeRunId) return;

    const poll = async () => {
      try {
        const prog = await api.getLiveProgress(activeRunId);
        setLiveProgress(prog);

        if (prog.status === "COMPLETED" || prog.status === "FAILED") {
          if (timerRef.current) clearInterval(timerRef.current);
          setActiveRunId(null);
          if (prog.status === "COMPLETED") {
            setScrapeSuccess(true);
          }
        }
      } catch (err) {
        console.error("Failed to poll live progress", err);
      }
    };

    poll();
    timerRef.current = setInterval(poll, 1500);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [activeRunId]);

  const handleAnalyze = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!url.trim()) return;

    setLoading(true);
    setError(null);
    setResult(null);
    setScrapeSuccess(false);

    try {
      const data = await api.analyzeUrl(url.trim(), isAiEnabled);
      setResult(data);
      if (!customName.trim() && data.page_title) {
        setCustomName(data.page_title.split("|")[0].split("-")[0].trim());
      }
    } catch (err: any) {
      setError(err.message || "Failed to analyze website. Ensure the URL is valid and reachable.");
    } finally {
      setLoading(false);
    }
  };

  const toggleCategory = (cat: string) => {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleSaveAndRun = async () => {
    if (!result) return;
    setSavingSource(true);
    setError(null);

    const incList = includeKeywords
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean);
    const excList = excludeKeywords
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean);

    try {
      const source = await api.createSource({
        name: customName.trim() || result.page_title || url,
        custom_name: customName.trim() || undefined,
        url: url.trim(),
        scraper_type: result.scraper_type,
        ats_type: result.ats_type,
        target_categories: selectedCategories,
        target_keywords: {
          include: incList,
          exclude: excList,
        },
        schedule_cron: cronSchedule,
        is_ai_enabled: isAiEnabled,
      });

      // Trigger immediate scrape run
      const runRes = await api.triggerScrape(source.id);
      setActiveRunId(runRes.message.includes("Run ID:") ? runRes.message.split("Run ID:")[1].trim() : "live");
    } catch (err: any) {
      setError(err.message || "Failed to register and launch scraper source.");
    } finally {
      setSavingSource(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2.5">
            <Globe className="h-6 w-6 text-blue-600" />
            Autonomous Source Analyzer & Crawler
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Analyze any career page, custom portal, or ATS board. Extract sample jobs in Test Mode before importing.
          </p>
        </div>
      </div>

      {/* URL Input Form */}
      <Card className="shadow-sm border-slate-200 dark:border-slate-800">
        <CardContent className="pt-6 space-y-4">
          <form onSubmit={handleAnalyze} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <Input
                type="url"
                required
                placeholder="https://company.com/careers, boards.greenhouse.io/stripe, or portal URL..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="pl-9 h-11 text-sm bg-slate-50/50 dark:bg-slate-900/50"
              />
            </div>
            <Button
              type="submit"
              disabled={loading || !url.trim()}
              className="h-11 px-6 bg-blue-600 hover:bg-blue-700 text-white font-medium"
            >
              {loading ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Analyzing...
                </>
              ) : (
                "Analyze Target"
              )}
            </Button>
          </form>

          {/* AI Enhancement Master Toggle */}
          <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
            <div className="flex items-center gap-2.5">
              <Sparkles className={`h-4 w-4 ${isAiEnabled ? "text-amber-500" : "text-slate-400"}`} />
              <div>
                <div className="text-xs font-semibold text-slate-900 dark:text-slate-100 flex items-center gap-1.5">
                  AI Enhancement
                  <span className="text-[10px] font-normal px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                    Optional Helper
                  </span>
                </div>
                <div className="text-[11px] text-slate-500">
                  {isAiEnabled
                    ? "Normal extraction + AI fallback for complex unstructured fields (configured in Settings)."
                    : "Normal deterministic scraper only. Zero external AI API calls."}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsAiEnabled(!isAiEnabled)}
              className={`px-3 py-1 text-xs font-semibold rounded-full border transition-all ${
                isAiEnabled
                  ? "bg-amber-500 text-white border-amber-600 shadow-sm"
                  : "bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-300 dark:border-slate-700"
              }`}
            >
              {isAiEnabled ? "AI ON" : "AI OFF"}
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Error Banner */}
      {error && (
        <div className="p-4 rounded-xl border border-red-200 bg-red-50 dark:bg-red-950/30 dark:border-red-800 text-red-700 dark:text-red-300 flex items-start gap-3 text-sm">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">Analysis Failed</div>
            <div className="text-xs mt-0.5">{error}</div>
          </div>
        </div>
      )}

      {/* Analysis & Test Mode Preview Result */}
      {result && (
        <div className="space-y-6 animate-in fade-in duration-300">
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <CardHeader className="bg-slate-50/50 dark:bg-slate-900/50 border-b border-slate-100 dark:border-slate-800">
              <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <CardTitle className="text-base font-bold text-slate-900 dark:text-white">
                      {result.page_title || "Discovered Source Portal"}
                    </CardTitle>
                    <Badge
                      variant={result.is_supported_ats ? "success" : "secondary"}
                      className="text-xs"
                    >
                      {result.is_supported_ats ? `ATS: ${result.ats_type}` : `Engine: ${result.detected_strategy}`}
                    </Badge>
                  </div>
                  <CardDescription className="text-xs mt-1 truncate max-w-xl">
                    {result.url}
                  </CardDescription>
                </div>

                <div className="flex items-center gap-2">
                  <div className="text-right">
                    <div className="text-xs font-semibold text-slate-500">Extraction Quality</div>
                    <div className="text-sm font-bold text-emerald-600 dark:text-emerald-400">
                      {Math.round(result.confidence_score * 100)}% Confidence
                    </div>
                  </div>
                </div>
              </div>
            </CardHeader>

            <CardContent className="pt-6 space-y-6">
              {/* Configuration Inputs */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-1.5">
                    Source Portal Display Name
                  </label>
                  <Input
                    placeholder="e.g. Zillion Solutions Canada, Spotify Careers..."
                    value={customName}
                    onChange={(e) => setCustomName(e.target.value)}
                    className="text-xs h-9"
                  />
                </div>

                <div>
                  <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-1.5">
                    Automated Recurring Cron Schedule
                  </label>
                  <select
                    value={cronSchedule}
                    onChange={(e) => setCronSchedule(e.target.value)}
                    className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium"
                  >
                    <option value="0 */6 * * *">Every 6 Hours (Recommended)</option>
                    <option value="0 */12 * * *">Every 12 Hours</option>
                    <option value="0 0 * * *">Daily at Midnight</option>
                    <option value="0 0 * * 0">Weekly</option>
                  </select>
                </div>
              </div>

              {/* Keyword Filters */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                <div>
                  <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-1">
                    Include Keywords (Comma separated)
                  </label>
                  <Input
                    placeholder="e.g. tax, senior accountant, audit manager"
                    value={includeKeywords}
                    onChange={(e) => setIncludeKeywords(e.target.value)}
                    className="text-xs h-8"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-1">
                    Exclude Keywords (Comma separated)
                  </label>
                  <Input
                    placeholder="e.g. intern, internship, volunteer"
                    value={excludeKeywords}
                    onChange={(e) => setExcludeKeywords(e.target.value)}
                    className="text-xs h-8"
                  />
                </div>
              </div>

              {/* Target Categories */}
              <div>
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-2">
                  Target Job Categories to Ingest
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {PRESET_CATEGORIES.map((cat) => {
                    const isSelected = selectedCategories.includes(cat);
                    return (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => toggleCategory(cat)}
                        className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-all ${
                          isSelected
                            ? "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800"
                            : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-400 dark:border-slate-800"
                        }`}
                      >
                        {isSelected && <Check className="inline-block w-3 h-3 mr-1" />}
                        {cat}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Sample Extracted Jobs Preview Table */}
              <div className="space-y-2 pt-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Test Mode Sample Preview ({result.sample_jobs.length} jobs detected)
                  </span>
                  <span className="text-[11px] text-slate-400">In-memory preview before saving</span>
                </div>

                <div className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-slate-50 dark:bg-slate-800/50 text-xs">
                        <TableHead>Job Title</TableHead>
                        <TableHead>Hiring Company</TableHead>
                        <TableHead>Location</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead className="text-right">Apply Link</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {result.sample_jobs.length === 0 ? (
                        <TableRow>
                          <TableCell colSpan={5} className="text-center py-6 text-xs text-slate-500">
                            No sample listings found. Target site may require customized keyword query.
                          </TableCell>
                        </TableRow>
                      ) : (
                        result.sample_jobs.slice(0, 5).map((job, idx) => (
                          <TableRow key={idx} className="text-xs">
                            <TableCell className="font-semibold text-slate-900 dark:text-slate-100">
                              {job.title}
                            </TableCell>
                            <TableCell>{job.company}</TableCell>
                            <TableCell>{job.location || "Remote"}</TableCell>
                            <TableCell>
                              <Badge variant="outline" className="text-[10px] py-0 px-1.5 font-normal">
                                {job.remote_type}
                              </Badge>
                            </TableCell>
                            <TableCell className="text-right">
                              <a
                                href={job.apply_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-blue-600 hover:text-blue-700 inline-flex items-center gap-1 font-medium"
                              >
                                View <ExternalLink className="h-3 w-3" />
                              </a>
                            </TableCell>
                          </TableRow>
                        ))
                      )}
                    </TableBody>
                  </Table>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100 dark:border-slate-800">
                <Button
                  variant="outline"
                  onClick={() => setResult(null)}
                  disabled={savingSource}
                  className="text-xs h-9"
                >
                  Cancel
                </Button>
                <Button
                  onClick={handleSaveAndRun}
                  disabled={savingSource || result.sample_jobs.length === 0}
                  className="bg-blue-600 hover:bg-blue-700 text-white text-xs h-9 gap-1.5"
                >
                  {savingSource ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Registering & Launching...
                    </>
                  ) : (
                    <>
                      <Play className="h-3.5 w-3.5 fill-current" />
                      Confirm & Start Full Ingestion
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Live Scraping Progress Meter */}
      {liveProgress && (
        <Card className="border-blue-200 bg-blue-50/40 dark:bg-blue-950/20 dark:border-blue-800 shadow-sm animate-in fade-in duration-300">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-bold text-blue-900 dark:text-blue-100 flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
                Live Ingestion in Progress...
              </CardTitle>
              <Badge variant="outline" className="text-xs font-mono">
                {liveProgress.status}
              </Badge>
            </div>
            <CardDescription className="text-xs text-slate-500">
              Current parsing target: {liveProgress.current_job_title || "Traversing pages..."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="p-2.5 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="text-lg font-bold text-slate-900 dark:text-white">
                  {liveProgress.pages_scanned}
                </div>
                <div className="text-[11px] text-slate-500 font-medium">Pages Scanned</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="text-lg font-bold text-blue-600 dark:text-blue-400">
                  {liveProgress.jobs_discovered}
                </div>
                <div className="text-[11px] text-slate-500 font-medium">Discovered</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400">
                  {liveProgress.jobs_new}
                </div>
                <div className="text-[11px] text-slate-500 font-medium">New Jobs</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="text-lg font-bold text-amber-600 dark:text-amber-400">
                  {liveProgress.jobs_duplicate}
                </div>
                <div className="text-[11px] text-slate-500 font-medium">Duplicates Filtered</div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Completion Notification */}
      {scrapeSuccess && (
        <div className="p-4 rounded-xl border border-emerald-200 bg-emerald-50 dark:bg-emerald-950/30 dark:border-emerald-800 flex items-center justify-between text-emerald-800 dark:text-emerald-200 text-sm">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" />
            <span className="font-semibold">Scrape completed successfully! All jobs are normalized and deduplicated.</span>
          </div>
          <Button
            size="sm"
            onClick={() => router.push("/jobs")}
            className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs h-8"
          >
            View Jobs Database →
          </Button>
        </div>
      )}
    </div>
  );
}
