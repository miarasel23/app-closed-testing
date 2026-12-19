"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/store/authStore";
import { useToast } from "@/components/ui/ToastProvider";

export default function RegisterPage() {
  const router = useRouter();
  const { setAuth } = useAuthStore();
  const { addToast } = useToast();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{
        user: AuthUser;
        tokens: { access_token: string; refresh_token: string };
      }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email, password, role: "operator" }),
      });
      setAuth(res.user, res.tokens.access_token, res.tokens.refresh_token);
      addToast("Operator account created", "success");
      router.push("/dashboard");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Registration failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] px-4">
      <div className="w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-sm">
        <h1 className="text-xl font-bold mb-1">Create OmniControl Account</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">Manage and control your authorized devices.</p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full Name"
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
          />
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
          />
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 8 chars)"
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
          />
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Creating..." : "Create Account"}
          </button>
        </form>
        <p className="mt-5 text-sm text-center text-[var(--text-muted)]">
          Already registered?{" "}
          <Link href="/login" className="text-[#635BFF] font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
