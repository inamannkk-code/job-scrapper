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
  Terminal,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSidebar } from "@/context/sidebar-context";

const coreNav = [
  { name: "Overview", href: "/", icon: BarChart3 },
  { name: "Scrape Studio", href: "/scrape-new", icon: PlusCircle },
  { name: "Jobs Repository", href: "/jobs", icon: Briefcase },
  { name: "Sources & Scrapers", href: "/sources", icon: Globe },
];

const workspaceNav = [
  { name: "Folders", href: "/folders", icon: FolderTree },
  { name: "Taxonomy", href: "/categories", icon: Layers },
  { name: "Runs History", href: "/history", icon: History },
  { name: "Data Exports", href: "/exports", icon: FileSpreadsheet },
  { name: "Settings", href: "/settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const { isCollapsed, toggleSidebar } = useSidebar();

  const renderNavGroup = (items: typeof coreNav) => {
    return items.map((item) => {
      const isActive =
        pathname === item.href ||
        (item.href !== "/" && pathname.startsWith(item.href));
      const Icon = item.icon;
      return (
        <Link
          key={item.name}
          href={item.href}
          title={isCollapsed ? item.name : undefined}
          className={cn(
            "flex items-center rounded-md text-xs font-medium transition-all group relative select-none",
            isCollapsed ? "justify-center h-9 w-full" : "gap-2.5 px-2.5 py-1.5",
            isActive
              ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-900 shadow-xs"
              : "text-neutral-600 hover:text-neutral-900 hover:bg-neutral-100/80 dark:text-neutral-400 dark:hover:text-neutral-100 dark:hover:bg-neutral-800/70"
          )}
        >
          <Icon
            className={cn(
              "h-3.5 w-3.5 shrink-0 transition-transform",
              isActive
                ? "text-white dark:text-neutral-900"
                : "text-neutral-500 group-hover:text-neutral-900 dark:group-hover:text-neutral-200"
            )}
          />
          {!isCollapsed && <span className="truncate">{item.name}</span>}

          {/* Floating Tooltip in Collapsed Mode */}
          {isCollapsed && (
            <span className="absolute left-full ml-2.5 px-2 py-1 bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-900 text-[11px] rounded shadow-md whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50">
              {item.name}
            </span>
          )}
        </Link>
      );
    });
  };

  return (
    <aside
      className={cn(
        "border-r border-neutral-200/80 bg-white dark:border-neutral-800/80 dark:bg-neutral-950 flex flex-col shrink-0 h-screen sticky top-0 transition-all duration-250 ease-in-out z-20",
        isCollapsed ? "w-14" : "w-56"
      )}
    >
      {/* Brand Header */}
      <div
        className={cn(
          "h-14 flex items-center border-b border-neutral-200/80 dark:border-neutral-800/80 transition-all",
          isCollapsed ? "justify-center px-1" : "justify-between px-4"
        )}
      >
        <Link href="/" className="flex items-center gap-2.5 overflow-hidden group">
          <div className="h-8 w-8 shrink-0 rounded-lg bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 p-1 flex items-center justify-center shadow-xs transition-transform group-hover:scale-105">
            <img
              src="/zillion_logo.png"
              alt="Zillion Solutions"
              className="h-full w-full object-contain"
            />
          </div>
          {!isCollapsed && (
            <div className="flex flex-col truncate">
              <div className="flex items-center gap-1.5">
                <span className="font-bold text-neutral-900 dark:text-white text-sm tracking-tight leading-none">
                  ZILLION
                </span>
                <span className="text-[9px] font-mono font-bold px-1.5 py-0.5 rounded border border-indigo-200/80 bg-indigo-50 text-indigo-700 dark:border-indigo-900/80 dark:bg-indigo-950/80 dark:text-indigo-300">
                  PRO
                </span>
              </div>
              <span className="text-[10px] text-indigo-600 dark:text-indigo-400 font-medium tracking-wide">
                Job Scraper
              </span>
            </div>
          )}
        </Link>

        {!isCollapsed && (
          <button
            type="button"
            onClick={toggleSidebar}
            title="Collapse Sidebar"
            className="p-1 rounded-md text-neutral-400 hover:text-neutral-700 hover:bg-neutral-100 dark:hover:bg-neutral-800 dark:hover:text-neutral-200 transition-colors cursor-pointer"
          >
            <PanelLeftClose className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {/* Nav groups */}
      <div
        className={cn(
          "flex-1 py-3 space-y-4 overflow-y-auto",
          isCollapsed ? "px-1.5" : "px-2.5"
        )}
      >
        <div>
          {!isCollapsed && (
            <div className="px-2.5 pb-1 text-[10px] font-medium tracking-wider text-neutral-400 uppercase">
              Platform
            </div>
          )}
          <div className="space-y-0.5">{renderNavGroup(coreNav)}</div>
        </div>

        <div>
          {!isCollapsed && (
            <div className="px-2.5 pb-1 text-[10px] font-medium tracking-wider text-neutral-400 uppercase">
              Workspace
            </div>
          )}
          <div className="space-y-0.5">{renderNavGroup(workspaceNav)}</div>
        </div>
      </div>

      {/* Bottom Collapsed Toggle Button */}
      {isCollapsed && (
        <div className="p-1.5 border-t border-neutral-200/80 dark:border-neutral-800 flex justify-center">
          <button
            type="button"
            onClick={toggleSidebar}
            title="Expand Sidebar"
            className="p-1.5 rounded text-neutral-400 hover:text-neutral-700 hover:bg-neutral-100 dark:hover:bg-neutral-800 dark:hover:text-neutral-200 transition-colors cursor-pointer"
          >
            <PanelLeft className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </aside>
  );
}
