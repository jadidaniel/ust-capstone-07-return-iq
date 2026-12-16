"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, Send } from "lucide-react";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { Button } from "@/components/ui/button";
import { AiLabel, NoUpload, PageBody } from "@/components/common/shared";
import { api } from "@/lib/api";
import { errMsg } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";
import { cn } from "@/lib/utils";
import type { ChatResponse } from "@/types";

type Msg = { role: "user"; text: string } | { role: "assistant"; res: ChatResponse } | { role: "error"; text: string };

const SUGGESTED = [
  "Why is the Hoodie return rate high?",
  "Which complaints are frequent but rarely lead to returns?",
  "What should we fix first and why?",
];

function Citations({ res }: { res: ChatResponse }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!res.citations.length) return null;
  const sel = res.citations.find((c) => c.id === open);
  return (
    <div className="mt-2">
      <div className="flex flex-wrap gap-1.5">
        {res.citations.map((c) => (
          <button
            key={c.id}
            onClick={() => setOpen(open === c.id ? null : c.id)}
            className={cn(
              "rounded-full border px-2 py-0.5 font-mono text-[10px]",
              open === c.id ? "border-brand-400 bg-brand-50 text-brand-700" : "border-gray-200 text-gray-500 hover:border-brand-300",
            )}
          >
            {c.id}
          </button>
        ))}
      </div>
      {sel && (
        <div className="mt-2 rounded-lg border border-gray-200 bg-gray-50 p-3 text-xs text-gray-600">
          <p className="mb-1 font-medium text-gray-700">
            {sel.source_type} - {sel.source_name}
          </p>
          <p className="whitespace-pre-line">{sel.snippet}</p>
        </div>
      )}
    </div>
  );
}

function Assistant({ res }: { res: ChatResponse }) {
  const noData = /not enough data/i.test(res.answer);
  return (
    <div
      className={cn(
        "max-w-[90%] rounded-2xl rounded-bl-sm border p-4 text-sm",
        res.refused ? "border-gray-200 bg-gray-50 text-gray-600" : noData ? "border-amber-200 bg-amber-50 text-amber-900" : "border-gray-200 bg-white text-gray-800",
      )}
    >
      <p className="whitespace-pre-line leading-relaxed">{res.answer}</p>
      {res.refused && res.refusal_reason && <p className="mt-2 text-[11px] text-gray-400">Reason: {res.refusal_reason}</p>}
      <Citations res={res} />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <AiLabel label={res.ai_label} />
        {!res.refused && <span className="text-[11px] text-gray-400">confidence {(res.confidence * 100).toFixed(0)}%</span>}
      </div>
    </div>
  );
}

export default function AskPage() {
  const [id] = useActiveUpload();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, busy]);

  async function send(text: string) {
    const question = text.trim();
    if (!question || id === null || busy) return;
    setMsgs((m) => [...m, { role: "user", text: question }]);
    setQ("");
    setBusy(true);
    try {
      const res = await api.chat(question, id);
      setMsgs((m) => [...m, { role: "assistant", res }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "error", text: errMsg(e) }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <TopNavbar title="Ask ReturnIQ" subtitle="Answers grounded in your data, with citations" />
      <PageBody>
        {id === null ? (
          <NoUpload />
        ) : (
          <div className="mx-auto flex min-h-[60vh] max-w-3xl flex-col">
            <div className="flex-1 space-y-4">
              {msgs.length === 0 && (
                <div className="py-8 text-center">
                  <p className="text-sm text-gray-500">Ask about returns, complaints and root causes for upload #{id}.</p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2">
                    {SUGGESTED.map((s) => (
                      <button key={s} onClick={() => void send(s)} className="rounded-full border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs text-brand-700 hover:bg-brand-100">
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {msgs.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[85%] whitespace-pre-line rounded-2xl rounded-br-sm bg-brand-600 px-4 py-2.5 text-sm text-white">{m.text}</div>
                  </div>
                ) : m.role === "error" ? (
                  <div key={i} className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{m.text}</div>
                ) : (
                  <div key={i}><Assistant res={m.res} /></div>
                ),
              )}
              {busy && (
                <div className="flex items-center gap-2 text-sm text-gray-400">
                  <Loader2 className="h-4 w-4 animate-spin" /> Thinking...
                </div>
              )}
              <div ref={endRef} />
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void send(q);
              }}
              className="sticky bottom-4 mt-6 flex gap-2 rounded-2xl border border-gray-200 bg-white p-2 shadow-sm"
            >
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                maxLength={1000}
                placeholder="Ask a question about your returns data..."
                className="flex-1 rounded-xl px-3 text-sm outline-none"
              />
              <Button type="submit" size="sm" disabled={busy || !q.trim()}>
                <Send className="h-3.5 w-3.5" /> Send
              </Button>
            </form>
          </div>
        )}
      </PageBody>
    </>
  );
}
