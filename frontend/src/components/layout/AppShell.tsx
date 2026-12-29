"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Cast,
  DollarSign,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  QrCode,
  Smartphone,
  Sun,
  X,
} from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { apiFetch } from "@/lib/api";

const NAV_ITEMS = [
  { label: "Central Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Master & Sync Control", href: "/control", icon: Cast },
  { label: "Devices & Groups", href: "/devices", icon: Smartphone },
  { label: "Pair New Device", href: "/pairing", icon: QrCode },
  { label: "Submissions & Pricing", href: "/submissions", icon: DollarSign },
  { label: "Test Reports", href: "/report", icon: FileBarChart2 },
  { label: "Activity & Security Logs", href: "/logs", icon: Activity },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, accessToken, darkMode, toggleDarkMode, clearAuth, hydrate } = useAuthStore();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  const handleLogout = async () => {
    try {
      if (accessToken) await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearAuth();
    router.push("/login");
  };

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--text)]">
      {sidebarOpen && (
        <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-[var(--border)] bg-[var(--surface)] flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-[var(--border)]">
          <Link href="/dashboard" className="flex items-center gap-2.5 font-bold text-lg">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              OC
            </span>
            <span>OmniControl</span>
          </Link>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? "bg-[#635BFF]/10 text-[#635BFF]"
                    : "text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[var(--border)]">
          <div className="px-3 py-2 mb-2 rounded-lg bg-[var(--surface-muted)]">
            <p className="text-xs font-semibold truncate">{user?.full_name || "Operator"}</p>
            <p className="text-[11px] text-[var(--text-muted)] truncate">{user?.email || "Not signed in"}</p>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium text-[#E5484D] hover:bg-[#E5484D]/10 transition-colors"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-[var(--border)] bg-[var(--surface)] px-4 lg:px-6 flex items-center justify-between">
          <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 rounded-lg hover:bg-[var(--surface-muted)]">
            <Menu className="h-5 w-5" />
          </button>
          <div className="hidden lg:block text-sm text-[var(--text-muted)]">
            Multi-Device Remote Control &amp; Management System (WebSocket + WebRTC)
          </div>
          <button
            onClick={toggleDarkMode}
            className="p-2 rounded-lg hover:bg-[var(--surface-muted)] text-[var(--text-muted)]"
            title="Toggle theme"
          >
            {darkMode ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
          </button>
        </header>
        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
