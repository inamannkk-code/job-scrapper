import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-tight transition-colors focus:outline-none focus:ring-1 focus:ring-ring select-none",
  {
    variants: {
      variant: {
        default:
          "border-neutral-200/80 bg-neutral-100 text-neutral-800 dark:border-neutral-800 dark:bg-neutral-900 dark:text-neutral-200",
        secondary:
          "border-transparent bg-neutral-100/90 text-neutral-700 dark:bg-neutral-800/90 dark:text-neutral-300",
        destructive:
          "border-red-500/20 bg-red-500/10 text-red-700 dark:text-red-400 dark:border-red-500/30",
        outline:
          "border-neutral-200 text-neutral-700 dark:border-neutral-800 dark:text-neutral-300",
        success:
          "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 dark:border-emerald-500/30",
        warning:
          "border-amber-500/20 bg-amber-500/10 text-amber-700 dark:text-amber-400 dark:border-amber-500/30",
        purple:
          "border-indigo-500/20 bg-indigo-500/10 text-indigo-700 dark:text-indigo-400 dark:border-indigo-500/30",
        info:
          "border-sky-500/20 bg-sky-500/10 text-sky-700 dark:text-sky-400 dark:border-sky-500/30",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {
  dot?: "emerald" | "amber" | "rose" | "neutral" | "sky";
}

function Badge({ className, variant, dot, children, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props}>
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full shrink-0",
            dot === "emerald" && "bg-emerald-500",
            dot === "amber" && "bg-amber-500",
            dot === "rose" && "bg-rose-500",
            dot === "neutral" && "bg-neutral-500 dark:bg-neutral-400",
            dot === "sky" && "bg-sky-500"
          )}
        />
      )}
      {children}
    </div>
  );
}

export { Badge, badgeVariants };
