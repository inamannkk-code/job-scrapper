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
  Layers,
  FolderTree,
  Tag as TagIcon,
  ShieldCheck,
  CheckCircle2,
  Copy,
  Check,
  FileText,
  ListChecks,
  Award,
  Gift,
  Globe,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { Job } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";

interface ParsedSection {
  title: string;
  items: Array<{
    type: "paragraph" | "bullet";
    content: string;
  }>;
}

function renderFormattedText(text: string) {
  if (!text) return null;
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-slate-900 dark:text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function getSectionMeta(title: string) {
  const t = (title || "").toLowerCase();
  if (t.includes("responsibilit") || t.includes("what you") || t.includes("duties") || t.includes("tasks")) {
    return {
      icon: ListChecks,
      badgeColor: "border-neutral-200/80 bg-neutral-100/80 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-800/80 dark:text-neutral-200",
      bulletColor: "bg-neutral-600 dark:bg-neutral-400",
    };
  }
  if (t.includes("qualification") || t.includes("requirement") || t.includes("skill") || t.includes("who you are")) {
    return {
      icon: Award,
      badgeColor: "border-neutral-200/80 bg-neutral-100/80 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-800/80 dark:text-neutral-200",
      bulletColor: "bg-neutral-600 dark:bg-neutral-400",
    };
  }
  if (t.includes("benefit") || t.includes("compensation") || t.includes("perk") || t.includes("offer") || t.includes("salary")) {
    return {
      icon: Gift,
      badgeColor: "border-neutral-200/80 bg-neutral-100/80 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-800/80 dark:text-neutral-200",
      bulletColor: "bg-neutral-600 dark:bg-neutral-400",
    };
  }
  if (t.includes("detail") || t.includes("schedule") || t.includes("hour") || t.includes("condition") || t.includes("location")) {
    return {
      icon: Calendar,
      badgeColor: "border-neutral-200/80 bg-neutral-100/80 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-800/80 dark:text-neutral-200",
      bulletColor: "bg-neutral-600 dark:bg-neutral-400",
    };
  }
  return {
    icon: Building2,
    badgeColor: "border-neutral-200/80 bg-neutral-100/80 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-800/80 dark:text-neutral-200",
    bulletColor: "bg-neutral-600 dark:bg-neutral-400",
  };
}

function parseJobSections(markdown: string): ParsedSection[] {
  if (!markdown) return [];

  const lines = markdown.split("\n");
  const sections: ParsedSection[] = [];
  let currentSection: ParsedSection = {
    title: "",
    items: [],
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();
    if (!trimmed) continue;

    // Check if line is a section header: **Heading** or ### Heading
    const headerMatch = trimmed.match(/^(?:#{1,6}\s*|\*\*)([^\n*#]+)(?:\*\*|#*)?:?$/);
    const isBulletLine = /^[•\*\-]\s+/.test(trimmed) || /^\d+\.\s+/.test(trimmed);

    if (headerMatch && !isBulletLine) {
      if (currentSection.items.length > 0 || currentSection.title) {
        sections.push(currentSection);
      }
      currentSection = {
        title: headerMatch[1].trim(),
        items: [],
      };
      continue;
    }

    // Check if line is a bullet item
    const bulletMatch = trimmed.match(/^([•\*\-]|\d+\.)\s+(.+)$/);
    if (bulletMatch) {
      currentSection.items.push({
        type: "bullet",
        content: bulletMatch[2].trim(),
      });
      continue;
    }

    // Standard paragraph
    currentSection.items.push({
      type: "paragraph",
      content: trimmed,
    });
  }

  if (currentSection.items.length > 0 || currentSection.title) {
    sections.push(currentSection);
  }

  return sections;
}

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [enriching, setEnriching] = useState(false);
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState<"formatted" | "raw">("formatted");
  const [enrichSuccess, setEnrichSuccess] = useState(false);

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
    setEnrichSuccess(false);
    try {
      const enriched = await api.enrichJob(job.id);
      setJob(enriched);
      setEnrichSuccess(true);
      setTimeout(() => setEnrichSuccess(false), 5000);
    } catch (err: any) {
      alert(`AI enrichment failed: ${err.message}`);
    } finally {
      setEnriching(false);
    }
  };

  const handleCopyDescription = () => {
    if (!job?.description_markdown) return;
    navigator.clipboard.writeText(job.description_markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-5 max-w-6xl mx-auto">
      {/* Back Button & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-2 border-b border-neutral-200/80 dark:border-neutral-800/80">
        <Link href="/jobs">
          <Button variant="ghost" size="sm" className="gap-1.5 text-xs text-neutral-600 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-100">
            <ArrowLeft className="h-3.5 w-3.5" /> <span>Back to Repository</span>
          </Button>
        </Link>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={handleEnrich}
            disabled={enriching}
            className="gap-1.5 text-xs"
          >
            <FileText className={`h-3.5 w-3.5 ${enriching ? "animate-spin" : ""}`} />
            <span>{enriching ? "Structuring Description..." : "Format Description"}</span>
          </Button>

          <Button
            variant="ghost"
            size="sm"
            onClick={handleToggleFavorite}
            className="gap-1.5 text-xs text-neutral-700 dark:text-neutral-300"
          >
            <Star
              className={`h-3.5 w-3.5 ${
                job.status === "FAVORITE" ? "fill-amber-400 text-amber-400" : "text-neutral-400"
              }`}
            />
            <span>{job.status === "FAVORITE" ? "Saved" : "Save"}</span>
          </Button>

          <a href={job.apply_url?.startsWith("http") ? job.apply_url : `https://${job.apply_url}`} target="_blank" rel="noreferrer">
            <Button size="sm" className="gap-1.5 text-xs">
              <span>Apply Externally</span>
              <ExternalLink className="h-3 w-3" />
            </Button>
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Main Content Area */}
        <div className="lg:col-span-2 space-y-5">
          <Card className="rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 shadow-xs">
            <CardHeader className="space-y-2.5 p-5 pb-4 border-b border-neutral-100 dark:border-neutral-850">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h1 className="text-xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-100">
                    {job.title}
                  </h1>
                  <p className="text-sm font-medium text-neutral-600 dark:text-neutral-400 mt-1 flex items-center gap-1.5">
                    <Building2 className="h-3.5 w-3.5 text-neutral-400" />
                    {job.company}
                  </p>
                </div>
                {job.is_ai_enriched && (
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded border border-neutral-200 dark:border-neutral-800 bg-neutral-50 dark:bg-neutral-900 text-neutral-600 dark:text-neutral-400 shrink-0">
                    STRUCTURED
                  </span>
                )}
              </div>

              {/* Badges Row */}
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <Badge variant="outline" className="gap-1 text-[11px]">
                  <MapPin className="h-3 w-3 opacity-60" /> {job.location || "Remote"}
                </Badge>
                <Badge variant="secondary" className="text-[11px] font-mono">
                  {job.remote_type.toLowerCase()}
                </Badge>
                <Badge variant="outline" className="text-[11px]">
                  {job.experience_level.toLowerCase()}
                </Badge>
                <Badge variant="outline" className="text-[11px]">
                  {(job.employment_type || "FULL_TIME").replace("_", " ").toLowerCase()}
                </Badge>
                {(job.source_name || job.source_name_cached) && (
                  <Badge variant="outline" className="gap-1 text-[11px]">
                    <Globe className="h-3 w-3 opacity-60" /> {job.source_name || job.source_name_cached}
                  </Badge>
                )}
              </div>
            </CardHeader>

            <CardContent className="p-5 pt-4 space-y-4">
              {/* Header toolbar with status badge, view toggle, copy button, and enrich button */}
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-neutral-100 dark:border-neutral-850">
                <div className="flex items-center gap-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                    Job Specifications
                  </h3>
                  {job.is_ai_enriched ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.2 rounded text-[10px] font-mono text-emerald-700 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/20">
                      Standardized Sections
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.2 rounded text-[10px] font-mono text-neutral-500 bg-neutral-100 dark:bg-neutral-800 border border-neutral-200 dark:border-neutral-700">
                      Raw Ingestion
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-1.5">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setViewMode(viewMode === "formatted" ? "raw" : "formatted")}
                    className="h-7 text-xs text-neutral-600 dark:text-neutral-400"
                  >
                    <FileText className="h-3 w-3" />
                    <span>{viewMode === "formatted" ? "Raw Text" : "Standard Reader"}</span>
                  </Button>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={handleCopyDescription}
                    className="h-7 text-xs"
                  >
                    {copied ? (
                      <>
                        <Check className="h-3 w-3 text-emerald-600" />
                        <span className="text-emerald-600 font-medium">Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3 text-neutral-500" />
                        <span>Copy</span>
                      </>
                    )}
                  </Button>

                  <Button
                    size="sm"
                    onClick={handleEnrich}
                    disabled={enriching}
                    className="h-7 text-xs gap-1"
                  >
                    <FileText className={`h-3 w-3 ${enriching ? "animate-spin" : ""}`} />
                    <span>{enriching ? "Structuring..." : "Format Now"}</span>
                  </Button>
                </div>
              </div>

              {/* Enrichment Success Toast */}
              {enrichSuccess && (
                <div className="p-2.5 bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/60 rounded-md text-xs text-emerald-800 dark:text-emerald-300 flex items-center justify-between gap-2 animate-in fade-in">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                    <span className="font-medium">
                      Description successfully polished and restructured into standardized sections.
                    </span>
                  </div>
                  <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-mono">Updated</span>
                </div>
              )}

              {/* Notice if not yet formatted */}
              {!job.is_ai_enriched && (
                <div className="p-2.5 bg-neutral-50 dark:bg-neutral-900/50 border border-neutral-200/80 dark:border-neutral-800 rounded-md text-xs text-neutral-700 dark:text-neutral-300 flex items-center justify-between gap-3">
                  <span className="text-[11px] text-neutral-600 dark:text-neutral-400">
                    This position contains raw ingested text. Click <strong>Format Now</strong> to organize into structured sections with clean bullet points.
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleEnrich}
                    disabled={enriching}
                    className="h-6 px-2 text-[11px] shrink-0"
                  >
                    {enriching ? "Structuring..." : "Format"}
                  </Button>
                </div>
              )}

              {/* Description Body */}
              {job.description_markdown ? (
                viewMode === "raw" ? (
                  <pre className="p-4 bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 rounded-xl font-mono text-xs text-slate-700 dark:text-slate-300 whitespace-pre-wrap leading-relaxed overflow-x-auto">
                    {job.description_markdown}
                  </pre>
                ) : (
                  <div className="space-y-4">
                    {parseJobSections(job.description_markdown).map((section, sIdx) => {
                      const meta = getSectionMeta(section.title);
                      const IconComp = meta.icon;

                      return (
                        <div
                          key={sIdx}
                          className="rounded-xl border border-slate-200/80 dark:border-slate-800/80 bg-slate-50/50 dark:bg-slate-900/40 p-4 sm:p-5 shadow-sm space-y-3 transition-colors hover:border-slate-300 dark:hover:border-slate-700"
                        >
                          {section.title && (
                            <div className="flex items-center gap-2.5 pb-2.5 border-b border-slate-200/70 dark:border-slate-800">
                              <span className={`inline-flex p-1.5 rounded-lg border ${meta.badgeColor}`}>
                                <IconComp className="h-4 w-4" />
                              </span>
                              <h4 className="text-sm sm:text-base font-bold text-slate-900 dark:text-slate-100 tracking-tight">
                                {section.title}
                              </h4>
                            </div>
                          )}

                          <div className="space-y-2 text-sm sm:text-[14px] leading-relaxed text-slate-700 dark:text-slate-300">
                            {section.items.map((item, iIdx) => {
                              if (item.type === "bullet") {
                                return (
                                  <div key={iIdx} className="flex items-start gap-3 pl-1 group/bullet">
                                    <span
                                      className={`h-2 w-2 rounded-full ${meta.bulletColor} mt-2 flex-shrink-0 group-hover/bullet:scale-125 transition-transform`}
                                    />
                                    <div className="flex-1 leading-relaxed">
                                      {renderFormattedText(item.content)}
                                    </div>
                                  </div>
                                );
                              }
                              return (
                                <p key={iIdx} className="leading-relaxed">
                                  {renderFormattedText(item.content)}
                                </p>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )
              ) : (
                <div className="p-8 text-center rounded-xl border border-dashed border-slate-200 dark:border-slate-800 space-y-3">
                  <p className="text-sm text-slate-400 italic">
                    No description extracted yet. Click "AI Enrich" or visit apply URL for full listing details.
                  </p>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleEnrich}
                    disabled={enriching}
                    className="gap-2 text-xs"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    {enriching ? "Structuring Description..." : "Format Description"}
                  </Button>
                </div>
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
