"use client";

import React, { useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";

export default function TesterProfilePage() {
  const { addToast } = useToast();
  const [country, setCountry] = useState("United States");
  const [deviceModel, setDeviceModel] = useState("Pixel 8");
  const [androidVersion, setAndroidVersion] = useState("14");
  const [availability, setAvailability] = useState("available");
  const [experience, setExperience] = useState("intermediate");

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/auth/profile/tester", {
        method: "PUT",
        body: JSON.stringify({
          country,
          device_model: deviceModel,
          android_version: androidVersion,
          availability,
          experience_level: experience,
        }),
      });
      addToast("Tester profile updated", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to update", "error");
    }
  };

  return (
    <AppShell>
      <div className="max-w-xl">
        <h1 className="text-2xl font-bold mb-1">Human Tester Profile</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">
          Keep your Android device details accurate so developers can match you to eligible closed tests.
        </p>
        <form
          onSubmit={handleSave}
          className="space-y-4 p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)]"
        >
          <div>
            <label className="block text-sm font-medium mb-1">Country</label>
            <input
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Device Model</label>
              <input
                value={deviceModel}
                onChange={(e) => setDeviceModel(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Android Version</label>
              <input
                value={androidVersion}
                onChange={(e) => setAndroidVersion(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Availability</label>
              <select
                value={availability}
                onChange={(e) => setAvailability(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              >
                <option value="available">Available</option>
                <option value="busy">Busy</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Experience Level</label>
              <select
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="expert">Expert QA</option>
              </select>
            </div>
          </div>
          <button type="submit" className="px-5 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold">
            Save Profile
          </button>
        </form>
      </div>
    </AppShell>
  );
}
