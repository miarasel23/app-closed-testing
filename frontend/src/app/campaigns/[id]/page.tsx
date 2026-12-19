"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";

interface CampaignDetailResponse {
  campaign: {
    id: number;
    title: string;
    package_name: string;
    play_testing_url: string | null;
    required_tester_count: number;
    progress: {
      required_testers: number;
      invited_testers: number;
      accepted_invitations: number;
      verified_opt_ins: number;
      verified_installs: number;
      feedback_submitted: number;
    };
  };
  google_play_notice: string;
  participations: {
    id: number;
    tester_id: number;
    accepted_invitation: boolean;
    opted_in_verified: boolean;
    opt_in_verification_source: string | null;
    installed_verified: boolean;
    feedback_submitted: boolean;
  }[];
  feedbacks: {
    id: number;
    tester_id: number;
    rating: number;
    summary: string;
    detailed_feedback: string;
  }[];
}

export default function CampaignDetailPage() {
  const params = useParams();
  const { addToast } = useToast();
  const [data, setData] = useState<CampaignDetailResponse | null>(null);
  const [summary, setSummary] = useState("");
  const [details, setDetails] = useState("");

  const load = () => {
    apiFetch<CampaignDetailResponse>(`/campaigns/${params.id}`)
      .then(setData)
      .catch(() => {});
  };

  useEffect(() => {
    load();
  }, [params.id]);

  const handleJoin = async () => {
    try {
      await apiFetch(`/campaigns/${params.id}/respond?accept=true`, { method: "POST" });
      addToast("Invitation accepted", "success");
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Action failed", "error");
    }
  };

  const handleFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch(`/campaigns/${params.id}/feedback`, {
        method: "POST",
        body: JSON.stringify({
          rating: 5,
          summary,
          detailed_feedback: details,
        }),
      });
      setSummary("");
      setDetails("");
      addToast("Feedback submitted", "success");
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to submit feedback", "error");
    }
  };

  if (!data) {
    return (
      <AppShell>
        <div className="h-40 rounded-xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
      </AppShell>
    );
  }

  const { campaign, participations, feedbacks } = data;

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div>
          <h1 className="text-2xl font-bold">{campaign.title}</h1>
          <p className="text-sm font-mono text-[var(--text-muted)]">{campaign.package_name}</p>
        </div>
        <button
          onClick={handleJoin}
          className="px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
        >
          Accept &amp; Join Campaign
        </button>
      </div>

      <p className="text-xs p-3 rounded-lg bg-[#F59E0B]/10 border border-[#F59E0B]/30 mb-6">
        {data.google_play_notice}
      </p>

      <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mb-6">
        {[
          ["Required", campaign.progress.required_testers],
          ["Invited", campaign.progress.invited_testers],
          ["Accepted", campaign.progress.accepted_invitations],
          ["Verified Opt-Ins", campaign.progress.verified_opt_ins],
          ["Verified Installs", campaign.progress.verified_installs],
          ["Feedback", campaign.progress.feedback_submitted],
        ].map(([label, val]) => (
          <div key={String(label)} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
            <p className="text-xs text-[var(--text-muted)]">{label}</p>
            <p className="text-xl font-bold mt-1">{val}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-3">Tester Participation Matrix</h2>
          {participations.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">No testers have joined yet.</p>
          ) : (
            <table className="w-full text-xs text-left">
              <thead className="text-[var(--text-muted)] border-b border-[var(--border)]">
                <tr>
                  <th className="py-2">Tester ID</th>
                  <th className="py-2">Accepted</th>
                  <th className="py-2">Opt-In Verified</th>
                  <th className="py-2">Installed</th>
                  <th className="py-2">Feedback</th>
                </tr>
              </thead>
              <tbody>
                {participations.map((p) => (
                  <tr key={p.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="py-2">#{p.tester_id}</td>
                    <td className="py-2">{p.accepted_invitation ? "Yes" : "No"}</td>
                    <td className="py-2">{p.opted_in_verified ? "Verified" : "Pending"}</td>
                    <td className="py-2">{p.installed_verified ? "Verified" : "Pending"}</td>
                    <td className="py-2">{p.feedback_submitted ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-sm mb-3">Submit Tester Feedback</h2>
          <form onSubmit={handleFeedback} className="space-y-3 mb-5">
            <input
              required
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Summary (e.g. Login & offline mode verified)"
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
            <textarea
              required
              minLength={10}
              rows={3}
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              placeholder="Detailed testing observations..."
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#16A36A] text-white text-sm font-semibold">
              Submit Feedback
            </button>
          </form>

          <h3 className="font-semibold text-xs text-[var(--text-muted)] mb-2">Recent Feedback ({feedbacks.length})</h3>
          <div className="space-y-2">
            {feedbacks.map((f) => (
              <div key={f.id} className="p-3 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-xs">
                <p className="font-semibold">{f.summary}</p>
                <p className="text-[var(--text-muted)] mt-1">{f.detailed_feedback}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
