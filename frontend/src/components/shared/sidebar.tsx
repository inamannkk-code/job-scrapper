"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Briefcase,
  Layers,
  FolderTree,
  Globe,
  History,
  FileSpreadsheet,
  PlusCircle,
  BarChart3,
  Settings,
  PanelLeftClose,
  PanelLeft,
  Puzzle,
  Download,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSidebar } from "@/context/sidebar-context";
import { api } from "@/lib/api";

const navigation = [
  { name: "Dashboard", href: "/", icon: BarChart3 },
  { name: "Scrape New Source", href: "/scrape-new", icon: PlusCircle },
  { name: "Jobs Database", href: "/jobs", icon: Briefcase },
  { name: "Sources & Scrapers", href: "/sources", icon: Globe },
  { name: "Folders", href: "/folders", icon: FolderTree },
  { name: "Categories", href: "/categories", icon: Layers },
  { name: "Execution History", href: "/history", icon: History },
  { name: "Exports Center", href: "/exports", icon: FileSpreadsheet },
  { name: "Settings", href: "/settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const { isCollapsed, toggleSidebar } = useSidebar();

  return (
    <aside
      className={cn(
        "border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 flex flex-col shrink-0 h-screen sticky top-0 transition-all duration-300 ease-in-out z-20",
        isCollapsed ? "w-16" : "w-64"
      )}
    >
      {/* Brand Header */}
      <div
        className={cn(
          "h-16 flex items-center border-b border-slate-200 dark:border-slate-800 transition-all",
          isCollapsed ? "justify-center px-2" : "justify-between px-5"
        )}
      >
        <Link href="/" className="flex items-center gap-3 overflow-hidden">
          <div className="h-9 w-9 shrink-0 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
            <Briefcase className="h-5 w-5" />
          </div>
          {!isCollapsed && (
            <span className="font-bold text-slate-900 dark:text-white text-base tracking-tight truncate">
              Universal Scraper
            </span>
          )}
        </Link>

        {!isCollapsed && (
          <button
            type="button"
            onClick={toggleSidebar}
            title="Collapse Sidebar"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 dark:hover:text-slate-300 transition-colors"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Nav links */}
      <div className={cn("flex-1 py-4 space-y-1 overflow-y-auto", isCollapsed ? "px-2" : "px-3")}>
        {!isCollapsed && (
          <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Main Navigation
          </div>
        )}
        {navigation.map((item) => {
          const isActive = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
          const Icon = item.icon;
          return (
            <Link
              key={item.name}
              href={item.href}
              title={isCollapsed ? item.name : undefined}
              className={cn(
                "flex items-center rounded-lg text-sm font-medium transition-all group relative",
                isCollapsed
                  ? "justify-center h-10 w-full"
                  : "gap-3 px-3 py-2",
                isActive
                  ? "bg-blue-600 text-white shadow-sm shadow-blue-500/30"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0 transition-transform",
                  isActive ? "text-white" : "text-slate-500 group-hover:text-slate-900 dark:group-hover:text-slate-200"
                )}
              />
              {!isCollapsed && <span className="truncate">{item.name}</span>}

              {/* Floating Tooltip in Collapsed Mode */}
              {isCollapsed && (
                <span className="absolute left-full ml-3 px-2 py-1 bg-slate-900 text-white text-xs rounded shadow-lg whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50">
                  {item.name}
                </span>
              )}
            </Link>
          );
        })}
      </div>

      {/* Browser Extension Download Card */}
      {!isCollapsed ? (
        <div className="p-3 m-3 bg-gradient-to-br from-indigo-50/90 to-slate-50 dark:from-indigo-950/40 dark:to-slate-800/40 border border-indigo-100 dark:border-indigo-900/40 rounded-xl shadow-xs">
          <div className="flex items-center gap-2 mb-1.5">
            <div className="p-1 rounded-md bg-indigo-600 text-white shadow-xs">
              <Puzzle className="h-3.5 w-3.5" />
            </div>
            <span className="text-xs font-bold text-slate-800 dark:text-slate-200">Chrome Extension</span>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mb-2.5 leading-snug">
            Capture Cloudflare-protected sites directly from your browser.
          </p>
          <button
            type="button"
            onClick={async (e) => {
              e.preventDefault();
              try {
                await api.downloadExtension();
              } catch (err) {
                console.error("Extension download failed:", err);
                window.open(api.getExtensionDownloadUrl(), "_blank");
              }
            }}
            className="flex items-center justify-center gap-1.5 w-full py-1.5 px-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold rounded-lg shadow-sm shadow-indigo-500/20 transition-all group cursor-pointer"
          >
            <Download className="h-3.5 w-3.5 group-hover:translate-y-0.5 transition-transform" />
            <span>Download ZIP</span>
          </button>
        </div>
      ) : (
        <div className="p-2 border-t border-slate-200 dark:border-slate-800 flex justify-center">
          <button
            type="button"
            onClick={async (e) => {
              e.preventDefault();
              try {
                await api.downloadExtension();
              } catch (err) {
                console.error("Extension download failed:", err);
                window.open(api.getExtensionDownloadUrl(), "_blank");
              }
            }}
            title="Download Chrome Extension ZIP"
            className="p-2 rounded-lg text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-950/50 transition-colors cursor-pointer"
          >
            <Puzzle className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Bottom Collapsed Toggle Button */}
      {isCollapsed && (
        <div className="p-2 border-t border-slate-200 dark:border-slate-800 flex justify-center">
          <button
            type="button"
            onClick={toggleSidebar}
            title="Expand Sidebar"
            className="p-2 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 dark:hover:text-slate-300 transition-colors"
          >
            <PanelLeft className="h-4 w-4" />
          </button>
        </div>
      )}
    </aside>
  );
}
