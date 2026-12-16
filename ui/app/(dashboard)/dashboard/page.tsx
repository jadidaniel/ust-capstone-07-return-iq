"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { BriefingCard } from "@/components/common/Briefing";
import { ErrorBox, NoUpload, PageBody, PageSkeleton } from "@/components/common/shared";
import { DemoControls } from "@/components/dashboard/DemoControls";
import { HistoryMini, QualityCard, SentimentPie, SimpleBar, SkuSection, TrendsCard } from "@/components/dashboard/Charts";
import { SecurityPanel } from "@/components/dashboard/SecurityPanel";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { errMsg, useFetch } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";
import { formatCategory } from "@/lib/utils";
import type { Dashboard } from "@/types";

function Kpi({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: "red" }) {
  return (
    <Card className="p-4">
      <p className="text-[11px] font-medium uppercase tracking-wide text-gray-400">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${tone === "red" ? "text-red-600" : "text-gray-900"}`}>{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-gray-500">{sub}</p>}
    </Card>
  );
}

const usd = (n: number) => `$${Math.round(n).toLocaleString()}`;

function Kpis({ d }: { d: Dashboard }) {
  const k = d.kpis;
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <Kpi label="Reviews analysed" value={k.reviews_analysed.toLocaleString()} sub={`of ${k.total_rows} rows`} />
      <Kpi label="Negative sentiment" value={`${k.negative_pct.toFixed(1)}%`} />
      <Kpi label="Top complaint" value={k.top_complaint ? formatCategory(k.top_complaint) : "N/A"} />
      <Kpi label="High-severity issues" value={String(k.high_severity_issues)} tone={k.high_severity_issues > 0 ? "red" : undefined} />
      <Kpi label="Est. refund impact" value={usd(k.refund_impact.value)} sub={k.refund_impact.label} />
      <Kpi
        label="Est. revenue leakage"
        value={k.revenue_leakage.value === null ? "Not available" : usd(k.revenue_leakage.value)}
        sub={k.revenue_leakage.label}
      />
      <Kpi label="Return rate" value={`${(k.return_rate * 100).toFixed(1)}%`} sub={`${k.returned_rows} returned`} />
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [id] = useActiveUpload();
  const [product, setProduct] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [products, setProducts] = useState<{ sku: string; product: string }[]>([]);
  const [exportErr, setExportErr] = useState<string | null>(null);

  const key = id === null ? null : `${id}|${product}|${from}|${to}`;
  const dash = useFetch(id === null ? null : () => api.dashboard(id, { product, from, to }), key);
  const ins = useFetch(id === null ? null : () => api.insights(id), id === null ? null : String(id));

  useEffect(() => {
    setProduct("");
    setProducts([]);
  }, [id]);
  useEffect(() => {
    if (dash.data && !product && !from && !to) setProducts(dash.data.skus.map((s) => ({ sku: s.sku, product: s.product })));
  }, [dash.data, product, from, to]);

  const d = dash.data;

  return (
    <>
      <TopNavbar title="Command Center" subtitle="AI operational intelligence for returns" />
      <PageBody>
        {user?.role === "manager" && <DemoControls onLoaded={dash.reload} />}
        {id === null ? (
          <NoUpload />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <select value={product} onChange={(e) => setProduct(e.target.value)} className="rounded-lg border border-gray-200 bg-white px-2 py-1.5 text-xs" aria-label="Product">
                <option value="">All products</option>
                {products.map((p) => (
                  <option key={p.sku} value={p.sku}>
                    {p.product} ({p.sku})
                  </option>
                ))}
              </select>
              <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} className="rounded-lg border border-gray-200 px-2 py-1 text-xs" aria-label="From" />
              <input type="date" value={to} onChange={(e) => setTo(e.target.value)} className="rounded-lg border border-gray-200 px-2 py-1 text-xs" aria-label="To" />
              <div className="ml-auto flex gap-2">
                <Button size="sm" variant="outline" onClick={() => api.exportPdf(id).catch((e) => setExportErr(errMsg(e)))}>
                  <Download className="h-3.5 w-3.5" /> PDF
                </Button>
                <Button size="sm" variant="outline" onClick={() => api.exportCsv(id).catch((e) => setExportErr(errMsg(e)))}>
                  <Download className="h-3.5 w-3.5" /> CSV
                </Button>
              </div>
            </div>
            {exportErr && <ErrorBox message={exportErr} />}
            {dash.error && <ErrorBox message={dash.error} onRetry={dash.reload} />}
            {dash.loading && !d && <PageSkeleton />}
            {d && (
              <>
                <Kpis d={d} />
                {ins.data ? (
                  <BriefingCard insights={ins.data} risks={d.critical_risks} />
                ) : (
                  <Card className="text-sm text-gray-500">
                    {ins.loading ? "Loading AI briefing..." : ins.error ? `AI briefing unavailable: ${ins.error}` : ""}
                  </Card>
                )}
                <div className="grid gap-4 lg:grid-cols-3">
                  <SentimentPie data={d.sentiment} />
                  <SimpleBar title="Complaint categories" data={d.categories} xKey="category" bars={[{ key: "count", name: "Complaints" }]} />
                  <SimpleBar title="Return reasons" data={d.return_reasons} xKey="reason" bars={[{ key: "count", name: "Returns", color: "#0ea5e9" }]} />
                </div>
                <SkuSection skus={d.skus} />
                <div className="grid gap-4 lg:grid-cols-2">
                  <SimpleBar
                    title="Revenue impact by category (USD)"
                    data={d.revenue_by_category}
                    xKey="category"
                    bars={[
                      { key: "leakage", name: "Leakage", color: "#ef4444" },
                      { key: "refund", name: "Refund", color: "#f59e0b" },
                    ]}
                  />
                  <TrendsCard trends={d.trends} />
                </div>
                <div className="grid gap-4 lg:grid-cols-3">
                  <QualityCard q={d.quality} />
                  <HistoryMini history={d.history} />
                  <SecurityPanel />
                </div>
              </>
            )}
          </>
        )}
        {id === null && <SecurityPanel />}
      </PageBody>
    </>
  );
}
