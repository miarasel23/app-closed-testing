"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";

interface AppOption {
  id: number;
  app_name: string;
  package_name: string;
  projects: { id: number }[];
}

export default function NewCampaignPage() {
  const router = useRouter();
  const { addToast } = useToast();
  const [apps, setApps] = useState<AppOption[]>([]);
  const [selectedAppId, setSelectedAppId] = useState<number>(0);
  const [title, setTitle] = useState("");
  const [playTestingUrl, setPlayTestingUrl] = useState("");
  const [requiredTesterCount, setRequiredTesterCount] = useState(12);
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 16));
  const [endDate, setEndDate] = useState(() =>
    new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 16)
  );
  const [instructions, setInstructions] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch<AppOption[]>("/applications").then((list) => {
      setApps(list);
      if (list.length > 0) setSelectedAppId(list[0].id);
    });
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const app = apps.find((a) => a.id === selectedAppId);
    if (!app || !app.projects.length) {
      addToast("Please select a valid application first.", "error");
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ id: number }>("/campaigns", {
        method: "POST",
        body: JSON.stringify({
          project_id: app.projects[0].id,
          application_id: app.id,
          title,
          package_name: app.package_name,
          play_testing_url: playTestingUrl || null,
          start_date: new Date(startDate).toISOString(),
          end_date: new Date(endDate).toISOString(),
          required_tester_count: requiredTesterCount,
          testing_instructions: instructions || null,
        }),
      });
      addToast("Closed testing campaign created", "success");
      router.push(`/campaigns/${res.id}`);
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to create campaign", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-2xl">
        <h1 className="text-2xl font-bold mb-6">Create Closed Testing Campaign</h1>
        <form
          onSubmit={handleSubmit}
          className="space-y-4 p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)]"
        >
          <div>
            <label className="block text-sm font-medium mb-1">Application</label>
            <select
              value={selectedAppId}
              onChange={(e) => setSelectedAppId(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            >
              {apps.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.app_name} ({a.package_name})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Campaign Title</label>
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="14-Day Closed Beta Cohort"
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Google Play Testing URL</label>
            <input
              value={playTestingUrl}
              onChange={(e) => setPlayTestingUrl(e.target.value)}
              placeholder="https://play.google.com/apps/testing/com.example.app"
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Required Testers</label>
              <input
                type="number"
                min={1}
                value={requiredTesterCount}
                onChange={(e) => setRequiredTesterCount(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Start Date</label>
              <input
                type="datetime-local"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">End Date</label>
              <input
                type="datetime-local"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Testing Instructions</label>
            <textarea
              rows={3}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2.5 rounded-lg bg-[#635BFF] text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Creating..." : "Launch Campaign"}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
