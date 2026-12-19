"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Check } from "lucide-react";

interface PlanItem {
  plan_code: string;
  name: string;
  price_monthly_usd: number;
  max_projects: number;
  max_monthly_jobs: number;
  max_testers_per_campaign: number;
  features: string[];
}

export default function PlansPage() {
  const { addToast } = useToast();
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [currentPlan, setCurrentPlan] = useState<string>("free");

  useEffect(() => {
    apiFetch<PlanItem[]>("/subscriptions/plans").then(setPlans).catch(() => {});
    apiFetch<{ plan_code: string }>("/subscriptions/me")
      .then((s) => setCurrentPlan(s.plan_code))
      .catch(() => {});
  }, []);

  const selectPlan = async (planCode: string) => {
    try {
      await apiFetch("/subscriptions/change", {
        method: "POST",
        body: JSON.stringify({ plan_code: planCode }),
      });
      setCurrentPlan(planCode);
      addToast(`Switched to ${planCode} plan`, "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to switch plan", "error");
    }
  };

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Subscription Plans</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Scale your Android testing projects, device capacity, and team access.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {plans.map((p) => {
          const active = currentPlan === p.plan_code;
          return (
            <div
              key={p.plan_code}
              className={`p-6 rounded-xl border bg-[var(--surface)] flex flex-col justify-between ${
                active ? "border-[#635BFF] ring-1 ring-[#635BFF]" : "border-[var(--border)]"
              }`}
            >
              <div>
                <h3 className="font-bold text-lg">{p.name}</h3>
                <p className="text-3xl font-extrabold mt-2">
                  ${p.price_monthly_usd}
                  <span className="text-xs font-normal text-[var(--text-muted)]">/mo</span>
                </p>
                <ul className="mt-4 space-y-2 text-sm">
                  {p.features.map((f) => (
                    <li key={f} className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-[#16A36A] shrink-0" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <button
                onClick={() => selectPlan(p.plan_code)}
                disabled={active}
                className={`mt-6 w-full py-2 rounded-lg text-sm font-semibold ${
                  active
                    ? "bg-[var(--surface-muted)] text-[var(--text-muted)] cursor-default"
                    : "bg-[#635BFF] hover:bg-[#5249F5] text-white"
                }`}
              >
                {active ? "Current Plan" : "Select Plan"}
              </button>
            </div>
          );
        })}
      </div>
    </AppShell>
  );
}
