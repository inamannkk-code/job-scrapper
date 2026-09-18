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
          <div className="h-7 w-7 shrink-0 rounded-lg bg-gradient-to-tr from-indigo-600 via-indigo-500 to-sky-400 p-[1px] shadow-sm transition-transform group-hover:scale-105">
            <div className="h-full w-full bg-neutral-950 rounded-[7px] flex items-center justify-center">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
                className="h-4 w-4 text-indigo-400"
              >
                <path
                  d="M20 7H4C2.89543 7 2 7.89543 2 9V19C2 20.1046 2.89543 21 4 21H20C21.1046 21 22 20.1046 22 19V9C22 7.89543 21.1046 7 20 7Z"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M16 7V5C16 3.89543 15.1046 3 14 3H10C8.89543 3 8 3.89543 8 5V7"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M12 12V16M12 12L9.5 9.5M12 12L14.5 9.5"
                  stroke="url(#sparkle_grad)"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <defs>
                  <linearGradient id="sparkle_grad" x1="9.5" y1="9.5" x2="14.5" y2="16" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#38BDF8" />
                    <stop offset="1" stopColor="#818CF8" />
                  </linearGradient>
                </defs>
              </svg>
            </div>
          </div>
          {!isCollapsed && (
            <div className="flex items-center gap-1.5 truncate">
              <span className="font-semibold text-neutral-900 dark:text-white text-xs tracking-tight">
                JobScraper
              </span>
              <span className="text-[9px] font-mono font-semibold px-1.5 py-0.5 rounded border border-indigo-200/60 bg-indigo-50/80 text-indigo-700 dark:border-indigo-900/60 dark:bg-indigo-950/60 dark:text-indigo-300">
                PRO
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
