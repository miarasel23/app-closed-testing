"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";

interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
}

export default function AdminDashboardPage() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<AdminUser[]>("/admin/users")
      .then(setUsers)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Admin Dashboard</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Manage platform users, testing projects, testers, and execution monitoring.
      </p>

      {error ? (
        <div className="p-4 rounded-xl border border-[#E5484D]/40 bg-[#E5484D]/10 text-sm text-[#E5484D]">
          {error}
        </div>
      ) : (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
              <tr>
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Roles</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4">#{u.id}</td>
                  <td className="py-3 px-4 font-medium">{u.full_name}</td>
                  <td className="py-3 px-4">{u.email}</td>
                  <td className="py-3 px-4">{u.roles.join(", ")}</td>
                  <td className="py-3 px-4">{u.is_active ? "Active" : "Disabled"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
