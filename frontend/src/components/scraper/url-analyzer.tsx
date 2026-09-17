"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Globe,
  Search,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Cpu,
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
  ListFilter,
  Database,
  ArrowUpRight,
  RefreshCw,
  FolderPlus,
  SlidersHorizontal,
  Hash,
  ShieldAlert,
  AlertTriangle,
  Pause,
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
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { AnalyzeResponse, LiveProgress, ScheduleType } from "@/types";
import { diagnoseError } from "@/lib/diagnostics";
import { ErrorDiagnosticsCard } from "@/components/shared/error-diagnostics";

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
  const [ingestMode, setIngestMode] = useState<"ALL_JOBS" | "FILTERED">("ALL_JOBS");
  const [selectedCategories, setSelectedCategories] = useState<string[]>(["Tax", "Accounting", "Finance"]);
  const [includeKeywords, setIncludeKeywords] = useState("");
  const [excludeKeywords, setExcludeKeywords] = useState("");
  const [isAiEnabled, setIsAiEnabled] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [savingSource, setSavingSource] = useState(false);
  const [scheduleType, setScheduleType] = useState<ScheduleType>("NEVER");
  const [jobLimitMode, setJobLimitMode] = useState<"ALL" | "25" | "50" | "100" | "250" | "500" | "CUSTOM">("ALL");
  const [customJobLimit, setCustomJobLimit] = useState<string>("50");

  // Ingestion Modal & Telemetry
  const [showModal, setShowModal] = useState(false);
  const [createdSourceInfo, setCreatedSourceInfo] = useState<{
    id: string;
    name: string;
    url: string;
    mode: string;
    limit: string;
  } | null>(null);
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

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const res = await api.analyzeUrl(url.trim(), isAiEnabled);
      setResult(res);
      if (res.page_title) {
        setCustomName(res.page_title);
      }
    } catch (err: any) {
      setError(err.message || "Failed to analyze URL.");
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
    setScrapeSuccess(false);

    const incList =
      ingestMode === "FILTERED"
        ? includeKeywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean)
        : [];
    const excList =
      ingestMode === "FILTERED"
        ? excludeKeywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean)
        : [];
    const targetCats =
      ingestMode === "FILTERED" ? selectedCategories : [];

    const effectiveLimit =
      jobLimitMode === "ALL"
        ? null
        : jobLimitMode === "CUSTOM"
        ? Math.max(1, parseInt(customJobLimit, 10) || 50)
        : parseInt(jobLimitMode, 10);

    try {
      const cron =
        scheduleType === "NEVER"
          ? undefined
          : scheduleType === "EVERY_6_HOURS"
          ? "0 */6 * * *"
          : scheduleType === "EVERY_12_HOURS"
          ? "0 */12 * * *"
          : scheduleType === "DAILY"
          ? "0 0 * * *"
          : "0 0 * * 0";

      const sourceName = customName.trim() || result.page_title || url;

      const source = await api.createSource({
        name: sourceName,
        custom_name: customName.trim() || undefined,
        url: url.trim(),
        scraper_type: result.scraper_type,
        ats_type: result.ats_type,
        target_categories: targetCats,
        target_keywords: {
          include: incList,
          exclude: excList,
          job_limit: effectiveLimit,
        },
        job_limit: effectiveLimit,
        schedule_type: scheduleType,
        is_auto_fetch_enabled: scheduleType !== "NEVER",
        schedule_cron: cron,
        is_ai_enabled: isAiEnabled,
      });

      setCreatedSourceInfo({
        id: String(source.id),
        name: sourceName,
        url: url.trim(),
        mode: ingestMode === "ALL_JOBS" ? "All Jobs (100% Full Catalog)" : `Filtered (${targetCats.length} Categories)`,
        limit: effectiveLimit ? `Capped at ${effectiveLimit} jobs` : "All Discovered Jobs (No Limit)",
      });

      // Open the confirmation popup modal immediately
      setShowModal(true);

      // Trigger immediate scrape run
      const runRes = await api.triggerScrape(source.id);
      const runId = runRes.message.includes("Run ID:")
        ? runRes.message.split("Run ID:")[1].trim()
        : String(source.id);
      setActiveRunId(runId);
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
      <Card className="shadow-xs border-neutral-200/80 dark:border-neutral-800">
        <CardContent className="pt-5 space-y-4">
          <form onSubmit={handleAnalyze} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-4 w-4 text-neutral-400" />
              <Input
                type="url"
                required
                placeholder="https://company.com/careers, boards.greenhouse.io/stripe, or portal URL..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="pl-9 h-10 text-xs bg-neutral-50 dark:bg-neutral-900 border-neutral-200 dark:border-neutral-800"
              />
            </div>
            <Button
              type="submit"
              disabled={loading || !url.trim()}
              className="h-10 px-5 font-medium text-xs"
            >
              {loading ? (
                <>
                  <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                  Analyzing...
                </>
              ) : (
                "Analyze Target"
              )}
            </Button>
          </form>

          {/* AI Enhancement Master Toggle */}
          <div className="flex items-center justify-between p-3 rounded-lg border border-neutral-200/80 dark:border-neutral-800 bg-neutral-50/50 dark:bg-neutral-900/50">
            <div className="flex items-center gap-2.5">
              <div className="p-1.5 rounded-md bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-400">
                <Cpu className="h-3.5 w-3.5" />
              </div>
              <div>
                <div className="text-xs font-medium text-neutral-900 dark:text-neutral-100 flex items-center gap-1.5">
                  AI Enhancement Engine
                  <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-neutral-200/80 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-400">
                    Optional
                  </span>
                </div>
                <div className="text-[11px] text-neutral-500">
                  {isAiEnabled
                    ? "Normal extraction + AI fallback for complex unstructured fields (configured in Settings)."
                    : "Normal deterministic scraper only. Zero external AI API calls."}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsAiEnabled(!isAiEnabled)}
              className={`px-2.5 py-1 text-[11px] font-mono rounded-md border transition-all ${
                isAiEnabled
                  ? "bg-neutral-900 text-white border-neutral-900 dark:bg-neutral-100 dark:text-neutral-900 dark:border-neutral-100 shadow-xs"
                  : "bg-neutral-100 dark:bg-neutral-850 text-neutral-600 dark:text-neutral-400 border-neutral-200 dark:border-neutral-800"
              }`}
            >
              {isAiEnabled ? "AI ON" : "AI OFF"}
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Error Diagnostics Banner */}
      {error && (
        <ErrorDiagnosticsCard
          diagnostic={diagnoseError(error, url)}
          onDismiss={() => setError(null)}
        />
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
                    Auto-Fetch Frequency
                  </label>
                  <select
                    value={scheduleType}
                    onChange={(e) => setScheduleType(e.target.value as ScheduleType)}
                    className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium"
                  >
                    <option value="NEVER">Never (Manual Only) [Default]</option>
                    <option value="EVERY_6_HOURS">Every 6 Hours</option>
                    <option value="EVERY_12_HOURS">Every 12 Hours</option>
                    <option value="DAILY">Daily at Midnight</option>
                    <option value="WEEKLY">Weekly</option>
                  </select>
                </div>
              </div>

              {/* Ingestion Scope Mode Selector */}
              <div className="space-y-3 pt-1">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block">
                  Ingestion Scope & Strategy
                </label>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div
                    onClick={() => setIngestMode("ALL_JOBS")}
                    className={`cursor-pointer p-3.5 rounded-xl border transition-all ${
                      ingestMode === "ALL_JOBS"
                        ? "border-blue-600 bg-blue-50/60 dark:bg-blue-950/40 ring-2 ring-blue-600/20"
                        : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 font-semibold text-xs text-slate-900 dark:text-slate-100">
                        <Database className={`h-4 w-4 ${ingestMode === "ALL_JOBS" ? "text-blue-600" : "text-slate-400"}`} />
                        Ingest All Jobs (Recommended)
                      </div>
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300">
                        100% Full Catalog
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 mt-1.5 leading-relaxed">
                      Fetches every single job listing discovered across all pages with zero category or keyword filtering.
                    </p>
                  </div>

                  <div
                    onClick={() => setIngestMode("FILTERED")}
                    className={`cursor-pointer p-3.5 rounded-xl border transition-all ${
                      ingestMode === "FILTERED"
                        ? "border-blue-600 bg-blue-50/60 dark:bg-blue-950/40 ring-2 ring-blue-600/20"
                        : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 font-semibold text-xs text-slate-900 dark:text-slate-100">
                        <Filter className={`h-4 w-4 ${ingestMode === "FILTERED" ? "text-blue-600" : "text-slate-400"}`} />
                        Filter by Category & Keywords
                      </div>
                      <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                        Selective
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 mt-1.5 leading-relaxed">
                      Only ingests job listings matching chosen industry categories and specific keyword criteria.
                    </p>
                  </div>
                </div>
              </div>

              {/* Keyword & Category Filters (Visible when Filtered mode is selected) */}
              {ingestMode === "FILTERED" ? (
                <div className="space-y-4 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/30 animate-in fade-in duration-200">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 block mb-1">
                        Include Keywords (Comma separated)
                      </label>
                      <Input
                        placeholder="e.g. tax, senior accountant, audit manager"
                        value={includeKeywords}
                        onChange={(e) => setIncludeKeywords(e.target.value)}
                        className="text-xs h-8 bg-white dark:bg-slate-900"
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
                        className="text-xs h-8 bg-white dark:bg-slate-900"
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
                </div>
              ) : (
                <div className="p-3 rounded-lg border border-blue-200 dark:border-blue-900/50 bg-blue-50/40 dark:bg-blue-950/20 flex items-center gap-2.5 text-xs text-blue-800 dark:text-blue-300">
                  <CheckCircle2 className="h-4 w-4 text-blue-600 shrink-0" />
                  <span>
                    <strong>All Jobs Mode Active:</strong> Every single job listing found across all pages will be extracted, normalized, and saved to your database.
                  </span>
                </div>
              )}

              {/* Job Ingestion Quantity Limit Selector */}
              <div className="space-y-3 pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                    <SlidersHorizontal className="h-3.5 w-3.5 text-blue-600" />
                    Job Ingestion Quantity Limit
                  </label>
                  <span className="text-[11px] text-slate-500 font-medium">
                    {jobLimitMode === "ALL"
                      ? "Extract 100% full catalog (No Limit)"
                      : jobLimitMode === "CUSTOM"
                      ? `Capped at max ${customJobLimit || 50} jobs`
                      : `Capped at max ${jobLimitMode} jobs`}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {(["ALL", "25", "50", "100", "250", "500", "CUSTOM"] as const).map((mode) => {
                    const isSelected = jobLimitMode === mode;
                    const label =
                      mode === "ALL"
                        ? "All Jobs (No Limit)"
                        : mode === "CUSTOM"
                        ? "Custom Count"
                        : `${mode} Jobs`;
                    return (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setJobLimitMode(mode)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-all ${
                          isSelected
                            ? "bg-neutral-900 text-white border-neutral-900 dark:bg-neutral-100 dark:text-neutral-900 dark:border-neutral-100 shadow-xs"
                            : "bg-white dark:bg-neutral-900 text-neutral-700 dark:text-neutral-300 border-neutral-200 dark:border-neutral-800 hover:bg-neutral-50 dark:hover:bg-neutral-850"
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>

                {jobLimitMode === "CUSTOM" && (
                  <div className="flex items-center gap-2.5 pt-1 animate-in fade-in duration-200">
                    <span className="text-xs text-neutral-600 dark:text-neutral-400 font-medium flex items-center gap-1">
                      <Hash className="h-3 w-3 text-neutral-400" /> Max jobs to scrape:
                    </span>
                    <Input
                      type="number"
                      min="1"
                      max="10000"
                      value={customJobLimit}
                      onChange={(e) => setCustomJobLimit(e.target.value)}
                      className="w-28 h-8 text-xs bg-white dark:bg-neutral-900 font-medium"
                      placeholder="e.g. 50"
                    />
                    <span className="text-[11px] text-neutral-400">positions</span>
                  </div>
                )}
              </div>

              {/* AI Enrichment Settings Toggle */}
              <div className="space-y-2 pt-2 border-t border-neutral-100 dark:border-neutral-800">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-neutral-700 dark:text-neutral-300 flex items-center gap-1.5 cursor-pointer" onClick={() => setIsAiEnabled(!isAiEnabled)}>
                    <Cpu className="h-3.5 w-3.5 text-neutral-700 dark:text-neutral-300" />
                    AI Auto-Enrichment (OpenRouter / Fallback)
                  </label>
                  <button
                    type="button"
                    onClick={() => setIsAiEnabled(!isAiEnabled)}
                    className={`relative inline-flex h-5 w-10 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                      isAiEnabled ? "bg-neutral-900 dark:bg-neutral-100" : "bg-neutral-300 dark:bg-neutral-700"
                    }`}
                  >
                    <span
                      className={`pointer-events-none inline-block h-4 w-4 transform rounded-full ${isAiEnabled ? "bg-white dark:bg-neutral-900" : "bg-white"} shadow ring-0 transition duration-200 ease-in-out ${
                        isAiEnabled ? "translate-x-5" : "translate-x-0"
                      }`}
                    />
                  </button>
                </div>
                <p className="text-[11px] text-neutral-500 leading-relaxed">
                  Automatically restructures job descriptions into clean bulleted Markdown, infers primary taxonomy and tags skills using free OpenRouter models.
                </p>
              </div>

              {/* Sample Extracted Jobs Preview Table */}
              <div className="space-y-2 pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Extraction Preview ({result.sample_jobs.length} sample positions detected)
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {result.sample_jobs.length > 0 ? "In-memory test mode preview" : "Adaptive multi-page crawler ready"}
                  </span>
                </div>

                {result.diagnostic_details?.is_blocked || result.detected_strategy.includes("Cloudflare") ? (
                  <div className="p-4 rounded-xl border border-amber-300 bg-amber-50/70 dark:bg-amber-950/30 dark:border-amber-800 space-y-2.5 text-xs text-amber-950 dark:text-amber-200">
                    <div className="font-semibold flex items-center gap-2 text-amber-900 dark:text-amber-100 text-sm">
                      <ShieldAlert className="h-4 w-4 text-amber-600 shrink-0" />
                      Anti-Bot Verification Detected (Cloudflare Turnstile)
                    </div>
                    <div className="text-xs text-amber-800 dark:text-amber-300 leading-relaxed space-y-1">
                      <p>
                        <strong className="text-amber-950 dark:text-amber-100">Why 0 jobs were extracted: </strong>
                        {result.diagnostic_details?.explanation ||
                          "This website enforces Cloudflare Turnstile bot verification. Automated crawlers receive an interactive captcha interstitial ('Just a moment...') rather than the job listings."}
                      </p>
                    </div>
                    <div className="p-3 bg-white/80 dark:bg-slate-900/80 rounded-lg border border-amber-200 dark:border-amber-800/60 text-xs">
                      <span className="font-semibold text-blue-700 dark:text-blue-300 mr-1.5">
                        Recommended Fix:
                      </span>
                      <span className="text-slate-700 dark:text-slate-300">
                        {result.diagnostic_details?.suggestion ||
                          "Automated headless scraping is blocked on this specific domain. Search for the employer's direct ATS career board (e.g. Greenhouse, Lever, Workday) or public job platforms (e.g. JobLeads, LinkedIn) which do not enforce interactive captcha challenges."}
                      </span>
                    </div>
                  </div>
                ) : result.sample_jobs.length === 0 ? (
                  <div className="p-4 rounded-lg border border-neutral-200/80 bg-neutral-50/50 dark:bg-neutral-900/50 dark:border-neutral-800 space-y-1.5 text-xs text-neutral-800 dark:text-neutral-200">
                    <div className="font-semibold flex items-center gap-2">
                      <Globe className="h-4 w-4 text-neutral-600 dark:text-neutral-400 shrink-0" />
                      Dynamic Browser & Infinite Scroll Ingestion Ready
                    </div>
                    <div className="text-[11px] text-neutral-600 dark:text-neutral-400 leading-relaxed">
                      {result.diagnostic_details?.explanation ||
                        "This job board uses dynamic JavaScript rendering, split two-pane listings, or infinite scrolling. The complete browser crawler will automatically traverse pages, scroll containers, and harvest all positions upon starting full ingestion."}
                    </div>
                    {result.diagnostic_details?.suggestion && (
                      <div className="text-[11px] text-neutral-500 pt-1">
                        <strong>Tip: </strong>{result.diagnostic_details.suggestion}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="rounded-lg border border-neutral-200/80 dark:border-neutral-800 overflow-hidden">
                    <Table>
                      <TableHeader>
                        <TableRow className="bg-neutral-50 dark:bg-neutral-850 text-xs">
                          <TableHead>Job Title</TableHead>
                          <TableHead>Hiring Company</TableHead>
                          <TableHead>Location</TableHead>
                          <TableHead>Type</TableHead>
                          <TableHead className="text-right">Apply Link</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {result.sample_jobs.slice(0, 5).map((job, idx) => (
                          <TableRow key={idx} className="text-xs">
                            <TableCell className="font-medium text-neutral-900 dark:text-neutral-100">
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
                                href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`}
                                target="_blank"
                                rel="noreferrer"
                                className="text-neutral-600 hover:text-neutral-900 dark:hover:text-neutral-100 hover:underline inline-flex items-center gap-1 font-medium"
                              >
                                View <ExternalLink className="h-3 w-3" />
                              </a>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                )}
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-3 pt-4 border-t border-neutral-100 dark:border-neutral-800">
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
                  disabled={savingSource}
                  className={
                    result.diagnostic_details?.is_blocked
                      ? "bg-amber-600 hover:bg-amber-700 text-white text-xs h-9 gap-1.5 shadow-sm"
                      : "text-xs h-9 gap-1.5"
                  }
                >
                  {savingSource ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Registering & Launching...
                    </>
                  ) : result.diagnostic_details?.is_blocked ? (
                    <>
                      <AlertTriangle className="h-3.5 w-3.5 text-white" />
                      Force Ingestion (Cloudflare Protected)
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

      {/* Live Scraping Progress Meter (Inline on Page) */}
      {liveProgress && (
        <Card className="border-neutral-200/80 bg-neutral-50/50 dark:bg-neutral-900/50 dark:border-neutral-800 shadow-xs animate-in fade-in duration-300">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-semibold text-neutral-900 dark:text-neutral-100 flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-neutral-600 dark:text-neutral-400" />
                Live Ingestion in Progress...
              </CardTitle>
              <Badge variant="outline" className="text-xs font-mono">
                {liveProgress.status}
              </Badge>
            </div>
            <CardDescription className="text-xs text-neutral-500">
              Current parsing target: {liveProgress.current_job_title || "Traversing pages..."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="p-2.5 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                <div className="text-lg font-bold text-neutral-900 dark:text-white">
                  {liveProgress.pages_scanned}
                </div>
                <div className="text-[11px] text-neutral-500 font-medium">Pages Scanned</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                <div className="text-lg font-bold text-neutral-900 dark:text-neutral-100">
                  {liveProgress.jobs_discovered}
                </div>
                <div className="text-[11px] text-neutral-500 font-medium">Discovered</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400">
                  {liveProgress.jobs_new}
                </div>
                <div className="text-[11px] text-neutral-500 font-medium">New Jobs</div>
              </div>
              <div className="p-2.5 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                <div className="text-lg font-bold text-neutral-600 dark:text-neutral-400">
                  {liveProgress.jobs_duplicate}
                </div>
                <div className="text-[11px] text-neutral-500 font-medium">Duplicates Filtered</div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Completion Notification */}
      {scrapeSuccess && (
        <div className="p-3.5 rounded-lg border border-emerald-500/20 bg-emerald-500/10 flex items-center justify-between text-emerald-800 dark:text-emerald-300 text-xs">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            <span className="font-medium">Ingestion completed successfully. All records normalized and deduplicated.</span>
          </div>
          <Button
            size="sm"
            onClick={() => router.push("/jobs")}
            className="text-xs h-7"
          >
            View Jobs →
          </Button>
        </div>
      )}

      {/* Confirmation & Live Progress Pop-up Dialog Modal */}
      <Dialog open={showModal} onOpenChange={setShowModal}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-md bg-neutral-100 dark:bg-neutral-800 flex items-center justify-center text-neutral-800 dark:text-neutral-200 shrink-0">
                <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              </div>
              <div>
                <DialogTitle className="text-base font-semibold text-neutral-900 dark:text-neutral-100">
                  New Source Added & Ingestion Started
                </DialogTitle>
                <DialogDescription className="text-xs text-neutral-500 mt-0.5">
                  The career portal is registered and the scraping engine is actively collecting jobs.
                </DialogDescription>
              </div>
            </div>
          </DialogHeader>

          <div className="space-y-4 pt-2">
            {/* Source Details Card */}
            {createdSourceInfo && (
              <div className="p-3 rounded-lg bg-neutral-50 dark:bg-neutral-850 border border-neutral-200 dark:border-neutral-800 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-neutral-800 dark:text-neutral-200 text-sm truncate max-w-[240px]">
                    {createdSourceInfo.name}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Badge variant="secondary" className="text-[10px] font-mono">
                      {createdSourceInfo.mode}
                    </Badge>
                    <Badge variant="outline" className="text-[10px] font-mono">
                      {createdSourceInfo.limit}
                    </Badge>
                  </div>
                </div>
                <div className="text-neutral-500 truncate text-[11px]">
                  {createdSourceInfo.url}
                </div>
              </div>
            )}

            {/* Live Telemetry inside Modal */}
            <div className="p-4 rounded-lg border border-neutral-200/80 bg-neutral-50/50 dark:bg-neutral-900/50 dark:border-neutral-800 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-semibold text-neutral-900 dark:text-neutral-200">
                  {scrapeSuccess ? (
                    <>
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      <span className="text-emerald-700 dark:text-emerald-300 font-semibold">Ingestion Complete</span>
                    </>
                  ) : (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin text-neutral-600" />
                      <span>Ingestion Progress Live Telemetry</span>
                    </>
                  )}
                </div>
                <Badge
                  variant={scrapeSuccess ? "success" : "outline"}
                  className="text-[10px] font-mono"
                >
                  {liveProgress?.status || (scrapeSuccess ? "COMPLETED" : "RUNNING")}
                </Badge>
              </div>

              {liveProgress?.current_job_title && (
                <div className="text-[11px] text-neutral-600 dark:text-neutral-400 truncate">
                  <span className="text-neutral-400">Currently parsing:</span>{" "}
                  <strong>{liveProgress.current_job_title}</strong>
                </div>
              )}

              {/* Progress Grid */}
              <div className="grid grid-cols-4 gap-2 text-center pt-1">
                <div className="p-2 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                  <div className="text-base font-bold text-neutral-900 dark:text-white">
                    {liveProgress?.pages_scanned ?? 0}
                  </div>
                  <div className="text-[10px] text-neutral-500">Pages</div>
                </div>
                <div className="p-2 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                  <div className="text-base font-bold text-neutral-900 dark:text-neutral-100">
                    {liveProgress?.jobs_discovered ?? 0}
                  </div>
                  <div className="text-[10px] text-neutral-500">Found</div>
                </div>
                <div className="p-2 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                  <div className="text-base font-bold text-emerald-600 dark:text-emerald-400">
                    {liveProgress?.jobs_new ?? 0}
                  </div>
                  <div className="text-[10px] text-neutral-500">Saved</div>
                </div>
                <div className="p-2 bg-white dark:bg-neutral-900 rounded-lg border border-neutral-200 dark:border-neutral-800">
                  <div className="text-base font-bold text-neutral-600 dark:text-neutral-400">
                    {liveProgress?.jobs_duplicate ?? 0}
                  </div>
                  <div className="text-[10px] text-neutral-500">Duplicate</div>
                </div>
              </div>
            </div>

            {scrapeSuccess && (
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-800 dark:text-emerald-300 flex items-center gap-2 font-medium">
                <Check className="h-4 w-4 text-emerald-600 shrink-0" />
                All jobs have been ingested, deduplicated, and are ready in your Jobs Database!
              </div>
            )}
          </div>

          <DialogFooter className="mt-2 sm:justify-between flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowModal(false)}
              className="text-xs h-8"
            >
              Close & Stay
            </Button>
            {createdSourceInfo?.id && !scrapeSuccess && (
              <Button
                variant="outline"
                size="sm"
                onClick={async () => {
                  try {
                    await api.stopScrape(Number(createdSourceInfo.id));
                  } catch (e) {
                    console.error("Failed to stop scrape:", e);
                  }
                }}
                className="text-xs h-8 border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100 dark:bg-amber-950/40 dark:text-amber-300 gap-1"
              >
                <Pause className="h-3 w-3 text-amber-600 fill-amber-600" />
                Pause / Stop Scrape
              </Button>
            )}
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setShowModal(false);
                  router.push("/sources");
                }}
                className="text-xs h-8"
              >
                View Sources
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  setShowModal(false);
                  router.push("/jobs");
                }}
                className="text-xs h-8 gap-1"
              >
                <Database className="h-3.5 w-3.5" />
                Open Jobs Database
              </Button>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
