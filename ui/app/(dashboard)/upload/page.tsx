"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, FileUp, Loader2, ShieldAlert, XCircle } from "lucide-react";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { ErrorBox, PageBody } from "@/components/common/shared";
import { api, isAcceptedFileType } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { errMsg } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";
import { cn } from "@/lib/utils";
import type { UploadResult, UploadStatus, UploadStatusValue } from "@/types";

const STAGES: { key: UploadStatusValue; label: string }[] = [
  { key: "analyzing", label: "Analyzing" },
  { key: "aggregating", label: "Aggregating" },
  { key: "insights", label: "Insights" },
  { key: "indexing", label: "Indexing" },
  { key: "done", label: "Done" },
];

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: "red" | "amber" }) {
  return (
    <div className="rounded-xl border border-gray-100 bg-gray-50/50 p-3">
      <p className="text-[11px] uppercase tracking-wide text-gray-400">{label}</p>
      <p className={cn("text-xl font-semibold text-gray-900", tone === "red" && "text-red-600", tone === "amber" && "text-amber-600")}>
        {value}
      </p>
    </div>
  );
}

function ResultPanels({ r }: { r: UploadResult }) {
  const { stats, availability, security_events } = r;
  const flags: [string, boolean][] = [
    ["Refund amount", availability.refund_amount],
    ["Order value", availability.order_value],
    ["Currency", availability.currency],
    ["Review date", availability.review_date],
    ["Return reason", availability.return_reason],
  ];
  return (
    <>
      <Card>
        <CardTitle className="mb-4">Upload statistics - {r.filename}</CardTitle>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Total rows" value={stats.total_rows} />
          <Stat label="Valid rows" value={stats.valid_rows} />
          <Stat label="Skipped" value={stats.skipped_rows} tone={stats.skipped_rows ? "amber" : undefined} />
          <Stat label="Quarantined" value={stats.quarantined_rows} tone={stats.quarantined_rows ? "red" : undefined} />
          <Stat label="Emails masked" value={stats.pii_masked.emails} />
          <Stat label="Phones masked" value={stats.pii_masked.phones} />
          <Stat label="Cards masked" value={stats.pii_masked.cards} />
          <Stat label="Secrets masked" value={stats.pii_masked.secrets} />
        </div>
        <p className="mt-3 text-xs text-gray-400">
          Processed in {stats.processing_ms} ms - canary rows: {stats.canary_rows}
        </p>
        {Object.keys(stats.skip_reasons).length > 0 && (
          <div className="mt-3">
            <p className="mb-1 text-xs font-medium text-gray-500">Skip reasons</p>
            <ul className="flex flex-wrap gap-2">
              {Object.entries(stats.skip_reasons).map(([k, v]) => (
                <li key={k} className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs text-amber-800">
                  {k.replace(/_/g, " ")}: {v}
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      <Card>
        <CardTitle className="mb-3">Data availability</CardTitle>
        <div className="flex flex-wrap gap-2">
          {flags.map(([l, ok]) => (
            <span
              key={l}
              className={cn(
                "inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-medium",
                ok ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-gray-200 bg-gray-50 text-gray-500",
              )}
            >
              {ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
              {l}
            </span>
          ))}
        </div>
        <p className="mt-2 text-xs text-gray-400">Missing fields mean the related metrics are estimated or shown as not available.</p>
      </Card>

      {(security_events.length > 0 || stats.quarantined_rows > 0) && (
        <div className="rounded-2xl border border-red-200 bg-gradient-to-br from-red-50 to-amber-50 p-6">
          <div className="mb-3 flex items-center gap-2 text-red-700">
            <ShieldAlert className="h-5 w-5" />
            <h3 className="text-base font-semibold">Security events - {security_events.length} quarantined row(s)</h3>
          </div>
          <p className="mb-3 text-xs text-red-700/80">
            Rows with suspected prompt-injection or malicious content were excluded from analysis. Review text is never shown.
          </p>
          <ul className="max-h-56 space-y-1 overflow-auto text-sm">
            {security_events.map((e, i) => (
              <li key={`${e.review_id}-${i}`} className="flex gap-3 rounded-lg bg-white/70 px-3 py-1.5">
                <span className="font-mono text-xs text-gray-700">{e.review_id}</span>
                <span className="text-xs text-red-700">{e.reason}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

function AnalysisProgress({ s }: { s: UploadStatus }) {
  const idx = STAGES.findIndex((x) => x.key === s.status);
  const pct =
    s.status === "done"
      ? 100
      : s.status === "analyzing" && s.progress.total > 0
        ? (s.progress.analysed / s.progress.total) * (100 / STAGES.length)
        : Math.max(idx, 0) * (100 / STAGES.length) + 5;
  const fallback = s.quality.fallback > 0 || s.quality.ollama_share > 0;
  return (
    <Card>
      <CardTitle className="mb-3">Analysis progress</CardTitle>
      <Progress value={pct} />
      <div className="mt-3 flex flex-wrap gap-2">
        {STAGES.map((st, i) => (
          <span
            key={st.key}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium",
              i < idx || s.status === "done"
                ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                : i === idx
                  ? "border-brand-200 bg-brand-50 text-brand-700"
                  : "border-gray-200 text-gray-400",
            )}
          >
            {st.label}
          </span>
        ))}
      </div>
      <p className="mt-3 text-sm text-gray-600">
        Reviews analysed: {s.progress.analysed} / {s.progress.total}
      </p>
      {fallback && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0" />
          Some reviews were served by local Ollama fallback ({Math.round(s.quality.ollama_share * 100)}% of analyses,{" "}
          {s.quality.fallback} fallback). Results remain grounded but may differ slightly.
        </div>
      )}
      {(s.status === "failed" || s.error) && <div className="mt-3"><ErrorBox message={s.error || "Analysis failed."} /></div>}
      {s.status === "done" && (
        <div className="mt-4 flex items-center gap-3">
          <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          <span className="text-sm text-gray-700">Analysis complete.</span>
          <Link href="/dashboard" className="inline-flex h-9 items-center rounded-xl bg-brand-600 px-4 text-xs font-medium text-white hover:bg-brand-500">
            Open Command Center
          </Link>
        </div>
      )}
    </Card>
  );
}

export default function UploadPage() {
  const { user } = useAuth();
  const [activeId, setActiveId] = useActiveUpload();
  const [result, setResult] = useState<UploadResult | null>(null);
  const [status, setStatus] = useState<UploadStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [polling, setPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleResult = useCallback(
    (r: UploadResult) => {
      setResult(r);
      setStatus(null);
      setActiveId(r.upload_id);
    },
    [setActiveId],
  );

  async function run<T>(fn: () => Promise<T>, then: (v: T) => void) {
    setBusy(true);
    setError(null);
    try {
      then(await fn());
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  function onFile(file: File | undefined) {
    if (!file) return;
    if (!isAcceptedFileType(file.name)) {
      setError("Only .csv and .xlsx files are supported.");
      return;
    }
    void run(() => api.uploadFile(file), handleResult);
  }

  // Poll status every 2s while analysis is running.
  useEffect(() => {
    if (!polling || activeId === null) return;
    let stop = false;
    const tick = async () => {
      try {
        const s = await api.status(activeId);
        if (stop) return;
        setStatus(s);
        if (s.status === "done" || s.status === "failed") setPolling(false);
      } catch (e) {
        if (!stop) {
          setError(errMsg(e));
          setPolling(false);
        }
      }
    };
    void tick();
    const t = setInterval(tick, 2000);
    return () => {
      stop = true;
      clearInterval(t);
    };
  }, [polling, activeId]);

  // Show current status of an already-selected upload.
  useEffect(() => {
    if (activeId === null) {
      setStatus(null);
      return;
    }
    let stop = false;
    api
      .status(activeId)
      .then((s) => {
        if (stop) return;
        setStatus(s);
        if (["analyzing", "aggregating", "insights", "indexing"].includes(s.status)) setPolling(true);
      })
      .catch(() => undefined);
    return () => {
      stop = true;
    };
  }, [activeId]);

  async function startAnalysis() {
    if (activeId === null) return;
    setBusy(true);
    setError(null);
    try {
      await api.analyze(activeId);
      setPolling(true);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  const isManager = user?.role === "manager";
  const running = polling || (status !== null && ["analyzing", "aggregating", "insights", "indexing"].includes(status.status));

  return (
    <>
      <TopNavbar title="Upload & Analyze" subtitle="Secure ingestion with PII masking and quarantine" />
      <PageBody>
        <Card
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDrag(false);
            onFile(e.dataTransfer.files?.[0]);
          }}
          className={cn("border-2 border-dashed text-center", drag ? "border-brand-400 bg-brand-50/40" : "border-gray-200")}
        >
          <FileUp className="mx-auto h-10 w-10 text-brand-400" />
          <p className="mt-2 text-sm font-medium text-gray-900">Drag and drop a CSV or XLSX file here</p>
          <p className="text-xs text-gray-400">Reviews and returns data. Personal data is masked on ingestion.</p>
          <input ref={inputRef} type="file" accept=".csv,.xlsx" hidden onChange={(e) => onFile(e.target.files?.[0])} />
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            <Button size="sm" disabled={busy} onClick={() => inputRef.current?.click()}>
              {busy && <Loader2 className="h-4 w-4 animate-spin" />} Choose file
            </Button>
            {isManager && (
              <div className="flex items-center gap-1 rounded-xl border border-gray-200 px-2 py-1">
                <span className="text-xs text-gray-500">Load sample:</span>
                {(["T01", "T02", "messy"] as const).map((n) => (
                  <Button key={n} variant="ghost" size="sm" disabled={busy} onClick={() => void run(() => api.loadSample(n), handleResult)}>
                    {n}
                  </Button>
                ))}
              </div>
            )}
          </div>
        </Card>

        {error && <ErrorBox message={error} />}
        {result && <ResultPanels r={result} />}

        {activeId !== null && (
          <Card className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-gray-900">Active upload #{activeId}</p>
              <p className="text-xs text-gray-400">Status: {status?.status ?? "unknown"}</p>
            </div>
            <Button disabled={busy || running} onClick={() => void startAnalysis()}>
              {running && <Loader2 className="h-4 w-4 animate-spin" />}
              {status?.status === "done" ? "Re-analyze" : "Analyze"}
            </Button>
          </Card>
        )}
        {status && status.status !== "uploaded" && <AnalysisProgress s={status} />}
      </PageBody>
    </>
  );
}
