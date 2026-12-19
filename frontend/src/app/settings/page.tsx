"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/store/authStore";

interface NotificationItem {
  id: number;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export default function SettingsPage() {
  const { user, darkMode, toggleDarkMode } = useAuthStore();
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const load = () => {
    apiFetch<NotificationItem[]>("/notifications").then(setNotifications).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id: number) => {
    await apiFetch(`/notifications/${id}/read`, { method: "POST" });
    load();
  };

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-6">Account Settings &amp; Notifications</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3 text-sm">
          <h2 className="font-semibold text-base">Account Details</h2>
          <p><span className="text-[var(--text-muted)]">Name:</span> {user?.full_name || "-"}</p>
          <p><span className="text-[var(--text-muted)]">Email:</span> {user?.email || "-"}</p>
          <p><span className="text-[var(--text-muted)]">Roles:</span> {user?.roles.join(", ") || "-"}</p>
          <div className="pt-2">
            <button
              onClick={toggleDarkMode}
              className="px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm font-medium"
            >
              Switch to {darkMode ? "Light" : "Dark"} Theme
            </button>
          </div>
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-base mb-3">Notifications</h2>
          {notifications.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">You are all caught up.</p>
          ) : (
            <div className="space-y-2.5">
              {notifications.map((n) => (
                <div
                  key={n.id}
                  className={`p-3 rounded-lg border border-[var(--border)] text-xs flex items-start justify-between gap-2 ${
                    n.is_read ? "opacity-70" : "bg-[#635BFF]/5"
                  }`}
                >
                  <div>
                    <p className="font-semibold">{n.title}</p>
                    <p className="text-[var(--text-muted)] mt-0.5">{n.message}</p>
                  </div>
                  {!n.is_read && (
                    <button onClick={() => markRead(n.id)} className="text-[#635BFF] font-semibold shrink-0">
                      Mark read
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
