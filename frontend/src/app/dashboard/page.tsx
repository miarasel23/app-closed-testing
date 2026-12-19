"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { FolderKanban, PlayCircle, CheckCircle2, XCircle, Users, ShieldCheck, Activity, Award } from "lucide-react";

interface Overview {
  total_projects: number;
  active_testing_projects: number;
  completed_campaigns: number;
  automated_tests_executed: number;
  tests_passed: number;
  tests_failed: number;
  real_registered_testers: number;
  verified_tester_participation: number;
}

interface Analytics {
  testing_activity: { date: string; total: number; passed: number; failed: number }[];
  test_success_rate: { suite: string; pass_rate: number }[];
  failed_test_distribution: { suite: string; failed: number }[];
  device_compatibility: { android_version: string; devices: number }[];
  campaign_progress: { campaign: string; required: number; verified_opt_ins: number }[];
}

interface ReportSummary {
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

const PIE_COLORS = ["#635BFF", "#16A36A", "#F59E0B", "#E5484D", "#8B80F9"];

export default function DashboardPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<Overview>("/dashboard/overview"),
      apiFetch<Analytics>("/dashboard/analytics"),
      apiFetch<ReportSummary[]>("/reports"),
    ])
      .then(([ov, an, rep]) => {
        setOverview(ov);
        setAnalytics(an);
        setReports(rep.slice(0, 6));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const kpis = [
    { label: "Total Projects", value: overview?.total_projects ?? 0, icon: FolderKanban, color: "text-[#635BFF]" },
    { label: "Active Projects", value: overview?.active_testing_projects ?? 0, icon: Activity, color: "text-[#8B80F9]" },
    { label: "Completed Campaigns", value: overview?.completed_campaigns ?? 0, icon: Award, color: "text-[#16A36A]" },
    { label: "Tests Executed", value: overview?.automated_tests_executed ?? 0, icon: PlayCircle, color: "text-[#635BFF]" },
    { label: "Tests Passed", value: overview?.tests_passed ?? 0, icon: CheckCircle2, color: "text-[#16A36A]" },
    { label: "Tests Failed", value: overview?.tests_failed ?? 0, icon: XCircle, color: "text-[#E5484D]" },
    { label: "Registered Testers", value: overview?.real_registered_testers ?? 0, icon: Users, color: "text-[#F59E0B]" },
    { label: "Verified Opt-Ins", value: overview?.verified_tester_participation ?? 0, icon: ShieldCheck, color: "text-[#16A36A]" },
  ];

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">Developer Dashboard</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Live metrics computed from actual test executions and verified tester records.
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            href="/applications/new"
            className="px-4 py-2 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white text-sm font-semibold"
          >
            + Add Application
          </Link>
          <Link
            href="/campaigns/new"
            className="px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-semibold hover:bg-[var(--surface-muted)]"
          >
            + New Campaign
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-24 rounded-xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          {kpis.map((k) => {
            const Icon = k.icon;
            return (
              <div
                key={k.label}
                className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] shadow-sm flex items-center justify-between"
              >
                <div>
                  <p className="text-xs text-[var(--text-muted)] font-medium">{k.label}</p>
                  <p className="text-2xl font-bold mt-1">{k.value}</p>
                </div>
                <Icon className={`h-6 w-6 ${k.color}`} />
              </div>
            );
          })}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-4">Testing Activity</h2>
          <div className="h-64">
            {analytics?.testing_activity.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.testing_activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="passed" stroke="#16A36A" strokeWidth={2} />
                  <Line type="monotone" dataKey="failed" stroke="#E5484D" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-[var(--text-muted)]">
                No test jobs executed yet.
              </div>
            )}
          </div>
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-4">Test Success Rate by Suite (%)</h2>
          <div className="h-64">
            {analytics?.test_success_rate.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.test_success_rate}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="suite" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="pass_rate" fill="#635BFF" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-[var(--text-muted)]">
                Run automated suites to view pass rates.
              </div>
            )}
          </div>
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-4">Device Compatibility (Android Versions)</h2>
          <div className="h-64">
            {analytics?.device_compatibility.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics.device_compatibility}
                    dataKey="devices"
                    nameKey="android_version"
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    label
                  >
                    {analytics.device_compatibility.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-[var(--text-muted)]">
                No Android devices registered or synced yet.
              </div>
            )}
          </div>
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-4">Testing Campaign Progress (Verified Opt-Ins)</h2>
          <div className="h-64">
            {analytics?.campaign_progress.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.campaign_progress}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="campaign" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="required" fill="#8B80F9" name="Required" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="verified_opt_ins" fill="#16A36A" name="Verified Opt-Ins" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-[var(--text-muted)]">
                No closed testing campaigns created yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Test Reports */}
      <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-sm">Recent Test Reports</h2>
          <Link href="/reports" className="text-xs font-semibold text-[#635BFF] hover:underline">
            View all reports
          </Link>
        </div>
        {reports.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)] py-6 text-center">
            No test reports yet. Submit an application and start an automated test job.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)]">
                <tr>
                  <th className="py-2 pr-4">Application</th>
                  <th className="py-2 pr-4">Package</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Passed / Total</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r) => (
                  <tr key={r.report_id} className="border-b border-[var(--border)] last:border-0">
                    <td className="py-2.5 pr-4 font-medium">{r.app_name}</td>
                    <td className="py-2.5 pr-4 text-[var(--text-muted)] font-mono text-xs">{r.package_name}</td>
                    <td className="py-2.5 pr-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                          r.status === "passed"
                            ? "bg-[#16A36A]/10 text-[#16A36A]"
                            : r.status === "failed"
                            ? "bg-[#E5484D]/10 text-[#E5484D]"
                            : "bg-[#F59E0B]/10 text-[#F59E0B]"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4">
                      {r.passed_cases} / {r.total_cases}
                    </td>
                    <td className="py-2.5">
                      <Link href={`/reports/${r.report_id}`} className="text-[#635BFF] font-medium hover:underline">
                        Open Report
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppShell>
  );
}
