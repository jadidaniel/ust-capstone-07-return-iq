"use client";

import Link from "next/link";
import { AlertTriangle, Inbox, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { Action } from "@/types";

export function AiLabel({ label, className }: { label: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700",
        className,
      )}
    >
      <Sparkles className="h-3 w-3" />
      {label}
    </span>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0" />
      <div className="flex-1">{message}</div>
      {onRetry && (
        <button onClick={onRetry} className="text-xs font-medium underline">
          Retry
        </button>
      )}
    </div>
  );
}

export function NoUpload() {
  return (
    <Card className="mx-auto mt-10 max-w-lg text-center">
      <Inbox className="mx-auto h-10 w-10 text-gray-300" />
      <h3 className="mt-3 text-base font-semibold text-gray-900">No upload selected</h3>
      <p className="mt-1 text-sm text-gray-500">
        Upload a reviews file (or pick a previous upload from the top bar) to get started.
      </p>
      <Link
        href="/upload"
        className="mt-4 inline-flex h-9 items-center rounded-xl bg-brand-600 px-4 text-xs font-medium text-white hover:bg-brand-500"
      >
        Go to Upload &amp; Analyze
      </Link>
    </Card>
  );
}

export function PageBody({ children }: { children: React.ReactNode }) {
  return <div className="space-y-6 p-4 md:p-8">{children}</div>;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-shimmer rounded-xl bg-gray-200", className)} />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <Skeleton className="h-48" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
    </div>
  );
}

const STATUS_STYLE: Record<Action["status"], { label: string; cls: string }> = {
  automatic: { label: "Automatic", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  pending_approval: { label: "Pending approval", cls: "bg-amber-50 text-amber-700 border-amber-200" },
  approved: { label: "Approved", cls: "bg-blue-50 text-blue-700 border-blue-200" },
  rejected: { label: "Rejected", cls: "bg-gray-100 text-gray-600 border-gray-300" },
};

export function StatusChip({ action }: { action: Action }) {
  const s = STATUS_STYLE[action.status] ?? STATUS_STYLE.automatic;
  const extra = action.status === "approved" && action.approved_by ? ` by ${action.approved_by}` : "";
  return (
    <span className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", s.cls)}>
      {s.label}
      {extra}
    </span>
  );
}

export function PriorityTag({ priority }: { priority: Action["priority"] }) {
  const v = priority === "High" ? "high" : priority === "Medium" ? "medium" : "low";
  return <Badge variant={v}>{priority}</Badge>;
}

export function ActionList({ actions }: { actions: Action[] }) {
  if (!actions.length) return <p className="text-sm text-gray-400">No actions proposed.</p>;
  return (
    <ul className="space-y-3">
      {actions.map((a) => (
        <li key={a.id} className="rounded-xl border border-gray-100 bg-gray-50/50 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <PriorityTag priority={a.priority} />
            <StatusChip action={a} />
            <span className="text-[11px] text-gray-400">{a.action_type.replace(/_/g, " ")}</span>
            {a.impact_usd > 0 && (
              <span className="ml-auto text-xs font-medium text-gray-600">
                Impact ${Math.round(a.impact_usd).toLocaleString()}
              </span>
            )}
          </div>
          <p className="mt-2 text-sm font-medium text-gray-900">{a.title}</p>
          {a.decision_reason && <p className="mt-1 text-xs text-gray-500">{a.decision_reason}</p>}
        </li>
      ))}
    </ul>
  );
}
