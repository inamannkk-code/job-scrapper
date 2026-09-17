"use client";

import { Search, ShieldCheck, User, PanelLeft, Download, Puzzle } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { useSidebar } from "@/context/sidebar-context";
import { api } from "@/lib/api";

export function Header() {
  const { isCollapsed, toggleSidebar } = useSidebar();

  const handleDownload = async (e: React.MouseEvent) => {
    e.preventDefault();
    try {
      await api.downloadExtension();
    } catch (err) {
      console.error("Extension download failed:", err);
      window.open(api.getExtensionDownloadUrl(), "_blank");
    }
  };

  return (
    <header className="h-16 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md sticky top-0 z-30 px-6 flex items-center justify-between">
      <div className="flex items-center gap-3 w-96">
        {isCollapsed && (
          <button
            type="button"
            onClick={toggleSidebar}
            title="Expand Sidebar"
            className="p-2 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800 dark:hover:text-slate-200 transition-colors"
          >
            <PanelLeft className="h-5 w-5" />
          </button>
        )}
        <div className="relative w-full">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            placeholder="Search jobs, companies, locations..."
            className="pl-9 h-9 bg-slate-50 dark:bg-slate-800 border-none text-xs"
          />
        </div>
      </div>

      <div className="flex items-center gap-3 sm:gap-4">
        <button
          type="button"
          onClick={handleDownload}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-indigo-700 bg-indigo-50 hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-900/60 border border-indigo-200 dark:border-indigo-800 rounded-lg transition-colors shadow-xs group cursor-pointer"
          title="Download Chrome/Edge Extension to capture Cloudflare-protected sites"
        >
          <Puzzle className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400 group-hover:rotate-12 transition-transform" />
          <span className="hidden sm:inline">Download Extension</span>
          <Download className="h-3.5 w-3.5 opacity-70" />
        </button>

        <Badge variant="success" className="gap-1.5 py-1 px-2.5 hidden md:inline-flex">
          <ShieldCheck className="h-3.5 w-3.5" />
          <span>System Healthy</span>
        </Badge>
        <div className="h-8 w-px bg-slate-200 dark:bg-slate-800" />
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 flex items-center justify-center text-xs font-semibold border border-slate-200 dark:border-slate-700">
            <User className="h-4 w-4 text-slate-600 dark:text-slate-300" />
          </div>
          <div className="text-left hidden md:block">
            <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">Workspace Admin</p>
          </div>
        </div>
      </div>
    </header>
  );
}
