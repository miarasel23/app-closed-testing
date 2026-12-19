"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface LogItem {
  id: number;
  event_type: string;
  message: string;
  ip_address: string | null;
  created_at: string;
}

export default function LogsPage() {
  const [logs, setLogs] = useState<LogItem[]>([]);

  useEffect(() => {
    apiFetch<LogItem[]>("/logs?limit=150").then(setLogs).catch(() => {});
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Connection &amp; Security Activity Logs</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Auditable history of device pairings, connections, control dispatches, and revocations.
      </p>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
            <tr>
              <th className="py-3 px-4">Event</th>
              <th className="py-3 px-4">Details</th>
              <th className="py-3 px-4">IP Address</th>
              <th className="py-3 px-4">Time</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={4} className="py-8 text-center text-[var(--text-muted)]">
                  No logs recorded yet.
                </td>
              </tr>
            ) : (
              logs.map((l) => (
                <tr key={l.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-2.5 px-4 font-mono text-xs text-[#635BFF]">{l.event_type}</td>
                  <td className="py-2.5 px-4">{l.message}</td>
                  <td className="py-2.5 px-4 font-mono text-xs">{l.ip_address || "-"}</td>
                  <td className="py-2.5 px-4 text-xs text-[var(--text-muted)]">
                    {new Date(l.created_at).toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
