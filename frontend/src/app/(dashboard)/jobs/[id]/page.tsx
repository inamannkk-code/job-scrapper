"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  Building2,
  MapPin,
  DollarSign,
  Calendar,
  ExternalLink,
  Star,
  Trash2,
  Sparkles,
  Layers,
  FolderTree,
  Tag as TagIcon,
  ShieldCheck,
  CheckCircle2,
  Copy,
  Globe,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { Job } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [enriching, setEnriching] = useState(false);

  useEffect(() => {
    async function fetchJob() {
      try {
        const data = await api.getJob(Number(resolvedParams.id));
        setJob(data);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    fetchJob();
  }, [resolvedParams.id]);

  if (loading) {
    return <div className="p-8 text-center text-slate-500">Loading position details...</div>;
  }

  if (!job) {
    return (
      <div className="p-8 text-center space-y-4">
        <p className="text-slate-600">Job position not found.</p>
        <Link href="/jobs">
          <Button variant="outline">Back to Jobs</Button>
        </Link>
      </div>
    );
  }

  const handleToggleFavorite = async () => {
    const newStatus = job.status === "FAVORITE" ? "UNVIEWED" : "FAVORITE";
    const updated = await api.updateJob(job.id, { status: newStatus });
    setJob(updated);
  };

  const handleEnrich = async () => {
    setEnriching(true);
    try {
      const enriched = await api.enrichJob(job.id);
      setJob(enriched);
    } catch (err: any) {
      alert(`AI enrichment failed: ${err.message}`);
    } finally {
      setEnriching(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Back Button & Actions */}
      <div className="flex items-center justify-between">
        <Link href="/jobs">
          <Button variant="ghost" size="sm" className="gap-2 text-xs">
            <ArrowLeft className="h-4 w-4" /> Back to Database
          </Button>
        </Link>

        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={handleEnrich}
            disabled={enriching}
            className="gap-2 text-xs border-amber-300 text-amber-800 bg-amber-50 hover:bg-amber-100 dark:border-amber-700 dark:bg-amber-950/30 dark:text-amber-300"
          >
            <Sparkles className={`h-3.5 w-3.5 text-amber-600 ${enriching ? "animate-spin" : ""}`} />
            {enriching ? "Enriching with AI..." : "Run AI Enrichment"}
          </Button>

          <Button
            variant="outline"
            size="sm"
            onClick={handleToggleFavorite}
            className="gap-2 text-xs"
          >
            <Star
              className={`h-3.5 w-3.5 ${
                job.status === "FAVORITE" ? "fill-amber-400 text-amber-400" : ""
              }`}
            />
            {job.status === "FAVORITE" ? "Favorited" : "Favorite"}
          </Button>

          <a href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`} target="_blank" rel="noreferrer">
            <Button size="sm" className="gap-2 text-xs bg-blue-600 hover:bg-blue-700 text-white">
              Apply on Company Site <ExternalLink className="h-3.5 w-3.5" />
            </Button>
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Content Area */}
        <div className="lg:col-span-2 space-y-6">
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="space-y-3 pb-4 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
                    {job.title}
                  </h1>
                  <p className="text-base font-semibold text-slate-700 dark:text-slate-300 mt-1 flex items-center gap-2">
                    <Building2 className="h-4 w-4 text-slate-400" />
                    {job.company}
                  </p>
                </div>
                {job.is_ai_enriched && (
                  <Badge variant="warning" className="gap-1 text-[11px]">
                    <Sparkles className="h-3 w-3" /> AI Enriched
                  </Badge>
                )}
              </div>

              {/* Badges Row */}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Badge variant="secondary" className="gap-1">
                  <MapPin className="h-3 w-3" /> {job.location || "Remote"}
                </Badge>
                <Badge variant="purple">{job.remote_type}</Badge>
                <Badge variant="outline">{job.experience_level}</Badge>
                <Badge variant="outline">{job.employment_type || "Full Time"}</Badge>
                {(job.source_name || job.source_name_cached) && (
                  <Badge variant="outline" className="gap-1 bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800">
                    <Globe className="h-3 w-3" /> {job.source_name || job.source_name_cached}
                  </Badge>
                )}
              </div>
            </CardHeader>

            <CardContent className="pt-6 space-y-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Job Description
              </h3>

              {job.description_markdown ? (
                <div className="space-y-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300 font-sans">
                  {job.description_markdown
                    .split("\n\n")
                    .map((block) => block.trim())
                    .filter(Boolean)
                    .map((block, bIdx) => {
                      // Check if block is a section header: **Heading** or ### Heading
                      const headerMatch = block.match(/^(?:#{1,6}\s*|\*\*)([^\n*#]+)(?:\*\*|#*)?$/);
                      if (headerMatch && !block.includes("\n")) {
                        return (
                          <div
                            key={bIdx}
                            className="font-bold text-slate-900 dark:text-slate-100 text-sm sm:text-base pt-3 pb-0.5"
                          >
                            {headerMatch[1].trim()}
                          </div>
                        );
                      }

                      // Check if block contains list items (starting with • or * or -)
                      const lines = block.split("\n");
                      const hasListItems = lines.some((l) => /^\s*([•\*\-]|\d+\.)\s+/.test(l));

                      if (hasListItems) {
                        return (
                          <div key={bIdx} className="space-y-2 py-1">
                            {lines.map((line, lIdx) => {
                              const trimmedLine = line.trim();
                              // Check if line is a bullet item
                              const itemMatch = trimmedLine.match(/^([•\*\-]|\d+\.)\s+(.+)$/);
                              if (itemMatch) {
                                return (
                                  <div
                                    key={lIdx}
                                    className="flex items-start gap-2.5 text-slate-700 dark:text-slate-300"
                                  >
                                    <span className="text-blue-600 dark:text-blue-400 font-bold select-none text-base leading-none mt-1">
                                      •
                                    </span>
                                    <span className="flex-1 leading-relaxed">
                                      {itemMatch[2].replace(/\*\*(.*?)\*\*/g, "$1")}
                                    </span>
                                  </div>
                                );
                              }

                              // Line is a sub-header inside block (e.g. **Heading**)
                              const lineHeaderMatch = trimmedLine.match(/^(?:#{1,6}\s*|\*\*)([^\n*#]+)(?:\*\*|#*)?:?$/);
                              if (lineHeaderMatch) {
                                return (
                                  <div
                                    key={lIdx}
                                    className="font-bold text-slate-900 dark:text-slate-100 text-sm sm:text-base pt-3 pb-1"
                                  >
                                    {lineHeaderMatch[1].trim()}
                                  </div>
                                );
                              }

                              return (
                                <p key={lIdx} className="leading-relaxed">
                                  {trimmedLine.replace(/^#+\s*/, "").replace(/\*\*(.*?)\*\*/g, "$1")}
                                </p>
                              );
                            })}
                          </div>
                        );
                      }

                      // Standard paragraph block
                      return (
                        <p key={bIdx} className="leading-relaxed">
                          {block.replace(/^#+\s*/, "").replace(/\*\*(.*?)\*\*/g, "$1")}
                        </p>
                      );
                    })}
                </div>
              ) : (
                <p className="text-sm text-slate-400 italic">
                  No description extracted. Visit apply URL for full listing details.
                </p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar Metadata & Source Audit */}
        <div className="space-y-6">
          {/* Compensation Card */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Compensation & Salary
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {job.salary_min || job.salary_max ? (
                <div>
                  <p className="text-xl font-bold text-emerald-700 dark:text-emerald-400">
                    {formatCurrency(job.salary_min, job.salary_currency)} - {formatCurrency(job.salary_max, job.salary_currency)}
                  </p>
                  <p className="text-xs text-slate-400 mt-0.5">Annual canonical range ({job.salary_currency || "USD"})</p>
                </div>
              ) : (
                <p className="text-xs text-slate-500 italic">
                  {job.salary_raw || "Salary not specified in job posting"}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Categorization & Organization Card */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Folders & Category
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div>
                <span className="text-slate-400 block mb-1">Assigned Folders:</span>
                <div className="flex flex-wrap gap-1.5">
                  {job.folders && job.folders.length > 0 ? (
                    job.folders.map((f) => (
                      <span
                        key={f.id}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300 border border-blue-200 dark:border-blue-800"
                      >
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: f.color }} />
                        {f.name}
                      </span>
                    ))
                  ) : (
                    <span className="text-slate-400 italic">No custom folders assigned</span>
                  )}
                </div>
              </div>

              <div>
                <span className="text-slate-400 block mb-1">Classification:</span>
                <span className="font-semibold text-slate-800 dark:text-slate-200">
                  {job.category ? job.category.name : "General"}
                  {job.subcategory ? ` -> ${job.subcategory.name}` : ""}
                </span>
              </div>
            </CardContent>
          </Card>

          {/* Ingestion & Source Audit */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Multi-Source Tracking & Deduplication
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div>
                <span className="text-slate-400 block mb-0.5">Deduplication Hash:</span>
                <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400 break-all">
                  {job.dedup_hash}
                </span>
              </div>

              <div>
                <span className="text-slate-400 block mb-0.5">Confidence Score:</span>
                <span className="font-semibold text-emerald-600">
                  {(job.confidence_score * 100).toFixed(0)}%
                </span>
              </div>

              <div>
                <span className="text-slate-400 block mb-1">Detected Across Sources ({job.job_sources?.length || 0}):</span>
                <div className="space-y-2">
                  {job.job_sources &&
                    job.job_sources.map((js) => (
                      <div key={js.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800 border text-[11px] space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold">Source #{js.source_id}</span>
                          <span className="text-slate-400">{formatDate(js.detected_at)}</span>
                        </div>
                        <a
                          href={js.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-blue-600 hover:underline truncate block"
                        >
                          {js.source_url}
                        </a>
                      </div>
                    ))}
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
