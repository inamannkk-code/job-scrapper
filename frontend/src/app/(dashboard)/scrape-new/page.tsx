"use client";

import { URLAnalyzer } from "@/components/scraper/url-analyzer";

export default function ScrapeNewPage() {
  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Analyze & Scrape New Source
        </h2>
        <p className="text-sm text-slate-500 mt-1">
          Inspect any career portal, verify ATS detection and extracted schema in real-time, then add it to your automated pipeline.
        </p>
      </div>

      <URLAnalyzer />
    </div>
  );
}
