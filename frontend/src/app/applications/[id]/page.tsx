"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Play, Upload, CheckCircle2, XCircle } from "lucide-react";

interface BuildItem {
  id: number;
  file_name: string;
  file_type: string;
  sha256_hash: string;
  extracted_package_name: string | null;
  extracted_version_name: string | null;
  package_verified: boolean;
  validation_error: string | null;
}

interface AppDetail {
  id: number;
  app_name: string;
  package_name: string;
  play_store_url: string | null;
  closed_testing_url: string | null;
  testing_track: string;
  version_name: string | null;
  play_store_url_valid: boolean;
  description: string | null;
  test_instructions: string | null;
  builds: BuildItem[];
  projects: { id: number; project_code: string; name: string; status: string }[];
}

export default function ApplicationDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { addToast } = useToast();
  const [app, setApp] = useState<AppDetail | null>(null);
  const [uploading, setUploading] = useState(false);

  const load = () => {
    apiFetch<AppDetail>(`/applications/${params.id}`)
      .then(setApp)
      .catch((err) => addToast(err.message, "error"));
  };

  useEffect(() => {
    load();
  }, [params.id]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !app) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      await apiFetch(`/applications/${app.id}/builds`, { method: "POST", body: fd });
      addToast("Build uploaded and validated", "success");
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleStartTest = async (buildId?: number) => {
    if (!app || !app.projects.length) return;
    try {
      const job = await apiFetch<{ id: number }>("/testing/start", {
        method: "POST",
        body: JSON.stringify({
          project_id: app.projects[0].id,
          application_id: app.id,
          build_id: buildId || app.builds[0]?.id || null,
        }),
      });
      addToast("Automated testing job queued", "success");
      router.push(`/monitoring?job=${job.id}`);
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to start test", "error");
    }
  };

  if (!app) {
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
          <h1 className="text-2xl font-bold">{app.app_name}</h1>
          <p className="text-sm font-mono text-[var(--text-muted)]">{app.package_name}</p>
        </div>
        <div className="flex gap-2">
          <label className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-semibold cursor-pointer hover:bg-[var(--surface-muted)]">
            <Upload className="h-4 w-4" />
            <span>{uploading ? "Uploading..." : "Upload APK/AAB"}</span>
            <input type="file" accept=".apk,.aab" onChange={handleUpload} className="hidden" />
          </label>
          <button
            onClick={() => handleStartTest()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white text-sm font-semibold"
          >
            <Play className="h-4 w-4" /> Run Automated Test
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        <div className="lg:col-span-2 p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-3">Uploaded Builds &amp; Package Verification</h2>
          {app.builds.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">No builds uploaded yet.</p>
          ) : (
            <div className="space-y-3">
              {app.builds.map((b) => (
                <div key={b.id} className="p-3.5 rounded-lg border border-[var(--border)] bg-[var(--bg)]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{b.file_name}</span>
                    {b.package_verified ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#16A36A]">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Verified ({b.extracted_package_name})
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#E5484D]">
                        <XCircle className="h-3.5 w-3.5" /> Unverified
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] font-mono text-[var(--text-muted)] mt-1 truncate">
                    SHA-256: {b.sha256_hash}
                  </p>
                  {b.validation_error && (
                    <p className="text-xs text-[#E5484D] mt-1">{b.validation_error}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-2 text-sm">
          <h2 className="font-semibold mb-2">Metadata</h2>
          <p><span className="text-[var(--text-muted)]">Track:</span> {app.testing_track}</p>
          <p><span className="text-[var(--text-muted)]">Version:</span> {app.version_name || "-"}</p>
          <p>
            <span className="text-[var(--text-muted)]">Play URL Valid:</span>{" "}
            {app.play_store_url_valid ? "Yes" : "No"}
          </p>
          {app.projects[0] && (
            <p><span className="text-[var(--text-muted)]">Project Code:</span> {app.projects[0].project_code}</p>
          )}
        </div>
      </div>
    </AppShell>
  );
}
