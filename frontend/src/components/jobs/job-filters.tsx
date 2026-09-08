"use client";

import { useEffect, useState } from "react";
import { Filter, RotateCcw, Search, DollarSign, MapPin, Tag, Globe } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import { Category, Folder } from "@/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

interface SourceFilterItem {
  source_id: number;
  name: string;
  custom_name?: string | null;
  domain?: string | null;
  favicon_url?: string | null;
  job_count: number;
}

interface JobFiltersProps {
  filters: Record<string, any>;
  onFilterChange: (newFilters: Record<string, any>) => void;
  onReset: () => void;
}

const STATUS_TABS = [
  { label: "All Positions", value: "ALL" },
  { label: "● Inbox", value: "INBOX" },
  { label: "★ Shortlisted", value: "SHORTLISTED" },
  { label: "⏱ In Review", value: "IN_REVIEW" },
  { label: "✓ Applied", value: "APPLIED" },
  { label: "✕ Not Relevant", value: "NOT_RELEVANT" },
  { label: "🗑 Trash", value: "TRASH" },
];

export function JobFilters({ filters, onFilterChange, onReset }: JobFiltersProps) {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [sources, setSources] = useState<SourceFilterItem[]>([]);
  const [statusCounts, setStatusCounts] = useState<Record<string, number>>({});

  const refreshCounts = () => {
    api.getStatusCounts(filters).then(setStatusCounts).catch(() => {});
  };

  useEffect(() => {
    api.getFolders().then(setFolders).catch(() => {});
    api.getCategories().then(setCategories).catch(() => {});
    
    // Fetch distinct scraped sources with custom alias/name and job counts
    api
      .getFilterSources()
      .then((data) => {
        if (data && data.length > 0) {
          setSources(data);
        } else {
          api.getSources().then((sList) => {
            setSources(
              sList.map((s) => ({
                source_id: s.id,
                name: s.custom_name || s.name,
                custom_name: s.custom_name,
                job_count: s.total_jobs || 0,
                domain: (s as any).domain,
                favicon_url: (s as any).favicon_url,
              }))
            );
          }).catch(() => {});
        }
      })
      .catch(() => {
        api.getSources().then((sList) => {
          setSources(
            sList.map((s) => ({
              source_id: s.id,
              name: s.custom_name || s.name,
              custom_name: s.custom_name,
              job_count: s.total_jobs || 0,
              domain: (s as any).domain,
              favicon_url: (s as any).favicon_url,
            }))
          );
        }).catch(() => {});
      });
  }, []);

  useEffect(() => {
    refreshCounts();
  }, [filters.source_id, filters.folder_id, filters.category_id, filters.search, filters.remote_type]);

  const handleChange = (key: string, value: any) => {
    onFilterChange({
      ...filters,
      [key]: value === "ALL" || value === "" ? undefined : value,
      page: 1, // reset page on filter change
    });
  };

  const activeStatus = filters.status || "ALL";

  return (
    <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
      {/* Status Tab Switcher */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 dark:border-slate-800 pb-3">
        {STATUS_TABS.map((tab) => {
          const isActive =
            activeStatus === tab.value ||
            (activeStatus === "FAVORITE" && tab.value === "SHORTLISTED") ||
            (activeStatus === "UNVIEWED" && tab.value === "INBOX") ||
            (activeStatus === "VIEWED" && tab.value === "IN_REVIEW");
          const count = statusCounts[tab.value];
          return (
            <button
              key={tab.value}
              type="button"
              onClick={() => handleChange("status", tab.value)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 ${
                isActive
                  ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900 shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              <span>{tab.label}</span>
              {count !== undefined && (
                <span
                  className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                    isActive
                      ? "bg-slate-700 text-slate-100 dark:bg-slate-200 dark:text-slate-800"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Main Filter Controls */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {/* Search Input */}
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            placeholder="Search title, company, skills..."
            value={filters.search || ""}
            onChange={(e) => handleChange("search", e.target.value)}
            className="pl-9 h-9 text-xs"
          />
        </div>

        {/* Scraped Portal Filter */}
        <div>
          <div className="relative">
            <select
              value={filters.source_id || "ALL"}
              onChange={(e) =>
                handleChange("source_id", e.target.value === "ALL" ? "ALL" : Number(e.target.value))
              }
              className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium text-slate-700 dark:text-slate-300 truncate"
            >
              <option value="ALL">All Scraped Sources / Portals</option>
              {sources.map((s) => (
                <option key={s.source_id} value={s.source_id}>
                  {s.custom_name || s.name} ({s.job_count})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Category Filter */}
        <div>
          <select
            value={filters.category_id || "ALL"}
            onChange={(e) => handleChange("category_id", e.target.value)}
            className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium text-slate-700 dark:text-slate-300"
          >
            <option value="ALL">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        {/* Remote Type Filter */}
        <div>
          <select
            value={filters.remote_type || "ALL"}
            onChange={(e) => handleChange("remote_type", e.target.value)}
            className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium text-slate-700 dark:text-slate-300"
          >
            <option value="ALL">All Arrangements</option>
            <option value="REMOTE">Remote</option>
            <option value="HYBRID">Hybrid</option>
            <option value="ONSITE">Onsite</option>
          </select>
        </div>

        {/* Minimum Salary Input */}
        <div className="relative">
          <DollarSign className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <Input
            type="number"
            placeholder="Min Salary ($)"
            value={filters.min_salary || ""}
            onChange={(e) => handleChange("min_salary", e.target.value)}
            className="pl-7 h-9 text-xs"
          />
        </div>
      </div>

      {/* Secondary Row: Folders and Reset */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs">
        <div className="flex items-center gap-2">
          <span className="text-slate-500 font-medium">Filter by Folder:</span>
          <select
            value={filters.folder_id || "ALL"}
            onChange={(e) => handleChange("folder_id", e.target.value)}
            className="h-8 px-2.5 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md font-medium"
          >
            <option value="ALL">All Folders</option>
            {folders.map((f) => (
              <option key={f.id} value={f.id}>
                📁 {f.name} ({f.job_count || 0})
              </option>
            ))}
          </select>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={onReset}
          className="h-8 text-xs gap-1.5 text-slate-500 hover:text-slate-900 dark:hover:text-white"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset All Filters
        </Button>
      </div>
    </div>
  );
}
