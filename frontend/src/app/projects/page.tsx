"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface ProjectItem {
  id: number;
  project_code: string;
  application_id: number;
  name: string;
  status: string;
  created_at: string;
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<ProjectItem[]>("/projects")
      .then(setProjects)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Testing Projects</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Every submitted Android application gets a dedicated testing project.
          </p>
        </div>
        <Link
          href="/applications/new"
          className="px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
        >
          + New Project
        </Link>
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-[var(--text-muted)]">Loading projects...</div>
        ) : projects.length === 0 ? (
          <div className="p-8 text-center text-sm text-[var(--text-muted)]">No testing projects found.</div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
              <tr>
                <th className="py-3 px-4">Project Code</th>
                <th className="py-3 px-4">Project Name</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Application</th>
              </tr>
            </thead>
            <tbody>
              {projects.map((p) => (
                <tr key={p.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4 font-mono text-xs">{p.project_code}</td>
                  <td className="py-3 px-4 font-medium">{p.name}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-[#16A36A]/10 text-[#16A36A]">
                      {p.status}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <Link href={`/applications/${p.application_id}`} className="text-[#635BFF] hover:underline">
                      View App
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
