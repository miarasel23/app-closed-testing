"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface ReportItem {
  report_id: number;
  job_uid: string;
  app_name: string;
  package_name: string;
  status: string;
  total_cases: number;
  passed_cases: number;
  failed_cases: number;
  created_at: string;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportItem[]>([]);

  useEffect(() => {
    apiFetch<ReportItem[]>("/reports").then(setReports).catch(() => {});
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Test Execution Reports</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Inspect detailed test executions and export PDF or JSON reports.
      </p>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        {reports.length === 0 ? (
          <div className="p-10 text-center text-sm text-[var(--text-muted)]">
            No test reports generated yet.
          </div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
              <tr>
                <th className="py-3 px-4">Application</th>
                <th className="py-3 px-4">Package</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Passed / Total</th>
                <th className="py-3 px-4">Report</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => (
                <tr key={r.report_id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4 font-medium">{r.app_name}</td>
                  <td className="py-3 px-4 font-mono text-xs">{r.package_name}</td>
                  <td className="py-3 px-4">{r.status}</td>
                  <td className="py-3 px-4">
                    {r.passed_cases} / {r.total_cases}
                  </td>
                  <td className="py-3 px-4">
                    <Link href={`/reports/${r.report_id}`} className="text-[#635BFF] font-semibold hover:underline">
                      View Details
                    </Link>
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
