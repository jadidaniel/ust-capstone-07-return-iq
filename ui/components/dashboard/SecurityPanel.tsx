"use client";

import { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import { Card, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { AuditEvent } from "@/types";

export function SecurityPanel() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let stop = false;
    const load = () =>
      api
        .audit(true, 20)
        .then((e) => !stop && (setEvents(e), setErr(null)))
        .catch((e: unknown) => !stop && setErr(e instanceof Error ? e.message : "failed"));
    void load();
    const t = setInterval(load, 5000);
    return () => {
      stop = true;
      clearInterval(t);
    };
  }, []);

  return (
    <Card>
      <CardTitle className="mb-3 flex items-center gap-2 text-base">
        <ShieldAlert className="h-4 w-4 text-red-500" /> Security events
        <span className="text-[11px] font-normal text-gray-400">live, last 20</span>
      </CardTitle>
      {err && <p className="text-xs text-red-600">{err}</p>}
      {events && events.length === 0 && <p className="text-sm text-gray-400">No security events.</p>}
      <ul className="max-h-64 space-y-1.5 overflow-auto">
        {events?.map((e) => (
          <li key={e.id} className="rounded-lg border border-red-100 bg-red-50/50 px-3 py-1.5 text-xs">
            <div className="flex justify-between gap-2">
              <span className="font-medium text-red-700">{e.event}</span>
              <span className="text-gray-400">{new Date(e.ts).toLocaleTimeString()}</span>
            </div>
            <p className="truncate text-gray-500">{Object.entries(e.detail).map(([k, v]) => `${k}: ${String(v)}`).join(" - ")}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}
