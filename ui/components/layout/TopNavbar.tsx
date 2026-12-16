"use client";

import { useRouter } from "next/navigation";
import { LogOut, Sparkles } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/hooks";
import { useActiveUpload } from "@/lib/store";

interface TopNavbarProps {
  title: string;
  subtitle?: string;
}

const PAGES = [
  ["/dashboard", "Command Center"],
  ["/upload", "Upload & Analyze"],
  ["/insights", "AI Insights"],
  ["/root-cause", "Root Cause"],
  ["/approvals", "Approvals"],
  ["/ask", "Ask ReturnIQ"],
];

export function TopNavbar({ title, subtitle }: TopNavbarProps) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [active, setActive] = useActiveUpload();
  const { data: uploads } = useFetch(() => api.listUploads(), `uploads-${user?.username ?? ""}`);

  return (
    <header className="sticky top-0 z-30 flex min-h-16 flex-wrap items-center justify-between gap-2 border-b border-gray-100 bg-white/90 px-4 py-2 backdrop-blur-xl md:px-8">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-gray-900">{title}</h1>
        {subtitle && (
          <div className="flex items-center gap-1.5">
            <Sparkles className="h-3 w-3 text-brand-400" />
            <p className="text-[11px] font-medium text-gray-400">{subtitle}</p>
          </div>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Navigate"
          className="rounded-lg border border-gray-200 bg-white px-2 py-1.5 text-xs md:hidden"
          defaultValue=""
          onChange={(e) => e.target.value && router.push(e.target.value)}
        >
          <option value="">Go to...</option>
          {PAGES.map(([h, l]) => (
            <option key={h} value={h}>
              {l}
            </option>
          ))}
        </select>
        <select
          aria-label="Active upload"
          value={active ?? ""}
          onChange={(e) => setActive(e.target.value ? Number(e.target.value) : null)}
          className="max-w-[220px] rounded-lg border border-gray-200 bg-white px-2 py-1.5 text-xs text-gray-700"
        >
          <option value="">No upload selected</option>
          {active !== null && !uploads?.some((u) => u.id === active) && <option value={active}>Upload #{active}</option>}
          {uploads?.map((u) => (
            <option key={u.id} value={u.id}>
              #{u.id} {u.filename} ({u.status})
            </option>
          ))}
        </select>
        {user && (
          <span className="flex items-center gap-2 rounded-lg bg-gray-50 px-3 py-1.5 text-xs text-gray-600">
            {user.username}
            <span
              className={
                user.role === "manager"
                  ? "rounded-full bg-brand-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-brand-700"
                  : "rounded-full bg-gray-200 px-2 py-0.5 text-[10px] font-semibold uppercase text-gray-600"
              }
            >
              {user.role}
            </span>
          </span>
        )}
        <button
          onClick={logout}
          className="flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-gray-500 hover:bg-red-50 hover:text-red-600"
        >
          <LogOut className="h-3.5 w-3.5" /> Logout
        </button>
      </div>
    </header>
  );
}
