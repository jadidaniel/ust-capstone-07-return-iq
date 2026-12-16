"use client";

import { useCallback, useEffect, useState } from "react";
import { FlaskConical, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { errMsg } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";
import type { DemoStatus, SmokeResult } from "@/types";

export function DemoControls({ onLoaded }: { onLoaded?: () => void }) {
  const [st, setSt] = useState<DemoStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [smoke, setSmoke] = useState<SmokeResult | null>(null);
  const [, setActive] = useActiveUpload();

  const refresh = useCallback(() => {
    api.demoStatus().then(setSt).catch((e) => setMsg(errMsg(e)));
  }, []);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 5000);
    return () => clearInterval(t);
  }, [refresh]);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
    } catch (e) {
      setMsg(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="border-brand-100 bg-brand-50/30 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-brand-700">
          <FlaskConical className="h-4 w-4" /> Demo controls
        </span>
        <label className="flex cursor-pointer items-center gap-2 rounded-lg bg-white px-3 py-1.5 text-xs">
          <input
            type="checkbox"
            checked={st?.outage ?? false}
            disabled={busy || !st}
            onChange={(e) => void run(async () => setSt(await api.simulateOutage(e.target.checked)))}
          />
          Simulate Claude outage
        </label>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void run(async () => setSt(await api.demoReset()))}>
          Reset
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() => void run(async () => setSmoke(await api.smokeTest()))}
        >
          Run smoke test
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              const r = await api.loadSample("T01");
              setActive(r.upload_id);
              setMsg(`Loaded poisoned sample as upload #${r.upload_id} - ${r.security_events.length} row(s) quarantined. Run Analyze on the Upload page.`);
              onLoaded?.();
            })
          }
        >
          Load poisoned sample
        </Button>
        {busy && <Loader2 className="h-4 w-4 animate-spin text-brand-500" />}
      </div>
      <div className="mt-2 flex flex-wrap gap-3 text-xs text-gray-600">
        {st && (
          <>
            <span>Outage: <b className={st.outage ? "text-red-600" : "text-emerald-600"}>{st.outage ? "ON" : "off"}</b></span>
            <span>Breaker: <b className={st.breaker_open ? "text-red-600" : "text-emerald-600"}>{st.breaker_open ? "OPEN" : "closed"}</b></span>
            {st.outage_seconds_left > 0 && <span>{st.outage_seconds_left}s left</span>}
            <span>Fallback share: {(st.fallback_share * 100).toFixed(0)}%</span>
          </>
        )}
        {smoke && (
          <span>
            Claude: <b className={smoke.claude.ok ? "text-emerald-600" : "text-red-600"}>{smoke.claude.ok ? `ok ${smoke.claude.ms}ms` : smoke.claude.error ?? "fail"}</b>
            {" | "}Ollama: <b className={smoke.ollama.ok ? "text-emerald-600" : "text-red-600"}>{smoke.ollama.ok ? `ok ${smoke.ollama.ms}ms` : smoke.ollama.error ?? "fail"}</b>
          </span>
        )}
      </div>
      {msg && <p className="mt-2 text-xs text-gray-700">{msg}</p>}
    </Card>
  );
}
