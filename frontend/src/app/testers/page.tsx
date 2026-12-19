"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface TesterItem {
  tester_id: number;
  full_name: string;
  email: string;
  country: string;
  device_model: string;
  android_version: string;
  availability: string;
  experience_level: string;
}

export default function TestersPage() {
  const [testers, setTesters] = useState<TesterItem[]>([]);

  useEffect(() => {
    apiFetch<TesterItem[]>("/testers").then(setTesters).catch(() => {});
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Real Human Testers</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Registered Android testers available for Google Play closed testing campaigns.
      </p>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        {testers.length === 0 ? (
          <div className="p-10 text-center text-sm text-[var(--text-muted)]">
            No human testers registered yet.
          </div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
              <tr>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Country</th>
                <th className="py-3 px-4">Device</th>
                <th className="py-3 px-4">Android</th>
                <th className="py-3 px-4">Experience</th>
                <th className="py-3 px-4">Availability</th>
              </tr>
            </thead>
            <tbody>
              {testers.map((t) => (
                <tr key={t.tester_id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4 font-medium">{t.full_name}</td>
                  <td className="py-3 px-4">{t.country}</td>
                  <td className="py-3 px-4">{t.device_model}</td>
                  <td className="py-3 px-4">Android {t.android_version}</td>
                  <td className="py-3 px-4 capitalize">{t.experience_level}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-[#16A36A]/10 text-[#16A36A]">
                      {t.availability}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
