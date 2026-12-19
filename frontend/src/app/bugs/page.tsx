"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface BugItem {
  id: number;
  title: string;
  description: string;
  severity: string;
  status: string;
  source: string;
  device_info: string | null;
  created_at: string;
}

export default function BugsPage() {
  const [bugs, setBugs] = useState<BugItem[]>([]);

  useEffect(() => {
    apiFetch<BugItem[]>("/bugs").then(setBugs).catch(() => {});
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Bug Reports &amp; Crash Diagnostics</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Automated logcat crash detections and human tester bug submissions.
      </p>

      <div className="space-y-3">
        {bugs.length === 0 ? (
          <div className="p-10 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text-muted)]">
            No bugs reported yet.
          </div>
        ) : (
          bugs.map((b) => (
            <div key={b.id} className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="flex items-center justify-between mb-1">
                <h3 className="font-semibold text-sm">{b.title}</h3>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                    b.severity === "critical" || b.severity === "high"
                      ? "bg-[#E5484D]/10 text-[#E5484D]"
                      : "bg-[#F59E0B]/10 text-[#F59E0B]"
                  }`}
                >
                  {b.severity}
                </span>
              </div>
              <p className="text-sm text-[var(--text-muted)]">{b.description}</p>
              <p className="text-xs text-[var(--text-muted)] mt-2">
                Source: {b.source} • Device: {b.device_info || "N/A"} • Status: {b.status}
              </p>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
