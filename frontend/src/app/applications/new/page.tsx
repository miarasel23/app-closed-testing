"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";

export default function AddApplicationPage() {
  const router = useRouter();
  const { addToast } = useToast();
  const [loading, setLoading] = useState(false);
  const [autoStartTest, setAutoStartTest] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [form, setForm] = useState({
    app_name: "",
    package_name: "",
    play_store_url: "",
    closed_testing_url: "",
    version_name: "",
    version_code: "",
    testing_track: "closed",
    description: "",
    developer_notes: "",
    test_instructions: "",
    test_username: "",
    test_password: "",
  });

  const handleClosedUrlChange = (url: string) => {
    let extractedPkg = form.package_name;
    let extractedAppName = form.app_name;

    const testingMatch = url.match(/\/apps\/testing\/([a-zA-Z0-9_.]+)/);
    const detailsMatch = url.match(/[?&]id=([a-zA-Z0-9_.]+)/);
    const matchedPkg = testingMatch?.[1] || detailsMatch?.[1];

    if (matchedPkg) {
      extractedPkg = matchedPkg;
      if (!extractedAppName) {
        const lastSegment = matchedPkg.split(".").pop() || matchedPkg;
        extractedAppName = lastSegment.charAt(0).toUpperCase() + lastSegment.slice(1);
      }
    }

    setForm({
      ...form,
      closed_testing_url: url,
      package_name: extractedPkg,
      app_name: extractedAppName,
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const created = await apiFetch<{ id: number; projects: { id: number }[] }>("/applications", {
        method: "POST",
        body: JSON.stringify({
          app_name: form.app_name,
          package_name: form.package_name,
          play_store_url: form.play_store_url || null,
          closed_testing_url: form.closed_testing_url || null,
          version_name: form.version_name || null,
          version_code: form.version_code ? Number(form.version_code) : null,
          testing_track: form.testing_track,
          description: form.description || null,
          developer_notes: form.developer_notes || null,
          test_instructions: form.test_instructions || null,
          test_credentials_json:
            form.test_username || form.test_password
              ? { username: form.test_username, password: form.test_password }
              : null,
        }),
      });

      let buildId: number | null = null;
      if (file) {
        const fd = new FormData();
        fd.append("file", file);
        const buildRes = await apiFetch<{ id: number }>(`/applications/${created.id}/builds`, {
          method: "POST",
          body: fd,
        });
        buildId = buildRes.id;
      }

      if (autoStartTest && created.projects?.length && (buildId || form.closed_testing_url)) {
        const job = await apiFetch<{ id: number }>("/testing/start", {
          method: "POST",
          body: JSON.stringify({
            project_id: created.projects[0].id,
            application_id: created.id,
            build_id: buildId,
          }),
        });
        addToast("Application created & real-device test job started", "success");
        router.push(`/monitoring?job=${job.id}`);
        return;
      }

      addToast("Application submitted and project created", "success");
      router.push(`/applications/${created.id}`);
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to submit application", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-3xl">
        <h1 className="text-2xl font-bold mb-1">Add New Android Application</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">
          Note: Entering a package name does not grant access to private Google Play closed testing tracks.
        </p>

        <form
          onSubmit={handleSubmit}
          className="space-y-4 p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)]"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Application Name *</label>
              <input
                required
                value={form.app_name}
                onChange={(e) => setForm({ ...form, app_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                placeholder="FocusNotes"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Android Package Name *</label>
              <input
                required
                value={form.package_name}
                onChange={(e) => setForm({ ...form, package_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm font-mono"
                placeholder="com.example.myapp"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Google Play Store URL</label>
              <input
                value={form.play_store_url}
                onChange={(e) => setForm({ ...form, play_store_url: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                placeholder="https://play.google.com/store/apps/details?id=com.example.myapp"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Closed Testing URL</label>
              <input
                value={form.closed_testing_url}
                onChange={(e) => handleClosedUrlChange(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                placeholder="https://play.google.com/apps/testing/com.example.myapp"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Version Name</label>
              <input
                value={form.version_name}
                onChange={(e) => setForm({ ...form, version_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                placeholder="1.0.0"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Testing Track</label>
              <select
                value={form.testing_track}
                onChange={(e) => setForm({ ...form, testing_track: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              >
                <option value="internal">Internal Testing</option>
                <option value="closed">Closed Testing</option>
                <option value="open">Open Testing</option>
                <option value="production">Pre-Production</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Upload APK or AAB Build</label>
            <input
              type="file"
              accept=".apk,.aab"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Application Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Test Instructions for Human Testers</label>
            <textarea
              rows={3}
              value={form.test_instructions}
              onChange={(e) => setForm({ ...form, test_instructions: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Test Account Username (optional)</label>
              <input
                value={form.test_username}
                onChange={(e) => setForm({ ...form, test_username: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Test Account Password (optional)</label>
              <input
                value={form.test_password}
                onChange={(e) => setForm({ ...form, test_password: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={autoStartTest}
              onChange={(e) => setAutoStartTest(e.target.checked)}
              className="rounded border-[var(--border)]"
            />
            <span>Automatically start real-device test job after creation (requires connected ADB device/emulator)</span>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2.5 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Submitting..." : "Create Application & Project"}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
