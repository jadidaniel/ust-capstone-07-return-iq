"use client";

import { useState } from "react";
import { Card, CardTitle } from "@/components/ui/card";
import { SimpleBar } from "@/components/dashboard/Charts";
import { AiLabel, ErrorBox, NoUpload, PageBody, PageSkeleton, Skeleton } from "@/components/common/shared";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";
import { cn, formatCategory } from "@/lib/utils";
import type { RootCauseDetail } from "@/types";

const usd = (n: number) => `$${Math.round(n).toLocaleString()}`;

function Kpi({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <Card className="p-4">
      <p className="text-[11px] uppercase tracking-wide text-gray-400">{label}</p>
      <p className="mt-1 text-xl font-semibold text-gray-900">{value}</p>
      {sub && <p className="text-[11px] text-gray-500">{sub}</p>}
    </Card>
  );
}

function Drill({ d }: { d: RootCauseDetail }) {
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <CardTitle>{formatCategory(d.root_cause)}</CardTitle>
        <AiLabel label={d.ai_label} />
      </div>
      <div className="grid grid-cols-3 gap-3 text-sm">
        <div><p className="text-[11px] uppercase text-gray-400">Leakage</p><p className="font-semibold">{usd(d.leakage)}</p></div>
        <div><p className="text-[11px] uppercase text-gray-400">Refund</p><p className="font-semibold">{usd(d.refund)}</p></div>
        <div><p className="text-[11px] uppercase text-gray-400">Avg rating</p><p className="font-semibold">{d.avg_rating.toFixed(1)}</p></div>
      </div>
      <div>
        <h4 className="mb-1 text-sm font-semibold">AI explanation</h4>
        <p className="whitespace-pre-line text-sm text-gray-700">{d.explanation}</p>
      </div>
      {d.recommendations.length > 0 && (
        <div>
          <h4 className="mb-1 text-sm font-semibold">Recommendations</h4>
          <ul className="list-disc space-y-1 pl-5 text-sm text-gray-700">
            {d.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}
      <div>
        <h4 className="mb-1 text-sm font-semibold">Products affected</h4>
        <div className="flex flex-wrap gap-2">
          {d.products.map((p) => (
            <span key={p.sku} className="rounded-full border border-gray-200 bg-gray-50 px-2.5 py-0.5 text-xs">{p.product} ({p.sku}): {p.count}</span>
          ))}
        </div>
      </div>
      <div>
        <h4 className="mb-1 text-sm font-semibold">Sample reviews (masked)</h4>
        <ul className="max-h-72 space-y-2 overflow-auto">
          {d.reviews.map((r) => (
            <li key={r.review_id} className="rounded-lg border border-gray-100 bg-gray-50/60 p-3 text-sm">
              <div className="mb-1 flex flex-wrap gap-2 text-[11px] text-gray-500">
                <span className="font-mono">{r.review_id}</span><span>{r.sku}</span><span>{r.rating}/5</span>
                {r.returned && <span className="text-amber-700">returned</span>}
                <span>severity {String(r.severity)}</span>
              </div>
              <p className="text-gray-700">{r.text}</p>
            </li>
          ))}
        </ul>
      </div>
      {d.citations.length > 0 && (
        <div>
          <h4 className="mb-1 text-sm font-semibold">Citations</h4>
          <ul className="space-y-1">
            {d.citations.map((c) => (
              <li key={c.id} className="text-xs text-gray-600">
                <span className="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[10px]">{c.id}</span> {c.source_type} / {c.source_name}: {c.snippet}
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

export default function RootCausePage() {
  const [id] = useActiveUpload();
  const [sel, setSel] = useState<string | null>(null);
  const dash = useFetch(id === null ? null : () => api.dashboard(id), id === null ? null : `rc-${id}`);
  const drill = useFetch(id === null || !sel ? null : () => api.rootCause(id, sel), id === null || !sel ? null : `${id}|${sel}`);
  const rcs = dash.data?.root_causes ?? [];
  const byLeak = [...rcs].sort((a, b) => b.leakage - a.leakage);
  const top = [...rcs].sort((a, b) => b.count - a.count)[0];
  const critical = dash.data?.severity.critical ?? 0;

  return (
    <>
      <TopNavbar title="Root Cause" subtitle="Why customers return and what it costs" />
      <PageBody>
        {id === null ? (
          <NoUpload />
        ) : dash.error ? (
          <ErrorBox message={dash.error} onRetry={dash.reload} />
        ) : dash.loading && !dash.data ? (
          <PageSkeleton />
        ) : (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Kpi label="Root causes" value={String(rcs.length)} />
              <Kpi label="Top root cause" value={top ? formatCategory(top.root_cause) : "N/A"} sub={top ? `${top.count} reviews` : undefined} />
              <Kpi label="Most expensive" value={byLeak[0] ? formatCategory(byLeak[0].root_cause) : "N/A"} sub={byLeak[0] ? `${usd(byLeak[0].leakage)} leakage` : undefined} />
              <Kpi label="Critical issues" value={String(critical)} />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <SimpleBar title="Root cause distribution" data={rcs} xKey="root_cause" bars={[{ key: "count", name: "Reviews" }]} />
              <SimpleBar
                title="Leakage and refund by root cause (USD)"
                data={byLeak}
                xKey="root_cause"
                bars={[
                  { key: "leakage", name: "Leakage", color: "#ef4444" },
                  { key: "refund", name: "Refund", color: "#f59e0b" },
                ]}
              />
            </div>
            <Card>
              <CardTitle className="mb-3 text-base">Ranking (click to drill down)</CardTitle>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-sm">
                  <thead className="text-[11px] uppercase text-gray-400">
                    <tr><th className="pb-2">Root cause</th><th>Reviews</th><th>Share</th><th>Leakage</th><th>Refund</th><th>Avg rating</th></tr>
                  </thead>
                  <tbody>
                    {byLeak.map((r) => (
                      <tr
                        key={r.root_cause}
                        onClick={() => setSel(r.root_cause)}
                        className={cn("cursor-pointer border-t border-gray-100 hover:bg-brand-50/40", sel === r.root_cause && "bg-brand-50")}
                      >
                        <td className="py-2 font-medium">{formatCategory(r.root_cause)}</td>
                        <td>{r.count}</td>
                        <td>{(r.share * 100).toFixed(1)}%</td>
                        <td>{usd(r.leakage)}</td>
                        <td>{usd(r.refund)}</td>
                        <td>{r.avg_rating.toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {rcs.length === 0 && <p className="py-6 text-center text-sm text-gray-400">No root causes yet. Run analysis first.</p>}
            </Card>
            {sel && drill.loading && <Skeleton className="h-64" />}
            {drill.error && <ErrorBox message={drill.error} />}
            {drill.data && <Drill d={drill.data} />}
          </>
        )}
      </PageBody>
    </>
  );
}
