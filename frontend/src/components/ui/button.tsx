import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 select-none cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-neutral-900 text-white shadow-xs hover:bg-neutral-800 dark:bg-neutral-100 dark:text-neutral-900 dark:hover:bg-neutral-200 active:scale-[0.98]",
        destructive:
          "bg-red-500/10 text-red-600 border border-red-200/80 hover:bg-red-500/20 dark:border-red-900/40 dark:text-red-400 active:scale-[0.98]",
        outline:
          "border border-neutral-200/80 bg-white/70 backdrop-blur-xs text-neutral-800 shadow-2xs hover:bg-neutral-100/80 hover:text-neutral-900 dark:border-neutral-800 dark:bg-neutral-900/70 dark:text-neutral-200 dark:hover:bg-neutral-800 active:scale-[0.98]",
        secondary:
          "bg-neutral-100 text-neutral-900 shadow-2xs hover:bg-neutral-200/70 dark:bg-neutral-800 dark:text-neutral-100 dark:hover:bg-neutral-700/70 active:scale-[0.98]",
        ghost:
          "hover:bg-neutral-100 hover:text-neutral-900 dark:hover:bg-neutral-800 dark:hover:text-neutral-100 transition-colors",
        link: "text-neutral-900 underline-offset-4 hover:underline dark:text-neutral-100",
        success:
          "bg-emerald-600 text-white shadow-xs hover:bg-emerald-700 active:scale-[0.98]",
      },
      size: {
        default: "h-8.5 px-3.5 py-1.5 text-xs font-medium",
        sm: "h-7.5 rounded-md px-2.5 text-[11px] font-medium",
        lg: "h-9.5 rounded-md px-5 text-sm font-medium",
        icon: "h-8 w-8",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";

export { Button, buttonVariants };
