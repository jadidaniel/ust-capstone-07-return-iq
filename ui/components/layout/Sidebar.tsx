"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  GitBranch,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  MessageSquare,
  ShieldCheck,
  Upload,
} from "lucide-react";
import Image from "next/image";
import { cn } from "@/lib/utils";
import { motion } from "framer-motion";
import { useAuth } from "@/lib/auth";

const navItems = [
  { href: "/dashboard", label: "Command Center", icon: LayoutDashboard, description: "AI operational intelligence", managerOnly: false },
  { href: "/upload", label: "Upload & Analyze", icon: Upload, description: "Process review data", managerOnly: false },
  { href: "/insights", label: "AI Insights", icon: Lightbulb, description: "Briefing & action plan", managerOnly: false },
  { href: "/root-cause", label: "Root Cause", icon: GitBranch, description: "Why customers return", managerOnly: false },
  { href: "/approvals", label: "Approvals", icon: ShieldCheck, description: "Manager sign-off", managerOnly: true },
  { href: "/ask", label: "Ask ReturnIQ", icon: MessageSquare, description: "Grounded Q&A", managerOnly: false },
];

export function Sidebar() {
  const pathname = usePathname();
  const { logout, user } = useAuth();

  return (
    <aside className="fixed left-0 top-0 z-40 hidden h-screen w-64 border-r md:block border-gray-100 bg-white">
      <div className="flex h-full flex-col">
        {/* Logo */}
        <Link
          href="/"
          className="flex h-16 items-center gap-3 px-6 border-b border-gray-100 hover:bg-gray-50/60 transition-colors"
        >
          <Image
            src="/logo/logo-main.svg"
            alt="ReturnIQ"
            width={28}
            height={28}
            className="flex-shrink-0"
          />
          <div>
            <span className="text-base font-bold tracking-tight text-gray-900">
              Return<span className="text-brand-500">IQ</span>
            </span>
            <p className="text-[10px] text-gray-400 -mt-0.5 font-medium tracking-wide">
              OPERATIONAL INTELLIGENCE
            </p>
          </div>
        </Link>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-5 space-y-1">
          <p className="px-3 mb-3 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">
            Platform
          </p>
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const disabled = item.managerOnly && user?.role !== "manager";
            return (
              <Link
                key={item.href}
                href={disabled ? "#" : item.href}
                aria-disabled={disabled}
                title={disabled ? "Managers only" : undefined}
                onClick={(e) => disabled && e.preventDefault()}
                className={cn(
                  disabled && "cursor-not-allowed opacity-40",
                  "relative flex items-center gap-3 rounded-xl px-3 py-2.5 transition-all duration-200 group",
                  isActive
                    ? "text-brand-700"
                    : "text-gray-500 hover:text-gray-900 hover:bg-gray-50/80"
                )}
              >
                {isActive && (
                  <motion.div
                    layoutId="sidebar-active"
                    className="absolute inset-0 rounded-xl bg-brand-50/80 border border-brand-100"
                    transition={{ type: "spring", bounce: 0.15, duration: 0.5 }}
                  />
                )}
                <div
                  className={cn(
                    "relative flex h-8 w-8 items-center justify-center rounded-lg transition-colors",
                    isActive
                      ? "bg-brand-100/60"
                      : "bg-gray-50 group-hover:bg-gray-100"
                  )}
                >
                  <item.icon className="h-4 w-4" />
                </div>
                <div className="relative">
                  <span className="text-sm font-medium">{item.label}</span>
                  <p
                    className={cn(
                      "text-[10px] leading-tight",
                      isActive ? "text-brand-500" : "text-gray-400"
                    )}
                  >
                    {item.description}
                  </p>
                </div>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-gray-100 p-3">
          <div>
            <button
              onClick={logout}
              className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-gray-400 transition-all hover:bg-red-50 hover:text-red-600"
            >
              <LogOut className="h-3.5 w-3.5 flex-shrink-0" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
}
