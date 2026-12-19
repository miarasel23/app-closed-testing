"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface SystemSetting {
  id: number;
  setting_key: string;
  setting_value: string;
  description: string | null;
}

interface AuditLog {
  id: number;
  user_id: number | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  created_at: string;
}

export default function SuperAdminDashboardPage() {
  const [settings, setSettings] = useState<SystemSetting[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<SystemSetting[]>("/super-admin/settings"),
      apiFetch<AuditLog[]>("/super-admin/audit-logs"),
    ])
      .then(([s, l]) => {
        setSettings(s);
        setLogs(l);
      })
      .catch((err) => setError(err.message));
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Super Admin Control Center</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        System configurations, security audit logs, and platform governance.
      </p>

      {error ? (
        <div className="p-4 rounded-xl border border-[#E5484D]/40 bg-[#E5484D]/10 text-sm text-[#E5484D]">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
            <h2 className="font-semibold text-sm mb-3">System Settings</h2>
            <div className="space-y-2 text-xs">
              {settings.map((s) => (
                <div key={s.id} className="p-3 rounded-lg bg-[var(--bg)] border border-[var(--border)] flex justify-between">
                  <div>
                    <p className="font-mono font-semibold">{s.setting_key}</p>
                    <p className="text-[var(--text-muted)]">{s.description}</p>
                  </div>
                  <span className="font-semibold">{s.setting_value}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
            <h2 className="font-semibold text-sm mb-3">Recent Security Audit Logs</h2>
            <div className="space-y-2 text-xs max-h-96 overflow-y-auto">
              {logs.map((l) => (
                <div key={l.id} className="p-2.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] flex justify-between">
                  <span className="font-mono">{l.action}</span>
                  <span className="text-[var(--text-muted)]">
                    {l.resource_type} #{l.resource_id || "-"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
