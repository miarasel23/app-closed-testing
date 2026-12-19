"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  AppWindow,
  Bell,
  Bug,
  CreditCard,
  FileBarChart2,
  FolderKanban,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Settings,
  Shield,
  ShieldAlert,
  Smartphone,
  Sun,
  UserCheck,
  Users,
  X,
  Layers,
} from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { apiFetch } from "@/lib/api";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  roles?: string[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Applications", href: "/applications", icon: AppWindow },
  { label: "Projects", href: "/projects", icon: FolderKanban },
  { label: "Closed Campaigns", href: "/campaigns", icon: Users },
  { label: "Scenario Builder", href: "/scenarios", icon: ListChecks },
  { label: "Live Monitoring", href: "/monitoring", icon: Activity },
  { label: "Android Devices", href: "/devices", icon: Smartphone },
  { label: "Human Testers", href: "/testers", icon: UserCheck },
  { label: "Feedback", href: "/feedback", icon: MessageSquare },
  { label: "Bug Reports", href: "/bugs", icon: Bug },
  { label: "Test Reports", href: "/reports", icon: FileBarChart2 },
  { label: "Subscription Plans", href: "/plans", icon: Layers },
  { label: "Billing", href: "/billing", icon: CreditCard },
  { label: "Tester Profile", href: "/tester/profile", icon: UserCheck, roles: ["tester", "admin", "super_admin"] },
  { label: "Admin", href: "/admin", icon: Shield, roles: ["admin", "super_admin"] },
  { label: "Super Admin", href: "/super-admin", icon: ShieldAlert, roles: ["super_admin"] },
  { label: "Settings", href: "/settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, accessToken, darkMode, toggleDarkMode, clearAuth, hydrate } = useAuthStore();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    if (!accessToken) return;
    apiFetch<{ is_read: boolean }[]>("/notifications")
      .then((list) => setUnreadCount(list.filter((n) => !n.is_read).length))
      .catch(() => {});
  }, [accessToken, pathname]);

  const handleLogout = async () => {
    try {
      if (accessToken) await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearAuth();
    router.push("/login");
  };

  const userRoles = user?.roles || [];
  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.roles || item.roles.some((r) => userRoles.includes(r))
  );

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--text)]">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-[var(--border)] bg-[var(--surface)] flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-[var(--border)]">
          <Link href="/dashboard" className="flex items-center gap-2.5 font-bold text-lg">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              AT
            </span>
            <span>AppTestHub</span>
          </Link>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {visibleNav.map((item) => {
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
            <p className="text-xs font-semibold truncate">{user?.full_name || "Guest User"}</p>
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

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-[var(--border)] bg-[var(--surface)] px-4 lg:px-6 flex items-center justify-between">
          <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 rounded-lg hover:bg-[var(--surface-muted)]">
            <Menu className="h-5 w-5" />
          </button>
          <div className="hidden lg:block text-sm text-[var(--text-muted)]">
            Android Automated Testing &amp; Google Play Closed Testing Platform
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/settings"
              className="relative p-2 rounded-lg hover:bg-[var(--surface-muted)] text-[var(--text-muted)]"
              title="Notifications"
            >
              <Bell className="h-5 w-5" />
              {unreadCount > 0 && (
                <span className="absolute top-1 right-1 h-2 w-2 rounded-full bg-[#E5484D]" />
              )}
            </Link>
            <button
              onClick={toggleDarkMode}
              className="p-2 rounded-lg hover:bg-[var(--surface-muted)] text-[var(--text-muted)]"
              title="Toggle theme"
            >
              {darkMode ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
