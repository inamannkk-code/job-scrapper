"use client";

import { Search, User, PanelLeft, Download, Puzzle, Command } from "lucide-react";
import { Input } from "@/components/ui/input";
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
    <header className="h-14 border-b border-neutral-200/80 dark:border-neutral-800/80 bg-white/70 dark:bg-neutral-950/70 backdrop-blur-md sticky top-0 z-30 px-5 flex items-center justify-between">
      <div className="flex items-center gap-2.5 w-80 sm:w-96">
        {isCollapsed && (
          <button
            type="button"
            onClick={toggleSidebar}
            title="Expand Sidebar"
            className="p-1.5 rounded-md text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 dark:hover:bg-neutral-800 dark:hover:text-neutral-100 transition-colors cursor-pointer"
          >
            <PanelLeft className="h-4 w-4" />
          </button>
        )}
        <div className="relative w-full">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-neutral-400" />
          <Input
            placeholder="Quick search jobs, companies, tags..."
            className="pl-8 pr-12 h-8 bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/60 dark:border-neutral-800 text-xs rounded-md placeholder:text-neutral-400 focus-visible:ring-1 focus-visible:ring-neutral-400"
          />
          <div className="absolute right-2 top-2 hidden sm:flex items-center gap-0.5 text-[10px] text-neutral-400 font-mono pointer-events-none border border-neutral-200 dark:border-neutral-800 rounded px-1 bg-white dark:bg-neutral-900">
            <Command className="h-2.5 w-2.5" />
            <span>K</span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        {/* Live operational status pulse */}
        <div className="hidden sm:flex items-center gap-1.5 text-[11px] font-medium text-neutral-600 dark:text-neutral-400 px-2 py-1 rounded-md border border-neutral-200/60 dark:border-neutral-800/60 bg-neutral-50/50 dark:bg-neutral-900/50">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
          </span>
          <span>Engine Active</span>
        </div>

        <button
          type="button"
          onClick={handleDownload}
          className="flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium text-neutral-800 bg-white hover:bg-neutral-50 dark:bg-neutral-900 dark:text-neutral-200 dark:hover:bg-neutral-800 border border-neutral-200/80 dark:border-neutral-800 rounded-md transition-all shadow-2xs group cursor-pointer active:scale-[0.98]"
          title="Download Chrome/Edge Extension to capture Cloudflare-protected sites"
        >
          <Puzzle className="h-3 w-3 text-neutral-600 dark:text-neutral-400 group-hover:rotate-12 transition-transform" />
          <span className="hidden sm:inline text-[11px]">Extension</span>
          <Download className="h-3 w-3 opacity-60" />
        </button>

        <div className="h-4 w-px bg-neutral-200 dark:bg-neutral-800" />

        <div className="flex items-center gap-2">
          <div className="h-7 w-7 rounded-full bg-neutral-100 dark:bg-neutral-800 text-neutral-700 dark:text-neutral-300 flex items-center justify-center text-xs font-semibold border border-neutral-200/80 dark:border-neutral-700">
            <User className="h-3.5 w-3.5 text-neutral-600 dark:text-neutral-300" />
          </div>
          <div className="text-left hidden md:block">
            <p className="text-xs font-medium text-neutral-900 dark:text-neutral-100">
              Admin
            </p>
          </div>
        </div>
      </div>
    </header>
  );
}
