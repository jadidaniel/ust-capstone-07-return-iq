"use client";

import { useState } from "react";
import { Check, X } from "lucide-react";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorBox, PageBody, PriorityTag, Skeleton, StatusChip } from "@/components/common/shared";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { errMsg, useFetch } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import type { Action } from "@/types";

function Chips({ ids, label }: { ids: string[]; label: string }) {
  if (!ids.length) return null;
  return (
    <div className="mt-1 flex flex-wrap items-center gap-1">
      <span className="text-[10px] uppercase text-gray-400">{label}</span>
      {ids.slice(0, 8).map((i) => (
        <span key={i} className="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[10px] text-gray-500">
          {i}
        </span>
      ))}
      {ids.length > 8 && <span className="text-[10px] text-gray-400">+{ids.length - 8}</span>}
    </div>
  );
}

export default function ApprovalsPage() {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const [tab, setTab] = useState<"pending" | "decided">("pending");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const all = useFetch(isManager ? () => api.actions() : null, isManager ? "all" : null);
  const items: Action[] = (all.data ?? []).filter((a) =>
    tab === "pending" ? a.status === "pending_approval" : a.status === "approved" || a.status === "rejected",
  );

  async function decide(a: Action, kind: "approve" | "reject") {
    setBusyId(a.id);
    setErr(null);
    try {
      await (kind === "approve" ? api.approve(a.id) : api.reject(a.id));
      all.reload();
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <TopNavbar title="Approvals" subtitle="Human-in-the-loop sign-off for high-impact actions" />
      <PageBody>
        {!isManager ? (
          <ErrorBox message="403: Only managers can review and decide on actions." />
        ) : (
          <>
            <div className="flex gap-2">
              {(["pending", "decided"] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={cn("rounded-xl px-4 py-1.5 text-sm font-medium", tab === t ? "bg-brand-600 text-white" : "bg-gray-100 text-gray-600")}
                >
                  {t === "pending" ? "Pending approval" : "Decided"}
                </button>
              ))}
            </div>
            {err && <ErrorBox message={err} />}
            {all.error && <ErrorBox message={all.error} onRetry={all.reload} />}
            {all.loading && !all.data && <Skeleton className="h-48" />}
            {all.data && items.length === 0 && <Card className="text-center text-sm text-gray-400">Nothing here.</Card>}
            <div className="space-y-3">
              {items.map((a) => (
                <Card key={a.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <PriorityTag priority={a.priority} />
                        <StatusChip action={a} />
                        <span className="text-[11px] text-gray-400">{a.action_type.replace(/_/g, " ")} - upload #{a.upload_id}</span>
                      </div>
                      <p className="mt-2 text-sm font-semibold text-gray-900">{a.title}</p>
                      <p className="mt-1 text-xs text-gray-600">
                        Impact: <b>${Math.round(a.impact_usd).toLocaleString()}</b> - requested by {a.requested_by}
                        {a.approved_by ? ` - decided by ${a.approved_by}` : ""}
                      </p>
                      {a.decision_reason && <p className="mt-1 text-xs text-gray-500">Reason: {a.decision_reason}</p>}
                      <Chips ids={a.metric_ids} label="Metrics" />
                      <Chips ids={a.evidence_review_ids} label="Evidence" />
                    </div>
                    {a.status === "pending_approval" && (
                      <div className="flex gap-2">
                        <Button size="sm" disabled={busyId === a.id} onClick={() => void decide(a, "approve")}>
                          <Check className="h-3.5 w-3.5" /> Approve
                        </Button>
                        <Button size="sm" variant="outline" disabled={busyId === a.id} onClick={() => void decide(a, "reject")}>
                          <X className="h-3.5 w-3.5" /> Reject
                        </Button>
                      </div>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          </>
        )}
      </PageBody>
    </>
  );
}
