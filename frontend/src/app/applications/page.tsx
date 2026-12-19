"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { Plus, Search, CheckCircle2, AlertCircle } from "lucide-react";

interface ApplicationItem {
  id: number;
  app_name: string;
  package_name: string;
  version_name: string | null;
  testing_track: string;
  play_store_url_valid: boolean;
  builds: { id: number; package_verified: boolean; file_type: string }[];
  projects: { id: number; project_code: string }[];
}

export default function ApplicationsPage() {
  const [apps, setApps] = useState<ApplicationItem[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const load = (q = "") => {
    setLoading(true);
    apiFetch<ApplicationItem[]>(`/applications${q ? `?search=${encodeURIComponent(q)}` : ""}`)
      .then(setApps)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">Android Applications</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Submit Android apps, validate APK/AAB packages, and launch automated test suites.
          </p>
        </div>
        <Link
          href="/applications/new"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white text-sm font-semibold"
        >
          <Plus className="h-4 w-4" /> Add New Application
        </Link>
      </div>

      <div className="mb-5 flex gap-2 max-w-md">
        <div className="relative flex-1">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load(search)}
            placeholder="Search by app name or package..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm"
          />
        </div>
        <button
          onClick={() => load(search)}
          className="px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-medium hover:bg-[var(--surface-muted)]"
        >
          Search
        </button>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-36 rounded-xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
          ))}
        </div>
      ) : apps.length === 0 ? (
        <div className="p-12 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <p className="text-sm text-[var(--text-muted)] mb-4">No Android applications submitted yet.</p>
          <Link
            href="/applications/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
          >
            Submit Your First App
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {apps.map((app) => {
            const verifiedBuild = app.builds.some((b) => b.package_verified);
            return (
              <Link
                key={app.id}
                href={`/applications/${app.id}`}
                className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-[#635BFF] transition-colors block"
              >
                <div className="flex items-start justify-between gap-2 mb-2">
                  <h3 className="font-semibold text-base">{app.app_name}</h3>
                  <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-[#635BFF]/10 text-[#635BFF]">
                    {app.testing_track}
                  </span>
                </div>
                <p className="text-xs font-mono text-[var(--text-muted)] mb-3">{app.package_name}</p>
                <div className="flex items-center justify-between text-xs pt-3 border-t border-[var(--border)]">
                  <span>Version: {app.version_name || "N/A"}</span>
                  <span className="inline-flex items-center gap-1">
                    {verifiedBuild ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5 text-[#16A36A]" />
                        <span className="text-[#16A36A]">APK Verified</span>
                      </>
                    ) : (
                      <>
                        <AlertCircle className="h-3.5 w-3.5 text-[#F59E0B]" />
                        <span className="text-[#F59E0B]">{app.builds.length} build(s)</span>
                      </>
                    )}
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </AppShell>
  );
}
