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
  ShieldAlert,
  Loader2,
  Tag as TagIcon,
  Key,
  Settings as SettingsIcon,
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
  "Finance",
  "Engineering",
  "Operations",
  "Legal",
];

export function URLAnalyzer() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [customName, setCustomName] = useState("");
  const [selectedCategories, setSelectedCategories] = useState<string[]>(["Tax", "Accounting", "Finance"]);
  const [isAiEnabled, setIsAiEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [savingSource, setSavingSource] = useState(false);
  const [cronSchedule, setCronSchedule] = useState("0 */6 * * *"); // default every 6 hours

  // AI Configuration State
  const [showAiConfig, setShowAiConfig] = useState(false);
  const [aiProvider, setAiProvider] = useState<"gemini" | "openai">("gemini");
  const [geminiKey, setGeminiKey] = useState("");
  const [openaiKey, setOpenaiKey] = useState("");
  const [aiSaved, setAiSaved] = useState(false);
  const [aiConfigured, setAiConfigured] = useState(false);

  // Live Scraping Progress Telemetry
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [liveProgress, setLiveProgress] = useState<LiveProgress | null>(null);
  const [scrapeSuccess, setScrapeSuccess] = useState(false);
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    // Load initial AI settings
    api.getAiSettings()
      .then((res) => {
        setAiConfigured(res.is_available);
        setAiProvider(res.active_provider === "openai" ? "openai" : "gemini");
      })
      .catch(() => {});
  }, []);

  const handleSaveAiSettings = async () => {
    try {
      const res = await api.updateAiSettings({
        provider: aiProvider,
        gemini_api_key: geminiKey || undefined,
        openai_api_key: openaiKey || undefined,
      });
      setAiConfigured(res.is_available);
      setAiSaved(true);
      setTimeout(() => {
        setAiSaved(false);
        setShowAiConfig(false);
      }, 1500);
    } catch (err) {
      alert("Failed to save AI configuration.");
    }
  };

  const toggleCategory = (cat: string) => {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const data = await api.analyzeUrl(url.trim(), isAiEnabled);
      setResult(data);
      if (!customName) {
        const derived =
          data.page_title?.replace(/careers|jobs|–|-|at/gi, "").trim() ||
          (data.ats_type !== "UNKNOWN" ? `${data.ats_type} Portal` : "Target Source");
        setCustomName(derived);
      }
    } catch (err: any) {
      setError(err.message || "Failed to analyze URL.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveAndRun = async () => {
    if (!result) return;
    setSavingSource(true);
    setError(null);
    setScrapeSuccess(false);

    try {
      const companyName =
        customName.trim() ||
        result.page_title?.replace(/careers|jobs|–|-|at/gi, "").trim() ||
        (result.ats_type !== "UNKNOWN" ? result.ats_type : "Target Source");

      const created = await api.createSource({
        name: companyName,
        custom_name: customName.trim() || companyName,
        url: result.url,
        scraper_type: result.scraper_type,
        ats_type: result.ats_type,
        target_categories: selectedCategories,
        schedule_cron: cronSchedule || undefined,
        is_ai_enabled: isAiEnabled,
        rate_limit_delay_seconds: 2.0,
      });

      // Trigger immediate scrape
      const runRes = await api.triggerScrape(created.id);
      setActiveRunId(String(created.id));

      // Poll progress
      startPollingProgress(String(created.id));
    } catch (err: any) {
      setError(err.message || "Failed to save source.");
      setSavingSource(false);
    }
  };

  const startPollingProgress = (sourceId: string) => {
    let elapsed = 0;
    if (timerRef.current) clearInterval(timerRef.current);

    timerRef.current = setInterval(async () => {
      elapsed += 1;
      try {
        const active = await api.getActiveRuns();
        const current = active.find((r) => String(r.source_id) === sourceId);
        if (current) {
          setLiveProgress(current);
          if (current.status === "COMPLETED") {
            if (timerRef.current) clearInterval(timerRef.current);
            setSavingSource(false);
            setScrapeSuccess(true);
          }
        } else if (elapsed > 4) {
          if (timerRef.current) clearInterval(timerRef.current);
          setSavingSource(false);
          setScrapeSuccess(true);
        }
      } catch {
        // Continue polling
      }
    }, 1000);
  };

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const formatElapsed = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  return (
    <div className="space-y-6">
      {/* Input Card */}
      <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg flex items-center gap-2">
              <Globe className="h-5 w-5 text-blue-600" />
              Universal URL Inspector & Scraper Tester
            </CardTitle>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowAiConfig(!showAiConfig)}
              className="text-xs h-8 gap-1.5"
            >
              <Key className="h-3.5 w-3.5 text-amber-500" />
              {aiConfigured ? "AI API: Configured ✓" : "Configure AI API Key"}
            </Button>
          </div>
          <CardDescription>
            Enter any company career page, custom WordPress job portal (e.g. zillionsolutionsgroup.ca), or ATS board URL (Greenhouse, Lever, Ashby, Workday).
          </CardDescription>
        </CardHeader>
        <CardContent>
          {/* AI Configuration Panel */}
          {showAiConfig && (
            <div className="mb-5 p-4 rounded-xl bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/40 space-y-3 animate-in fade-in duration-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-amber-900 dark:text-amber-200 flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-amber-600" />
                  AI Fallback & Extraction Provider Configuration
                </span>
                <Badge variant={aiConfigured ? "success" : "outline"} className="text-[10px]">
                  {aiConfigured ? "Active" : "Not Set"}
                </Badge>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-300">AI Provider</label>
                  <select
                    value={aiProvider}
                    onChange={(e) => setAiProvider(e.target.value as any)}
                    className="w-full h-8 mt-1 px-2 text-xs rounded border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
                  >
                    <option value="gemini">Google Gemini API (Recommended / High-Speed)</option>
                    <option value="openai">OpenAI (GPT-4o / GPT-4o-mini)</option>
                  </select>
                </div>

                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-300">
                    {aiProvider === "gemini" ? "Google Gemini API Key" : "OpenAI API Key"}
                  </label>
                  <Input
                    type="password"
                    placeholder={aiProvider === "gemini" ? "AIzaSy..." : "sk-..."}
                    value={aiProvider === "gemini" ? geminiKey : openaiKey}
                    onChange={(e) =>
                      aiProvider === "gemini" ? setGeminiKey(e.target.value) : setOpenaiKey(e.target.value)
                    }
                    className="h-8 mt-1 text-xs"
                  />
                </div>
              </div>

              <div className="flex items-center justify-between pt-1">
                <p className="text-[11px] text-slate-500">
                  Strictly opt-in. The engine defaults to deterministic heuristic parsing and only invokes AI for complex unstructured documents.
                </p>
                <Button
                  size="sm"
                  onClick={handleSaveAiSettings}
                  className="h-8 text-xs bg-amber-600 hover:bg-amber-700 text-white"
                >
                  {aiSaved ? "Saved ✓" : "Save API Key"}
                </Button>
              </div>
            </div>
          )}

          <form onSubmit={handleAnalyze} className="space-y-4">
            <div className="flex gap-3">
              <div className="relative flex-1">
                <Input
                  type="url"
                  placeholder="e.g. https://zillionsolutionsgroup.ca/career/all-jobs/ or https://boards.greenhouse.io/stripe"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  className="h-11 text-sm pl-4 pr-10"
                  required
                />
              </div>
              <Button type="submit" disabled={loading} className="h-11 px-6 gap-2">
                <Search className="h-4 w-4" />
                {loading ? "Inspecting Target..." : "Analyze & Preview"}
              </Button>
            </div>

            {/* Target Category Pre-Filters */}
            <div className="pt-2">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5 mb-2">
                <TagIcon className="h-3.5 w-3.5 text-blue-600" />
                Target Job Categories (Pre-Filter Pipeline):
              </label>
              <div className="flex flex-wrap gap-2">
                {PRESET_CATEGORIES.map((cat) => {
                  const isSelected = selectedCategories.includes(cat);
                  return (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => toggleCategory(cat)}
                      className={`px-3 py-1 rounded-full text-xs font-medium transition-all ${
                        isSelected
                          ? "bg-blue-600 text-white shadow-sm"
                          : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700"
                      }`}
                    >
                      {cat} {isSelected && "✓"}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Quick Demo Examples */}
            <div className="flex items-center gap-2 text-xs text-slate-500 pt-1">
              <span className="font-semibold text-slate-700 dark:text-slate-300">Quick Test URLs:</span>
              <button
                type="button"
                onClick={() => setUrl("https://zillionsolutionsgroup.ca/career/all-jobs/")}
                className="underline hover:text-blue-600 text-blue-600 font-medium"
              >
                WordPress Job Portal (Zillion Solutions)
              </button>
              <span>•</span>
              <button
                type="button"
                onClick={() => setUrl("https://boards.greenhouse.io/stripe")}
                className="underline hover:text-blue-600"
              >
                Greenhouse (Stripe)
              </button>
              <span>•</span>
              <button
                type="button"
                onClick={() => setUrl("https://jobs.lever.co/spotify")}
                className="underline hover:text-blue-600"
              >
                Lever (Spotify)
              </button>
            </div>

            {/* Options */}
            <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={isAiEnabled}
                  onChange={(e) => setIsAiEnabled(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                <span className="flex items-center gap-1">
                  <Sparkles className="h-3.5 w-3.5 text-amber-500" />
                  Enable AI Fallback & Enrichment (Only for ambiguous structures)
                </span>
              </label>

              <span className="text-slate-400">Two-stage deterministic extraction</span>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Error Message */}
      {error && (
        <div className="p-4 rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/50 flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-red-600 mt-0.5" />
          <div>
            <h4 className="text-sm font-semibold text-red-900 dark:text-red-200">Analysis Error</h4>
            <p className="text-sm text-red-700 dark:text-red-300 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* Live Scraping Progress Telemetry Banner */}
      {savingSource && (
        <Card className="border-blue-200 dark:border-blue-900 bg-blue-50/50 dark:bg-blue-950/20 shadow-md animate-in fade-in duration-300">
          <CardContent className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Loader2 className="h-6 w-6 text-blue-600 animate-spin" />
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    Live Scraping in Progress
                  </h3>
                  <p className="text-xs text-slate-500">
                    {liveProgress?.current_job_title || "Fetching postings and applying deduplication..."}
                  </p>
                </div>
              </div>
              <div className="text-right">
                <Badge variant="outline" className="bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200">
                  Elapsed: {formatElapsed(liveProgress?.elapsed_seconds || 0)}
                </Badge>
              </div>
            </div>

            {/* Metrics Ticker */}
            <div className="grid grid-cols-5 gap-3 pt-2">
              <div className="p-2.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center">
                <div className="text-xs text-slate-500 font-medium">Discovered</div>
                <div className="text-lg font-bold text-slate-900 dark:text-white">
                  {liveProgress?.jobs_discovered || 0}
                </div>
              </div>
              <div className="p-2.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center">
                <div className="text-xs text-slate-500 font-medium">Matching</div>
                <div className="text-lg font-bold text-blue-600">
                  {liveProgress?.jobs_matching || 0}
                </div>
              </div>
              <div className="p-2.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center">
                <div className="text-xs text-slate-500 font-medium">New Added</div>
                <div className="text-lg font-bold text-emerald-600">
                  {liveProgress?.jobs_new || 0}
                </div>
              </div>
              <div className="p-2.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center">
                <div className="text-xs text-slate-500 font-medium">Duplicates</div>
                <div className="text-lg font-bold text-amber-600">
                  {liveProgress?.jobs_duplicate || 0}
                </div>
              </div>
              <div className="p-2.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center">
                <div className="text-xs text-slate-500 font-medium">Errors</div>
                <div className="text-lg font-bold text-red-600">
                  {liveProgress?.errors_count || 0}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Success Notification */}
      {scrapeSuccess && (
        <Card className="border-emerald-200 dark:border-emerald-900 bg-emerald-50/60 dark:bg-emerald-950/20 shadow-sm">
          <CardContent className="p-5 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-6 w-6 text-emerald-600" />
              <div>
                <h4 className="text-sm font-bold text-emerald-900 dark:text-emerald-200">
                  Scrape Completed Successfully!
                </h4>
                <p className="text-xs text-emerald-700 dark:text-emerald-300 mt-0.5">
                  The source has been added to your automated pipeline and jobs have been deduplicated into the database.
                </p>
              </div>
            </div>
            <Button onClick={() => router.push("/jobs")} className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2">
              View Ingested Jobs
              <ArrowRight className="h-4 w-4" />
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Result Card */}
      {result && !scrapeSuccess && (
        <div className="space-y-6 animate-in fade-in duration-300">
          {/* Diagnostic Banner */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  <CardTitle className="text-base">Structure Detection & Scraper Validation</CardTitle>
                </div>
                <Badge variant={result.is_supported_ats ? "default" : "secondary"}>
                  {result.detected_strategy || (result.ats_type !== "UNKNOWN" ? `${result.ats_type} Engine` : "Generic Adaptive Parser")}
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 p-4 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-100 dark:border-slate-800 text-sm">
                <div>
                  <span className="text-xs text-slate-500 font-medium">Detected ATS / Strategy</span>
                  <div className="font-semibold text-slate-900 dark:text-white mt-0.5">
                    {result.detected_strategy}
                  </div>
                </div>
                <div>
                  <span className="text-xs text-slate-500 font-medium">Confidence Score</span>
                  <div className="font-semibold text-emerald-600 mt-0.5 flex items-center gap-1">
                    {Math.round(result.confidence_score * 100)}%
                    <span className="text-xs font-normal text-slate-400">
                      {result.confidence_score >= 0.85 ? "High Accuracy" : "Heuristic"}
                    </span>
                  </div>
                </div>
                <div>
                  <span className="text-xs text-slate-500 font-medium">Discovered Postings</span>
                  <div className="font-semibold text-slate-900 dark:text-white mt-0.5">
                    {result.discovered_jobs_count} jobs found
                  </div>
                </div>
                <div>
                  <span className="text-xs text-slate-500 font-medium">Page Title / Company</span>
                  <div className="font-semibold text-slate-900 dark:text-white truncate mt-0.5">
                    {result.page_title || "N/A"}
                  </div>
                </div>
              </div>

              {/* Source Configuration Form */}
              <div className="mt-5 space-y-4 pt-4 border-t border-slate-200 dark:border-slate-800">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Custom Source Name
                    </label>
                    <Input
                      type="text"
                      placeholder="e.g. Zillion Solutions Career Portal"
                      value={customName}
                      onChange={(e) => setCustomName(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Automated Schedule (Cron Expression)
                    </label>
                    <Input
                      type="text"
                      placeholder="0 */6 * * * (Every 6 hours)"
                      value={cronSchedule}
                      onChange={(e) => setCronSchedule(e.target.value)}
                      className="mt-1 font-mono text-xs"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between pt-2">
                  <div className="text-xs text-slate-500">
                    Filtering for categories: <span className="font-semibold text-slate-700 dark:text-slate-300">{selectedCategories.join(", ") || "All Categories"}</span>
                  </div>
                  <Button
                    onClick={handleSaveAndRun}
                    disabled={savingSource}
                    className="gap-2 bg-blue-600 hover:bg-blue-700 text-white"
                  >
                    {savingSource ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Scraping & Ingesting...
                      </>
                    ) : (
                      <>
                        <Save className="h-4 w-4" />
                        Save Source & Run Scraper Now
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Sample Jobs Table Preview */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center justify-between">
                <span>Sample Extracted Jobs Preview ({result.sample_jobs.length} items)</span>
                <span className="text-xs font-normal text-slate-500">
                  High-fidelity direct extraction
                </span>
              </CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Job Title</TableHead>
                    <TableHead>Company</TableHead>
                    <TableHead>Location</TableHead>
                    <TableHead>Remote Type</TableHead>
                    <TableHead>Salary Raw</TableHead>
                    <TableHead className="text-right">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {result.sample_jobs.map((job, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="font-semibold text-slate-900 dark:text-white">
                        {job.title}
                      </TableCell>
                      <TableCell>{job.company}</TableCell>
                      <TableCell className="text-slate-500">{job.location || "Remote"}</TableCell>
                      <TableCell>
                        <Badge variant="outline">{job.remote_type || "UNKNOWN"}</Badge>
                      </TableCell>
                      <TableCell className="text-slate-500 font-mono text-xs">
                        {job.salary_raw || "Not Listed"}
                      </TableCell>
                      <TableCell className="text-right">
                        <a
                          href={job.apply_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline"
                        >
                          Direct Apply <ExternalLink className="h-3 w-3" />
                        </a>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
