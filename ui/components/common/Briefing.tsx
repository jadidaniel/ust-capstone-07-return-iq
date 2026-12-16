"use client";

import { Card, CardTitle } from "@/components/ui/card";
import { AiLabel, ActionList } from "@/components/common/shared";
import type { Insights } from "@/types";

export function KeyInsights({ items }: { items: Insights["key_insights"] }) {
  return (
    <ol className="space-y-2">
      {items.map((k, i) => (
        <li key={i} className="flex gap-3 text-sm text-gray-700">
          <span className="flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full bg-brand-100 text-[11px] font-semibold text-brand-700">
            {i + 1}
          </span>
          <div>
            <p>{k.text}</p>
            <div className="mt-1 flex flex-wrap gap-1">
              {k.metric_ids.map((m) => (
                <span key={m} className="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[10px] text-gray-500">
                  {m}
                </span>
              ))}
            </div>
          </div>
        </li>
      ))}
    </ol>
  );
}

export function GroundedBadge({ grounded }: { grounded: boolean }) {
  return (
    <span
      className={
        grounded
          ? "rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700"
          : "rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700"
      }
    >
      {grounded ? "Grounded in data" : "Not fully grounded"}
    </span>
  );
}

export function BriefingCard({ insights, risks }: { insights: Insights; risks?: { title: string; detail: string }[] }) {
  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <CardTitle>AI Executive Briefing</CardTitle>
        <AiLabel label={insights.ai_label} />
        <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-[11px] text-gray-500">
          AI-generated - {insights.provider}/{insights.model}
        </span>
        <GroundedBadge grounded={insights.grounded} />
      </div>
      <p className="mb-4 whitespace-pre-line text-sm leading-relaxed text-gray-700">{insights.executive_summary}</p>
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <h4 className="mb-2 text-sm font-semibold text-gray-900">Key insights</h4>
          <KeyInsights items={insights.key_insights} />
          {risks && risks.length > 0 && (
            <>
              <h4 className="mb-2 mt-5 text-sm font-semibold text-red-700">Critical operational risks</h4>
              <ul className="space-y-2">
                {risks.map((r, i) => (
                  <li key={i} className="rounded-lg border border-red-100 bg-red-50/60 p-3 text-sm">
                    <p className="font-medium text-red-800">{r.title}</p>
                    <p className="text-xs text-red-700/80">{r.detail}</p>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div>
          <h4 className="mb-2 text-sm font-semibold text-gray-900">Action plan</h4>
          <ActionList actions={insights.action_plan} />
        </div>
      </div>
    </Card>
  );
}
