import React from "react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = "" }) => (
  <div className={`sc-glass rounded-2xl ${className}`}>
    {children}
  </div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  variant?: "emerald" | "amber" | "red" | "slate" | "navy";
}> = ({ children, variant = "slate" }) => {
  const styles: Record<string, string> = {
    emerald: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800",
    amber: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800",
    red: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800",
    slate: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    navy: "bg-slate-900 text-white border-slate-800 dark:bg-slate-700",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ${styles[variant]}`}>
      {children}
    </span>
  );
};

export const UncertaintyBar: React.FC<{
  lower: number;
  point: number;
  upper: number;
  recommended?: number;
  maxCap: number;
}> = ({ lower, point, upper, recommended, maxCap }) => {
  const scale = Math.max(1, maxCap);
  const leftPct = Math.max(0, Math.min(100, (lower / scale) * 100));
  const widthPct = Math.max(4, Math.min(100 - leftPct, ((upper - lower) / scale) * 100));
  const pointPct = Math.max(0, Math.min(100, (point / scale) * 100));
  const recPct = recommended !== undefined ? Math.max(0, Math.min(100, (recommended / scale) * 100)) : null;

  return (
    <div className="space-y-1 min-w-[140px]" aria-label={`80% interval ${lower} to ${upper}, forecast ${point}`}>
      <div className="relative h-2.5 w-full rounded-full bg-slate-100/90 dark:bg-slate-800/90 overflow-hidden ring-1 ring-slate-200/60 dark:ring-slate-700/60">
        <div
          className="absolute top-0 bottom-0 rounded-full bg-gradient-to-r from-emerald-300/80 to-teal-300/80 dark:from-emerald-800/80 dark:to-teal-700/80"
          style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
        />
        <div
          className="absolute top-0 bottom-0 w-1 bg-[#16A34A] rounded-full"
          style={{ left: `${pointPct}%` }}
          title={`Point forecast: ${point}`}
        />
        {recPct !== null && (
          <div
            className="absolute top-0 bottom-0 w-1 bg-[#0F172A] dark:bg-white rounded-full"
            style={{ left: `${recPct}%` }}
            title={`Recommended prep: ${recommended}`}
          />
        )}
      </div>
      <div className="flex justify-between text-[10px] text-[#64748B] font-mono">
        <span>{lower}</span>
        <span className="text-[#16A34A] font-semibold">Est {point}</span>
        <span>{upper}</span>
      </div>
    </div>
  );
};

export const SkeletonRows: React.FC<{ rows?: number }> = ({ rows = 4 }) => (
  <div className="space-y-3" aria-busy="true" aria-label="Loading content">
    {Array.from({ length: rows }).map((_, i) => (
      <div
        key={i}
        className="h-16 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse"
      />
    ))}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ title, description, actionLabel, onAction }) => (
  <Card className="p-10 text-center border-dashed">
    <Inbox className="h-9 w-9 text-[#16A34A] mx-auto mb-3" />
    <h3 className="text-base font-semibold">{title}</h3>
    <p className="text-xs text-[#64748B] mt-1 max-w-md mx-auto">{description}</p>
    {actionLabel && onAction && (
      <button
        onClick={onAction}
        className="mt-4 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-xs font-medium"
      >
        {actionLabel}
      </button>
    )}
  </Card>
);

export const ErrorState: React.FC<{
  message: string;
  onRetry?: () => void;
}> = ({ message, onRetry }) => (
  <div className="rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/40 p-5 flex items-center justify-between gap-4">
    <div className="flex items-start gap-3">
      <AlertCircle className="h-5 w-5 text-[#DC2626] shrink-0 mt-0.5" />
      <div>
        <div className="text-sm font-semibold text-red-900 dark:text-red-200">Unable to load data</div>
        <div className="text-xs text-red-700 dark:text-red-300 mt-0.5">{message}</div>
      </div>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-red-200 text-xs font-medium text-red-800 dark:text-red-200"
      >
        <RefreshCw className="h-3.5 w-3.5" /> Retry
      </button>
    )}
  </div>
);

export const PageIntro: React.FC<{
  title: string;
  description: string;
  tip?: string;
}> = ({ title, description, tip }) => (
  <div className="sc-glass rounded-2xl px-4 py-3.5 sm:px-5 flex flex-wrap items-center justify-between gap-2">
    <div>
      <h1 className="text-base sm:text-lg font-bold text-[#0F172A] dark:text-white">{title}</h1>
      <p className="text-xs sm:text-sm text-[#64748B] dark:text-slate-300 mt-0.5">{description}</p>
    </div>
    {tip && (
      <span className="text-[11px] font-medium px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800">
        {tip}
      </span>
    )}
  </div>
);
