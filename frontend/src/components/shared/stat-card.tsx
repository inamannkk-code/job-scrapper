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
        "rounded-lg border border-neutral-200/80 dark:border-neutral-800/80 bg-white dark:bg-neutral-900/60 shadow-xs hover:border-neutral-300 dark:hover:border-neutral-700 transition-colors",
        className
      )}
    >
      <CardContent className="p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="text-[11px] font-medium text-neutral-500 dark:text-neutral-400 tracking-tight">
            {title}
          </span>
          <Icon className="h-3.5 w-3.5 text-neutral-400 dark:text-neutral-500" />
        </div>

        <div className="flex items-baseline justify-between">
          <p className="text-2xl font-semibold tracking-tight tabular-nums text-neutral-900 dark:text-neutral-100">
            {value}
          </p>
          {trend && (
            <span
              className={cn(
                "text-[10px] font-mono px-1.5 py-0.5 rounded border",
                trendPositive
                  ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                  : "border-red-500/20 bg-red-500/10 text-red-700 dark:text-red-400"
              )}
            >
              {trend}
            </span>
          )}
        </div>

        {description && (
          <p className="mt-1.5 text-[11px] text-neutral-500 dark:text-neutral-400 truncate">
            {description}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
