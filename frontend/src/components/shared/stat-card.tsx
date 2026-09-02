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
  iconColor = "text-blue-600",
  iconBg = "bg-blue-50 dark:bg-blue-950/50",
}: StatCardProps) {
  return (
    <Card className={cn("overflow-hidden border border-slate-200/80 dark:border-slate-800 shadow-sm", className)}>
      <CardContent className="p-6">
        <div className="flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">{title}</p>
            <p className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">{value}</p>
          </div>
          <div className={cn("h-12 w-12 rounded-xl flex items-center justify-center shadow-inner", iconBg)}>
            <Icon className={cn("h-6 w-6", iconColor)} />
          </div>
        </div>

        {(description || trend) && (
          <div className="mt-4 flex items-center gap-2 text-xs">
            {trend && (
              <span
                className={cn(
                  "font-semibold px-1.5 py-0.5 rounded",
                  trendPositive
                    ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400"
                    : "bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-400"
                )}
              >
                {trend}
              </span>
            )}
            {description && <span className="text-slate-500">{description}</span>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
