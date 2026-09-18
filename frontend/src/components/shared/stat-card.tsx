import { LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface StatCardProps {
  title: string;
  value: string | number;
  description?: string;
  icon: LucideIcon;
  trend?: string;
  trendPositive?: boolean;
  className?: string;
  iconColor?: string;
  iconBg?: string;
}

export function StatCard({
  title,
  value,
  description,
  icon: Icon,
  trend,
  trendPositive = true,
  className,
}: StatCardProps) {
  return (
    <Card
      className={cn(
        "rounded-xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-slate-900/80 shadow-xs hover:shadow-md hover:border-indigo-300 dark:hover:border-indigo-800 transition-all duration-200 group",
        className
      )}
    >
      <CardContent className="p-4 sm:p-5">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 tracking-wide uppercase">
            {title}
          </span>
          <div className="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-100 dark:border-indigo-900/60 text-indigo-600 dark:text-indigo-400 transition-transform group-hover:scale-110">
            <Icon className="h-4 w-4" />
          </div>
        </div>

        <div className="flex items-baseline justify-between mt-1">
          <p className="text-3xl font-bold tracking-tight tabular-nums text-slate-900 dark:text-slate-100">
            {value}
          </p>
          {trend && (
            <span
              className={cn(
                "text-xs font-mono font-medium px-2 py-0.5 rounded-full border",
                trendPositive
                  ? "border-emerald-500/20 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400"
                  : "border-red-500/20 bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-400"
              )}
            >
              {trend}
            </span>
          )}
        </div>

        {description && (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400 truncate font-medium">
            {description}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
