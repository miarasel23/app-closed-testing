"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface SubscriptionInfo {
  plan_code: string;
  status: string;
  max_projects: number;
  max_monthly_jobs: number;
  max_testers_per_campaign: number;
  price_monthly_usd: number;
}

interface PaymentItem {
  id: number;
  amount_usd: number;
  currency: string;
  status: string;
  description: string | null;
  created_at: string;
}

export default function BillingPage() {
  const [sub, setSub] = useState<SubscriptionInfo | null>(null);
  const [payments, setPayments] = useState<PaymentItem[]>([]);

  useEffect(() => {
    apiFetch<SubscriptionInfo>("/subscriptions/me").then(setSub).catch(() => {});
    apiFetch<PaymentItem[]>("/billing/payments").then(setPayments).catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Billing &amp; Usage</h1>
          <p className="text-sm text-[var(--text-muted)]">Manage your subscription limits and payment history.</p>
        </div>
        <Link href="/plans" className="px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold">
          Change Plan
        </Link>
      </div>

      {sub && (
        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] mb-6 grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <p className="text-xs text-[var(--text-muted)]">Current Plan</p>
            <p className="text-lg font-bold capitalize">{sub.plan_code}</p>
          </div>
          <div>
            <p className="text-xs text-[var(--text-muted)]">Max Projects</p>
            <p className="text-lg font-bold">{sub.max_projects}</p>
          </div>
          <div>
            <p className="text-xs text-[var(--text-muted)]">Monthly Test Jobs</p>
            <p className="text-lg font-bold">{sub.max_monthly_jobs}</p>
          </div>
          <div>
            <p className="text-xs text-[var(--text-muted)]">Testers / Campaign</p>
            <p className="text-lg font-bold">{sub.max_testers_per_campaign}</p>
          </div>
        </div>
      )}

      <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
        <h2 className="font-semibold text-sm mb-3">Payment History</h2>
        {payments.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)]">No invoices or payments recorded.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {payments.map((p) => (
              <li key={p.id} className="flex justify-between py-2 border-b border-[var(--border)] last:border-0">
                <span>{p.description || "Subscription"}</span>
                <span className="font-semibold">
                  ${p.amount_usd} {p.currency} ({p.status})
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </AppShell>
  );
}
