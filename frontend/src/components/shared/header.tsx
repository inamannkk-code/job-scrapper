"use client";

import { Bell, Search, ShieldCheck } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

export function Header() {
  return (
    <header className="h-16 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md sticky top-0 z-30 px-6 flex items-center justify-between">
      <div className="flex items-center gap-4 w-96">
        <div className="relative w-full">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            placeholder="Quick search across jobs, companies, locations..."
            className="pl-9 h-9 bg-slate-50 dark:bg-slate-800 border-none text-xs"
          />
        </div>
      </div>

      <div className="flex items-center gap-4">
        <Badge variant="success" className="gap-1.5 py-1 px-2.5">
          <ShieldCheck className="h-3.5 w-3.5" />
          <span>System Healthy</span>
        </Badge>
        <div className="h-8 w-px bg-slate-200 dark:bg-slate-800" />
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-full bg-slate-800 text-white flex items-center justify-center text-xs font-bold ring-2 ring-blue-500/30">
            PA
          </div>
          <div className="text-left hidden md:block">
            <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">Principal Architect</p>
            <p className="text-[10px] text-slate-500">Autonomous Pipeline</p>
          </div>
        </div>
      </div>
    </header>
  );
}
