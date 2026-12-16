"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatCategory } from "@/lib/utils";
import type { Dashboard, HistoryPoint, Quality, SkuRow, Trends } from "@/types";

const PALETTE = ["#6366f1", "#0ea5e9", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316"];

function Empty({ text = "No data" }: { text?: string }) {
  return <p className="py-10 text-center text-sm text-gray-400">{text}</p>;
}

export function SentimentPie({ data }: { data: Dashboard["sentiment"] }) {
  const rows = [
    { name: "Positive", value: data.positive, color: "#10b981" },
    { name: "Neutral", value: data.neutral, color: "#9ca3af" },
    { name: "Negative", value: data.negative, color: "#ef4444" },
  ];
  const total = rows.reduce((a, r) => a + r.value, 0);
  return (
    <Card>
      <CardTitle className="mb-2 text-base">Sentiment</CardTitle>
      {total === 0 ? (
        <Empty />
      ) : (
        <div className="h-60">
          <ResponsiveContainer>
            <PieChart>
              <Pie data={rows} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={2}>
                {rows.map((r) => (
                  <Cell key={r.name} fill={r.color} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function SimpleBar({
  title,
  data,
  xKey,
  bars,
  horizontal = true,
}: {
  title: string;
  data: object[];
  xKey: string;
  bars: { key: string; name: string; color?: string }[];
  horizontal?: boolean;
}) {
  return (
    <Card>
      <CardTitle className="mb-2 text-base">{title}</CardTitle>
      {data.length === 0 ? (
        <Empty />
      ) : (
        <div style={{ height: Math.max(240, horizontal ? data.length * 34 + 40 : 240) }}>
          <ResponsiveContainer>
            <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"} margin={{ left: 10, right: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              {horizontal ? (
                <>
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey={xKey} width={120} tick={{ fontSize: 11 }} tickFormatter={(v: string) => formatCategory(String(v))} />
                </>
              ) : (
                <>
                  <XAxis dataKey={xKey} tick={{ fontSize: 11 }} tickFormatter={(v: string) => formatCategory(String(v))} />
                  <YAxis tick={{ fontSize: 11 }} />
                </>
              )}
              <Tooltip />
              {bars.length > 1 && <Legend />}
              {bars.map((b, i) => (
                <Bar key={b.key} dataKey={b.key} name={b.name} fill={b.color ?? PALETTE[i % PALETTE.length]} radius={4} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function SkuSection({ skus }: { skus: SkuRow[] }) {
  const chart = skus.map((s) => ({ sku: s.sku, rate: Math.round(s.return_rate * 1000) / 10 }));
  return (
    <div className="grid gap-4 xl:grid-cols-5">
      <div className="xl:col-span-2">
        <SimpleBar title="Return rate by SKU (%)" data={chart} xKey="sku" bars={[{ key: "rate", name: "Return rate %", color: "#f59e0b" }]} />
      </div>
      <Card className="overflow-x-auto xl:col-span-3">
        <CardTitle className="mb-3 text-base">Product Risk Index</CardTitle>
        {skus.length === 0 ? (
          <Empty />
        ) : (
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="text-[11px] uppercase text-gray-400">
              <tr>
                <th className="pb-2">Product</th>
                <th className="pb-2">Risk</th>
                <th className="pb-2">Return rate</th>
                <th className="pb-2">Complaints</th>
                <th className="pb-2">Top issue</th>
                <th className="pb-2">Suggested fix</th>
              </tr>
            </thead>
            <tbody>
              {[...skus]
                .sort((a, b) => b.risk_index - a.risk_index)
                .map((s) => (
                  <tr key={s.sku} className="border-t border-gray-100 align-top">
                    <td className="py-2 pr-2">
                      <p className="font-medium text-gray-900">{s.product}</p>
                      <p className="text-[11px] text-gray-400">{s.sku}</p>
                    </td>
                    <td className="py-2 pr-2">
                      <Badge variant={s.high_risk || s.risk_index >= 70 ? "high" : s.risk_index >= 40 ? "medium" : "low"}>
                        {Math.round(s.risk_index)}
                        {s.high_risk || s.risk_index >= 70 ? " high risk" : ""}
                      </Badge>
                    </td>
                    <td className="py-2 pr-2">{(s.return_rate * 100).toFixed(1)}%</td>
                    <td className="py-2 pr-2">{s.complaints}</td>
                    <td className="py-2 pr-2 text-xs text-gray-600">{s.top_issue ? formatCategory(s.top_issue) : "-"}</td>
                    <td className="py-2 text-xs text-gray-600">{s.suggested_fix ?? "-"}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}

export function TrendsCard({ trends }: { trends: Trends }) {
  const rows = trends.months.map((m) => {
    const row: Record<string, string | number> = { month: m };
    trends.series.forEach((s) => {
      row[s.category] = s.points.find((p) => p.month === m)?.count ?? 0;
    });
    return row;
  });
  return (
    <Card>
      <CardTitle className="mb-2 text-base">Complaint trends</CardTitle>
      {!trends.available ? (
        <Empty text={trends.message || "Not available"} />
      ) : (
        <>
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={rows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                {trends.series.map((s, i) => (
                  <Line key={s.category} type="monotone" dataKey={s.category} name={formatCategory(s.category)} stroke={PALETTE[i % PALETTE.length]} strokeWidth={2} dot={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
          {trends.changes.length > 0 && (
            <ul className="mt-3 space-y-1 text-xs text-gray-600">
              {trends.changes.map((c) => (
                <li key={c.category}>
                  <span className="font-medium">{formatCategory(c.category)}</span> ({c.change_pct > 0 ? "+" : ""}
                  {c.change_pct}%): {c.text}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Card>
  );
}

export function QualityCard({ q }: { q: Quality }) {
  const items: [string, number, string][] = [
    ["Success", q.success, "text-emerald-600"],
    ["Fallback", q.fallback, "text-amber-600"],
    ["Failed", q.failed, "text-red-600"],
    ["Quarantined", q.quarantined, "text-red-600"],
  ];
  return (
    <Card>
      <CardTitle className="mb-3 text-base">Analytics quality</CardTitle>
      <div className="grid grid-cols-2 gap-3">
        {items.map(([l, v, c]) => (
          <div key={l}>
            <p className="text-[11px] uppercase text-gray-400">{l}</p>
            <p className={`text-xl font-semibold ${c}`}>{v}</p>
          </div>
        ))}
      </div>
      <p className="mt-3 text-xs text-gray-500">
        Total {q.total} - local Ollama share {(q.ollama_share * 100).toFixed(0)}%
      </p>
      {q.ollama_share > 0 && <p className="mt-1 text-xs text-amber-700">Part of this analysis was served by the local Ollama fallback.</p>}
    </Card>
  );
}

export function HistoryMini({ history }: { history: HistoryPoint[] }) {
  return (
    <Card>
      <CardTitle className="mb-2 text-base">Analysis history</CardTitle>
      {history.length < 2 ? (
        <Empty text="History appears after multiple analysis runs." />
      ) : (
        <div className="h-48">
          <ResponsiveContainer>
            <LineChart data={history}>
              <XAxis dataKey="date" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="negative_sentiment" name="Negative %" stroke="#ef4444" dot={false} />
              <Line type="monotone" dataKey="high_risk_products" name="High-risk products" stroke="#6366f1" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}
