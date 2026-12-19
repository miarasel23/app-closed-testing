"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch, getDownloadUrl } from "@/lib/api";
import { Download } from "lucide-react";

interface ReportPayload {
  application: {
    app_name: string;
    package_name: string;
    version_name: string | null;
    build_file: string | null;
  };
  testing: {
    job_id: number;
    job_uid: string;
    status: string;
    error_message: string | null;
    device: { name: string; model: string | null; android_version: string | null };
    summary: { total_cases: number; passed_cases: number; failed_cases: number; crash_count: number };
  };
  performance: {
    avg_startup_ms: number | null;
    peak_memory_mb: number | null;
    avg_cpu_percent: number | null;
  };
  executions: {
    id: number;
    suite_name: string;
    case_name: string;
    status: string;
    duration_ms: number;
    error_detail: string | null;
  }[];
}

export default function ReportDetailPage() {
  const params = useParams();
  const [report, setReport] = useState<ReportPayload | null>(null);

  useEffect(() => {
    apiFetch<ReportPayload>(`/reports/${params.id}`).then(setReport).catch(() => {});
  }, [params.id]);

  const downloadWithAuth = async (ext: "pdf" | "json") => {
    const token = localStorage.getItem("apptesthub_access_token");
    const res = await fetch(getDownloadUrl(`/reports/${params.id}/${ext}`), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `apptesthub_report_${params.id}.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!report) {
    return (
      <AppShell>
        <div className="h-40 rounded-xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">{report.application.app_name} — Test Report</h1>
          <p className="text-sm font-mono text-[var(--text-muted)]">
            {report.application.package_name} • Job {report.testing.job_uid}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => downloadWithAuth("pdf")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
          >
            <Download className="h-4 w-4" /> PDF Report
          </button>
          <button
            onClick={() => downloadWithAuth("json")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-semibold"
          >
            <Download className="h-4 w-4" /> JSON Report
          </button>
        </div>
      </div>

      {report.testing.error_message && (
        <div className="p-4 rounded-xl border border-[#E5484D]/40 bg-[#E5484D]/10 text-sm text-[#E5484D] mb-6">
          {report.testing.error_message}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <p className="text-xs text-[var(--text-muted)]">Status</p>
          <p className="text-xl font-bold uppercase mt-1">{report.testing.status}</p>
        </div>
        <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <p className="text-xs text-[var(--text-muted)]">Passed / Total</p>
          <p className="text-xl font-bold mt-1">
            {report.testing.summary.passed_cases} / {report.testing.summary.total_cases}
          </p>
        </div>
        <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <p className="text-xs text-[var(--text-muted)]">Avg Startup</p>
          <p className="text-xl font-bold mt-1">{report.performance.avg_startup_ms ?? "-"} ms</p>
        </div>
        <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <p className="text-xs text-[var(--text-muted)]">Peak Memory</p>
          <p className="text-xl font-bold mt-1">{report.performance.peak_memory_mb ?? "-"} MB</p>
        </div>
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
            <tr>
              <th className="py-3 px-4">Suite</th>
              <th className="py-3 px-4">Test Case</th>
              <th className="py-3 px-4">Status</th>
              <th className="py-3 px-4">Duration</th>
            </tr>
          </thead>
          <tbody>
            {report.executions.length === 0 ? (
              <tr>
                <td colSpan={4} className="py-6 text-center text-[var(--text-muted)]">
                  No test cases executed.
                </td>
              </tr>
            ) : (
              report.executions.map((e) => (
                <tr key={e.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4 capitalize">{e.suite_name}</td>
                  <td className="py-3 px-4">
                    <p className="font-medium">{e.case_name}</p>
                    {e.error_detail && <p className="text-xs text-[#E5484D] mt-0.5">{e.error_detail}</p>}
                  </td>
                  <td className="py-3 px-4">{e.status}</td>
                  <td className="py-3 px-4">{e.duration_ms} ms</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
