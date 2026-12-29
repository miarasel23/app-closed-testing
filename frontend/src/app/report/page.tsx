"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { CheckCircle2, FileBarChart2, Search, Smartphone, XCircle } from "lucide-react";

interface ReportRow {
  id: number;
  device_id: number;
  device_name: string;
  model: string;
  package_name: string;
  test_type: string;
  installed: boolean;
  launch_ok: boolean;
  ui_ok: boolean;
  stability_ok: boolean;
  crash_count: number;
  anr_count: number;
  status: string;
  detail: string;
  created_at: string;
}

interface ReportsResponse {
  package_name: string | null;
  total_reports: number;
  devices_tested_count: number;
  passed_count: number;
  failed_count: number;
  not_installed_count: number;
  reports: ReportRow[];
}

export default function PublicReportPage() {
  const [query, setQuery] = useState("");
  const [data, setData] = useState<ReportsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const searchReports = (pkg: string) => {
    setLoading(true);
    const qs = pkg.trim() ? `?package_name=${encodeURIComponent(pkg.trim())}` : "";
    apiFetch<ReportsResponse>(`/reports${qs}`, {}, null)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    searchReports("");
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    searchReports(query);
  };

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="max-w-6xl mx-auto px-4 lg:px-6 h-16 flex items-center justify-between">
          <Link href="/report" className="flex items-center gap-2.5 font-bold text-lg">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              AT
            </span>
            <span>App Testing Report</span>
          </Link>
          <Link
            href="/login"
            className="px-3.5 py-1.5 rounded-lg border border-[var(--border)] text-xs font-semibold hover:bg-[var(--surface-muted)]"
          >
            Operator Login
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 lg:px-6 py-8">
        <div className="mb-6">
          <h1 className="text-2xl font-bold">Public App Testing Reports</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Search by Android package name to view how many devices were tested and detailed results.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-wrap gap-2 mb-6 max-w-xl">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
            <input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                if (e.target.value === "") searchReports("");
              }}
              placeholder="Search by package name (e.g. com.reflexit.invoice_maker)"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-mono"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
          >
            Search
          </button>
          {query && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                searchReports("");
              }}
              className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm"
            >
              Clear
            </button>
          )}
        </form>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between">
            <div>
              <p className="text-xs text-[var(--text-muted)]">Devices Tested</p>
              <p className="text-2xl font-bold mt-1">{data?.devices_tested_count ?? 0}</p>
            </div>
            <Smartphone className="h-6 w-6 text-[#635BFF]" />
          </div>
          <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between">
            <div>
              <p className="text-xs text-[var(--text-muted)]">Total Reports</p>
              <p className="text-2xl font-bold mt-1">{data?.total_reports ?? 0}</p>
            </div>
            <FileBarChart2 className="h-6 w-6 text-[#8B80F9]" />
          </div>
          <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between">
            <div>
              <p className="text-xs text-[var(--text-muted)]">Passed</p>
              <p className="text-2xl font-bold mt-1 text-[#16A36A]">{data?.passed_count ?? 0}</p>
            </div>
            <CheckCircle2 className="h-6 w-6 text-[#16A36A]" />
          </div>
          <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between">
            <div>
              <p className="text-xs text-[var(--text-muted)]">Failed / Not Installed</p>
              <p className="text-2xl font-bold mt-1 text-[#E5484D]">
                {(data?.failed_count ?? 0) + (data?.not_installed_count ?? 0)}
              </p>
            </div>
            <XCircle className="h-6 w-6 text-[#E5484D]" />
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
          {loading ? (
            <div className="p-8 text-center text-sm text-[var(--text-muted)]">Loading reports...</div>
          ) : !data || data.reports.length === 0 ? (
            <div className="p-10 text-center text-sm text-[var(--text-muted)]">
              No test reports found{query ? ` for "${query}"` : ""}.
            </div>
          ) : (
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
                <tr>
                  <th className="py-3 px-4">Package Name</th>
                  <th className="py-3 px-4">Device</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Installed</th>
                  <th className="py-3 px-4">Launch</th>
                  <th className="py-3 px-4">UI</th>
                  <th className="py-3 px-4">Stability</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Tested At</th>
                </tr>
              </thead>
              <tbody>
                {data.reports.map((r) => (
                  <tr key={r.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="py-3 px-4 font-mono text-xs">{r.package_name}</td>
                    <td className="py-3 px-4">
                      <p className="font-medium text-xs">{r.device_name}</p>
                      <p className="text-[11px] text-[var(--text-muted)]">{r.model}</p>
                    </td>
                    <td className="py-3 px-4 text-xs uppercase">{r.test_type}</td>
                    <td className="py-3 px-4 text-xs">{r.installed ? "Yes" : "No"}</td>
                    <td className="py-3 px-4 text-xs">{r.launch_ok ? "OK" : "Fail"}</td>
                    <td className="py-3 px-4 text-xs">{r.ui_ok ? "OK" : "Fail"}</td>
                    <td className="py-3 px-4 text-xs">{r.stability_ok ? "Clean" : `${r.crash_count} Crash`}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                          r.status === "passed"
                            ? "bg-[#16A36A]/10 text-[#16A36A]"
                            : "bg-[#E5484D]/10 text-[#E5484D]"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-[var(--text-muted)]">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </main>
    </div>
  );
}
