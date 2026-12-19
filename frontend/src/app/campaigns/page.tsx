"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { Plus, Info } from "lucide-react";

interface CampaignItem {
  id: number;
  title: string;
  package_name: string;
  testing_track: string;
  required_tester_count: number;
  status: string;
  progress?: {
    required_testers: number;
    invited_testers: number;
    accepted_invitations: number;
    verified_opt_ins: number;
    feedback_submitted: number;
  };
}

export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<CampaignItem[]>([]);

  useEffect(() => {
    apiFetch<CampaignItem[]>("/campaigns").then(setCampaigns).catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div>
          <h1 className="text-2xl font-bold">Google Play Closed Testing Campaigns</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Manage real human tester invitations, verified opt-ins, and feedback deadlines.
          </p>
        </div>
        <Link
          href="/campaigns/new"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
        >
          <Plus className="h-4 w-4" /> Create Campaign
        </Link>
      </div>

      <div className="mb-6 p-4 rounded-xl border border-[#F59E0B]/40 bg-[#F59E0B]/10 flex items-start gap-3 text-sm">
        <Info className="h-5 w-5 text-[#F59E0B] shrink-0 mt-0.5" />
        <p>
          <strong>Google Play Policy Notice:</strong> Google Play Console remains the authoritative source
          for official closed testing eligibility and production release status. Invitation acceptance is
          tracked separately and never labeled as a verified Google Play opt-in.
        </p>
      </div>

      {campaigns.length === 0 ? (
        <div className="p-10 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text-muted)]">
          No closed testing campaigns yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {campaigns.map((c) => (
            <Link
              key={c.id}
              href={`/campaigns/${c.id}`}
              className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-[#635BFF] transition-colors block"
            >
              <div className="flex items-center justify-between mb-2">
                <h3 className="font-semibold text-base">{c.title}</h3>
                <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-[#16A36A]/10 text-[#16A36A]">
                  {c.status}
                </span>
              </div>
              <p className="text-xs font-mono text-[var(--text-muted)] mb-4">{c.package_name}</p>
              {c.progress && (
                <div className="grid grid-cols-5 gap-2 text-center pt-3 border-t border-[var(--border)] text-xs">
                  <div>
                    <p className="font-bold">{c.progress.required_testers}</p>
                    <p className="text-[var(--text-muted)]">Required</p>
                  </div>
                  <div>
                    <p className="font-bold">{c.progress.invited_testers}</p>
                    <p className="text-[var(--text-muted)]">Invited</p>
                  </div>
                  <div>
                    <p className="font-bold">{c.progress.accepted_invitations}</p>
                    <p className="text-[var(--text-muted)]">Accepted</p>
                  </div>
                  <div>
                    <p className="font-bold text-[#16A36A]">{c.progress.verified_opt_ins}</p>
                    <p className="text-[var(--text-muted)]">Verified</p>
                  </div>
                  <div>
                    <p className="font-bold">{c.progress.feedback_submitted}</p>
                    <p className="text-[var(--text-muted)]">Feedback</p>
                  </div>
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </AppShell>
  );
}
