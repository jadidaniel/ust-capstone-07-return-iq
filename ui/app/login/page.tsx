"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorBox } from "@/components/common/shared";
import { useAuth } from "@/lib/auth";
import { errMsg } from "@/lib/hooks";

const DEMO_USERS = [
  { username: "analyst.t01", role: "Analyst", tenant: "Tenant 1" },
  { username: "manager.t01", role: "Manager", tenant: "Tenant 1" },
  { username: "analyst.t02", role: "Analyst", tenant: "Tenant 2" },
  { username: "manager.t02", role: "Manager", tenant: "Tenant 2" },
];
const DEMO_PASSWORD = "demo1234";

export default function LoginPage() {
  const { login, isAuthenticated, isLoading } = useAuth();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!isLoading && isAuthenticated) router.replace("/dashboard");
  }, [isAuthenticated, isLoading, router]);

  async function submit(u: string, p: string) {
    setBusy(true);
    setError(null);
    try {
      await login(u, p);
      router.replace("/dashboard");
    } catch (e) {
      setError(errMsg(e));
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50/60 p-4">
      <div className="w-full max-w-md space-y-4">
        <div className="flex items-center justify-center gap-3">
          <Image src="/logo/logo-main.svg" alt="ReturnIQ" width={32} height={32} />
          <span className="text-xl font-bold tracking-tight text-gray-900">
            Return<span className="text-brand-500">IQ</span>
          </span>
        </div>
        <Card>
          <h1 className="text-lg font-semibold text-gray-900">Sign in</h1>
          <p className="mb-4 text-sm text-gray-500">AI returns &amp; review intelligence</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submit(username, password);
            }}
            className="space-y-3"
          >
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Username"
              autoComplete="username"
              required
              className="w-full rounded-xl border border-gray-200 px-3 py-2.5 text-sm outline-none focus:border-brand-400"
            />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              autoComplete="current-password"
              required
              className="w-full rounded-xl border border-gray-200 px-3 py-2.5 text-sm outline-none focus:border-brand-400"
            />
            {error && <ErrorBox message={error} />}
            <Button type="submit" className="w-full" disabled={busy}>
              {busy && <Loader2 className="h-4 w-4 animate-spin" />} Sign in
            </Button>
          </form>
        </Card>
        <Card className="p-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-400">
            Demo users (password {DEMO_PASSWORD})
          </p>
          <div className="grid grid-cols-2 gap-2">
            {DEMO_USERS.map((u) => (
              <button
                key={u.username}
                disabled={busy}
                onClick={() => {
                  setUsername(u.username);
                  setPassword(DEMO_PASSWORD);
                  void submit(u.username, DEMO_PASSWORD);
                }}
                className="rounded-xl border border-gray-200 p-2.5 text-left transition hover:border-brand-300 hover:bg-brand-50/50 disabled:opacity-50"
              >
                <span className="block text-xs font-medium text-gray-900">{u.username}</span>
                <span className="text-[11px] text-gray-500">
                  {u.role} - {u.tenant}
                </span>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
