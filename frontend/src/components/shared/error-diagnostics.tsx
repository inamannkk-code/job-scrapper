"use client";

import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Copy,
  Database,
  ExternalLink,
  HelpCircle,
  Lock,
  RefreshCw,
  ShieldAlert,
  WifiOff,
  X,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DiagnosticReport } from "@/lib/diagnostics";

interface ErrorDiagnosticsProps {
  diagnostic: DiagnosticReport;
  onDismiss?: () => void;
  className?: string;
  compact?: boolean;
}

export function ErrorDiagnosticsCard({
  diagnostic,
  onDismiss,
  className = "",
  compact = false,
}: ErrorDiagnosticsProps) {
  const [showDetails, setShowDetails] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    const reportText = JSON.stringify(
      {
        timestamp: diagnostic.timestamp,
        category: diagnostic.category,
        title: diagnostic.title,
        statusCode: diagnostic.statusCode,
        targetUrl: diagnostic.url,
        explanation: diagnostic.explanation,
        suggestion: diagnostic.suggestion,
        rawError: diagnostic.rawError,
      },
      null,
      2
    );

    navigator.clipboard.writeText(reportText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const getCategoryIcon = () => {
    switch (diagnostic.category) {
      case "CLOUDFLARE":
        return <ShieldAlert className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />;
      case "TIMEOUT":
        return <Clock className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />;
      case "NETWORK":
        return <WifiOff className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />;
      case "DATABASE":
        return <Database className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />;
      case "FORBIDDEN":
        return <Lock className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />;
      case "RATE_LIMIT":
        return <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />;
      case "NOT_FOUND":
        return <HelpCircle className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />;
      default:
        return <AlertCircle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />;
    }
  };

  const isAmber = diagnostic.category === "CLOUDFLARE" || diagnostic.category === "TIMEOUT" || diagnostic.category === "RATE_LIMIT";

  return (
    <div
      className={`rounded-xl border shadow-sm transition-all overflow-hidden ${
        isAmber
          ? "border-amber-300/80 bg-amber-50/50 dark:bg-amber-950/20 dark:border-amber-800/80"
          : "border-red-300/80 bg-red-50/50 dark:bg-red-950/20 dark:border-red-800/80"
      } ${className}`}
    >
      {/* Header Banner */}
      <div className="p-4 sm:p-5 flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          {getCategoryIcon()}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-sm text-slate-900 dark:text-white">
                {diagnostic.title}
              </span>
              <Badge
                variant={isAmber ? "warning" : "destructive"}
                className="text-[11px] font-medium uppercase tracking-wider"
              >
                {diagnostic.badge}
              </Badge>
              {diagnostic.statusCode && (
                <span className="text-xs font-mono font-bold text-slate-500">
                  HTTP {diagnostic.statusCode}
                </span>
              )}
            </div>

            {/* Why did this occur explanation */}
            <div className="mt-2 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
              <span className="font-semibold text-slate-900 dark:text-slate-100 mr-1.5">
                Why this occurred:
              </span>
              {diagnostic.explanation}
            </div>

            {/* Recommended Next Step */}
            <div className="mt-2.5 flex items-start gap-1.5 text-xs text-slate-800 dark:text-slate-200 bg-white/60 dark:bg-slate-900/60 p-2.5 rounded-lg border border-slate-200/60 dark:border-slate-800">
              <span className="font-semibold text-blue-600 dark:text-blue-400 shrink-0">
                Actionable Fix:
              </span>
              <span>{diagnostic.suggestion}</span>
            </div>
          </div>
        </div>

        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1 -mr-1 rounded-md transition-colors"
            title="Dismiss error message"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Accordion Toggle Bar for Technical Details */}
      <div className="px-4 py-2 bg-slate-100/70 dark:bg-slate-900/60 border-t border-slate-200/60 dark:border-slate-800 flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
        <button
          type="button"
          onClick={() => setShowDetails(!showDetails)}
          className="flex items-center gap-1.5 hover:text-slate-900 dark:hover:text-slate-100 font-medium transition-colors"
        >
          {showDetails ? (
            <>
              <ChevronUp className="h-3.5 w-3.5" /> Hide Technical Diagnostics
            </>
          ) : (
            <>
              <ChevronDown className="h-3.5 w-3.5" /> Inspect Technical Diagnostics & Logs
            </>
          )}
        </button>

        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={handleCopy}
          className="h-7 text-[11px] gap-1 px-2 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3 text-emerald-600" /> Copied!
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" /> Copy Diagnostic Report
            </>
          )}
        </Button>
      </div>

      {/* Expanded Technical Details */}
      {showDetails && (
        <div className="p-4 bg-slate-950 text-slate-200 text-xs font-mono space-y-2 border-t border-slate-800 animate-in fade-in duration-200 overflow-x-auto">
          <div className="flex items-center justify-between text-slate-400 text-[11px] border-b border-slate-800 pb-1.5">
            <span>Category: {diagnostic.category}</span>
            <span>Recorded At: {diagnostic.timestamp}</span>
          </div>
          {diagnostic.url && (
            <div>
              <span className="text-slate-400">Target URL: </span>
              <span className="text-cyan-400 break-all">{diagnostic.url}</span>
            </div>
          )}
          {diagnostic.statusCode && (
            <div>
              <span className="text-slate-400">HTTP Status: </span>
              <span className="text-amber-400">{diagnostic.statusCode}</span>
            </div>
          )}
          <div>
            <span className="text-slate-400">Raw Error Output:</span>
            <div className="mt-1 p-2.5 rounded bg-black/50 text-red-300 text-[11px] whitespace-pre-wrap max-h-48 overflow-y-auto leading-relaxed border border-red-950">
              {diagnostic.rawError}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
