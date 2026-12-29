"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { CheckCircle2, Plus, Trash2 } from "lucide-react";

interface SubmissionResult {
  id: number;
  phone_number: string;
  package_names_json: string[];
  package_count: number;
  unit_price: number;
  total_price: number;
  status: string;
}

export default function SubmitAppPage() {
  const { addToast } = useToast();
  const [phoneNumber, setPhoneNumber] = useState("");
  const [packages, setPackages] = useState<string[]>([""]);
  const [unitPrice, setUnitPrice] = useState<number>(5);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<SubmissionResult | null>(null);

  useEffect(() => {
    apiFetch<{ price_per_package: number }>("/pricing", {}, null)
      .then((res) => setUnitPrice(res.price_per_package))
      .catch(() => {});
  }, []);

  const validCount = packages.filter((p) => p.trim().length > 0).length;
  const effectiveCount = Math.max(1, validCount || packages.length);
  const totalPrice = (effectiveCount * unitPrice).toFixed(2);

  const addPackageRow = () => setPackages((prev) => [...prev, ""]);
  const removePackageRow = (idx: number) =>
    setPackages((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev));

  const updatePackage = (idx: number, val: string) => {
    setPackages((prev) => prev.map((p, i) => (i === idx ? val : p)));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = packages.map((p) => p.trim()).filter(Boolean);
    if (cleaned.length === 0) {
      addToast("Please enter at least one package name", "warning");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch<SubmissionResult>(
        "/submissions",
        {
          method: "POST",
          body: JSON.stringify({ phone_number: phoneNumber, package_names: cleaned }),
        },
        null
      );
      setSubmitted(res);
      addToast("Submission received!", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Submission failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="max-w-4xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="font-bold text-lg flex items-center gap-2">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              AT
            </span>
            <span>App Package Submission</span>
          </Link>
          <div className="flex items-center gap-3 text-xs font-semibold">
            <Link href="/report" className="text-[#635BFF] hover:underline">
              Public Reports
            </Link>
            <Link href="/login" className="px-3 py-1.5 rounded-lg border border-[var(--border)]">
              Admin Login
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-xl mx-auto px-4 py-10">
        {submitted ? (
          <div className="p-6 rounded-2xl border border-[#16A36A]/40 bg-[var(--surface)] space-y-4 text-center">
            <CheckCircle2 className="h-12 w-12 text-[#16A36A] mx-auto" />
            <h1 className="text-xl font-bold">Submission Confirmed (#{submitted.id})</h1>
            <p className="text-sm text-[var(--text-muted)]">
              Phone: <strong>{submitted.phone_number}</strong> • Packages: <strong>{submitted.package_count}</strong> • Total Price: <strong>${submitted.total_price.toFixed(2)}</strong>
            </p>
            <div className="text-left p-3 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-xs font-mono space-y-1">
              {submitted.package_names_json.map((p, i) => (
                <div key={i}>{i + 1}. {p}</div>
              ))}
            </div>
            <button
              onClick={() => {
                setSubmitted(null);
                setPackages([""]);
                setPhoneNumber("");
              }}
              className="px-5 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
            >
              Submit Another
            </button>
          </div>
        ) : (
          <form
            onSubmit={handleSubmit}
            className="p-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] space-y-5 shadow-sm"
          >
            <div>
              <h1 className="text-xl font-bold">Submit Android Package(s)</h1>
              <p className="text-sm text-[var(--text-muted)]">
                Enter your phone number and one or more Android package names. Price scales automatically per package.
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium mb-1">Phone Number *</label>
              <input
                required
                value={phoneNumber}
                onChange={(e) => setPhoneNumber(e.target.value)}
                placeholder="+8801XXXXXXXXX"
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <label className="block text-sm font-medium">Android Package Name(s) *</label>
                <button
                  type="button"
                  onClick={addPackageRow}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#635BFF] hover:underline"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Another Package
                </button>
              </div>
              {packages.map((pkg, idx) => (
                <div key={idx} className="flex gap-2">
                  <input
                    required
                    value={pkg}
                    onChange={(e) => updatePackage(idx, e.target.value)}
                    placeholder={`com.example.app${idx + 1}`}
                    className="flex-1 px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm font-mono"
                  />
                  {packages.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removePackageRow(idx)}
                      className="p-2 rounded-lg border border-[var(--border)] text-[#E5484D] hover:bg-[#E5484D]/10"
                      title="Remove package"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-[#635BFF]/5 border border-[#635BFF]/30 flex items-center justify-between">
              <div className="text-xs text-[var(--text-muted)]">
                <p>Price per package: <strong className="text-[var(--text)]">${unitPrice.toFixed(2)}</strong></p>
                <p>Package count: <strong className="text-[var(--text)]">{effectiveCount}</strong></p>
              </div>
              <div className="text-right">
                <p className="text-xs text-[var(--text-muted)]">Total Price</p>
                <p className="text-2xl font-extrabold text-[#635BFF]">${totalPrice}</p>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold text-sm disabled:opacity-60"
            >
              {submitting ? "Submitting..." : `Submit (${effectiveCount} Package${effectiveCount > 1 ? "s" : ""} — $${totalPrice})`}
            </button>
          </form>
        )}
      </main>
    </div>
  );
}
