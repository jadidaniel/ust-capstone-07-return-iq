"use client";

import { TopNavbar } from "@/components/layout/TopNavbar";
import { Card, CardTitle } from "@/components/ui/card";
import { GroundedBadge, KeyInsights } from "@/components/common/Briefing";
import { ActionList, AiLabel, ErrorBox, NoUpload, PageBody, Skeleton } from "@/components/common/shared";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";

export default function InsightsPage() {
  const [id] = useActiveUpload();
  const ins = useFetch(id === null ? null : () => api.insights(id), id === null ? null : String(id));
  const d = ins.data;
  const pending = d?.action_plan.filter((a) => a.status === "pending_approval").length ?? 0;

  return (
    <>
      <TopNavbar title="AI Insights" subtitle="Executive briefing and action plan" />
      <PageBody>
        {id === null ? (
          <NoUpload />
        ) : ins.loading && !d ? (
          <Skeleton className="h-96" />
        ) : ins.error ? (
          <ErrorBox message={`${ins.error} (insights are available once analysis is done)`} onRetry={ins.reload} />
        ) : d ? (
          <>
            <Card>
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <CardTitle>Executive summary</CardTitle>
                <AiLabel label={d.ai_label} />
                <GroundedBadge grounded={d.grounded} />
                <span className="text-[11px] text-gray-400">AI-generated - source: {d.source}</span>
              </div>
              <p className="whitespace-pre-line text-sm leading-relaxed text-gray-700">{d.executive_summary}</p>
              <p className="mt-3 text-[11px] text-gray-400">Generated {new Date(d.generated_at).toLocaleString()}</p>
            </Card>
            <Card>
              <CardTitle className="mb-3">Key insights</CardTitle>
              <KeyInsights items={d.key_insights} />
            </Card>
            <Card>
              <div className="mb-3 flex items-center gap-2">
                <CardTitle>Action plan</CardTitle>
                {pending > 0 && (
                  <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                    {pending} pending approval
                  </span>
                )}
              </div>
              <ActionList actions={d.action_plan} />
            </Card>
          </>
        ) : null}
      </PageBody>
    </>
  );
}
