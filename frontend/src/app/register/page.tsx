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
  const [role, setRole] = useState<"developer" | "tester">("developer");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [country, setCountry] = useState("United States");
  const [deviceModel, setDeviceModel] = useState("Pixel 8");
  const [androidVersion, setAndroidVersion] = useState("14");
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
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
          role,
          country,
          device_model: role === "tester" ? deviceModel : undefined,
          android_version: role === "tester" ? androidVersion : undefined,
        }),
      });
      setAuth(res.user, res.tokens.access_token, res.tokens.refresh_token);
      addToast("Account created successfully", "success");
      router.push("/dashboard");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Registration failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] px-4 py-10">
      <div className="w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-sm">
        <h1 className="text-xl font-bold mb-1">Create your AppTestHub account</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">
          Choose whether you are publishing Android apps or joining as a real human tester.
        </p>

        <div className="grid grid-cols-2 gap-2 mb-5">
          {(["developer", "tester"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRole(r)}
              className={`py-2 rounded-lg text-sm font-semibold border transition-colors ${
                role === r
                  ? "bg-[#635BFF] text-white border-[#635BFF]"
                  : "border-[var(--border)] text-[var(--text-muted)]"
              }`}
            >
              {r === "developer" ? "Developer" : "Human Tester"}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div>
            <label className="block text-sm font-medium mb-1">Full Name</label>
            <input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              placeholder="Alex Morgan"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              placeholder="alex@studio.dev"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Country</label>
            <input
              required
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          {role === "tester" && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-medium mb-1">Device Model</label>
                <input
                  required
                  value={deviceModel}
                  onChange={(e) => setDeviceModel(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Android Version</label>
                <input
                  required
                  value={androidVersion}
                  onChange={(e) => setAndroidVersion(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
                />
              </div>
            </div>
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Creating account..." : "Create Account"}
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
