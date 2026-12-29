"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";

interface SubmissionItem {
  id: number;
  phone_number: string;
  package_names_json: string[];
  package_count: number;
  unit_price: number;
  total_price: number;
  status: string;
  created_at: string;
}

export default function AdminSubmissionsPage() {
  const { addToast } = useToast();
  const [price, setPrice] = useState<string>("5");
  const [submissions, setSubmissions] = useState<SubmissionItem[]>([]);
  const [saving, setSaving] = useState(false);

  const load = () => {
    apiFetch<{ price_per_package: number }>("/pricing")
      .then((r) => setPrice(String(r.price_per_package)))
      .catch(() => {});
    apiFetch<SubmissionItem[]>("/submissions").then(setSubmissions).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const updatePrice = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiFetch<{ price_per_package: number }>("/admin/pricing", {
        method: "PUT",
        body: JSON.stringify({ price_per_package: Number(price) }),
      });
      setPrice(String(res.price_per_package));
      addToast(`Price per package updated to $${res.price_per_package.toFixed(2)}`, "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to update price", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Package Submissions &amp; Dynamic Pricing</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Set the price per Android package and view all public submissions.
      </p>

      <form
        onSubmit={updatePrice}
        className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] mb-6 flex flex-wrap items-end gap-4 max-w-lg"
      >
        <div className="flex-1 min-w-[180px]">
          <label className="block text-xs font-semibold mb-1">Price Per Package (USD)</label>
          <input
            type="number"
            step="0.01"
            min="0.01"
            required
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={saving}
          className="px-5 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold disabled:opacity-60"
        >
          {saving ? "Saving..." : "Save Price"}
        </button>
      </form>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
            <tr>
              <th className="py-3 px-4">ID</th>
              <th className="py-3 px-4">Phone Number</th>
              <th className="py-3 px-4">Package Names</th>
              <th className="py-3 px-4">Count</th>
              <th className="py-3 px-4">Unit Price</th>
              <th className="py-3 px-4">Total Price</th>
              <th className="py-3 px-4">Submitted</th>
            </tr>
          </thead>
          <tbody>
            {submissions.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[var(--text-muted)]">
                  No submissions yet.
                </td>
              </tr>
            ) : (
              submissions.map((s) => (
                <tr key={s.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4">#{s.id}</td>
                  <td className="py-3 px-4 font-medium">{s.phone_number}</td>
                  <td className="py-3 px-4 font-mono text-xs">{s.package_names_json.join(", ")}</td>
                  <td className="py-3 px-4">{s.package_count}</td>
                  <td className="py-3 px-4">${s.unit_price.toFixed(2)}</td>
                  <td className="py-3 px-4 font-bold text-[#16A36A]">${s.total_price.toFixed(2)}</td>
                  <td className="py-3 px-4 text-xs text-[var(--text-muted)]">
                    {new Date(s.created_at).toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
