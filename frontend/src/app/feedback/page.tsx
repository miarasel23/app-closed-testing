"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface CampaignSummary {
  id: number;
  title: string;
  package_name: string;
  progress?: { feedback_submitted: number };
}

export default function FeedbackPage() {
  const [campaigns, setCampaigns] = useState<CampaignSummary[]>([]);

  useEffect(() => {
    apiFetch<CampaignSummary[]>("/campaigns").then(setCampaigns).catch(() => {});
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Tester Feedback Management</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Review real human tester feedback across your closed testing campaigns.
      </p>

      <div className="space-y-3">
        {campaigns.length === 0 ? (
          <div className="p-10 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text-muted)]">
            No campaigns available.
          </div>
        ) : (
          campaigns.map((c) => (
            <div
              key={c.id}
              className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between"
            >
              <div>
                <h3 className="font-semibold text-sm">{c.title}</h3>
                <p className="text-xs text-[var(--text-muted)]">
                  {c.package_name} • {c.progress?.feedback_submitted ?? 0} feedback submissions
                </p>
              </div>
              <Link href={`/campaigns/${c.id}`} className="text-sm font-semibold text-[#635BFF] hover:underline">
                Review Feedback
              </Link>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
