"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { RefreshCw, Wifi } from "lucide-react";

interface DeviceItem {
  id: number;
  serial_number: string;
  device_name: string;
  device_type: string;
  model: string;
  android_version: string;
  screen_resolution: string | null;
  cpu_abi: string | null;
  status: string;
}

export default function DevicesPage() {
  const { addToast } = useToast();
  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [pairIpPort, setPairIpPort] = useState("");
  const [pairCode, setPairCode] = useState("");
  const [connectIpPort, setConnectIpPort] = useState("");

  const load = () => {
    apiFetch<DeviceItem[]>("/devices").then(setDevices).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const syncAdb = async () => {
    try {
      const updated = await apiFetch<DeviceItem[]>("/devices/sync-adb", { method: "POST" });
      setDevices(updated);
      addToast(`Synced ADB devices (${updated.length} total)`, "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "ADB sync failed", "error");
    }
  };

  const handlePair = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/devices/adb-pair", {
        method: "POST",
        body: JSON.stringify({ ip_port: pairIpPort, pairing_code: pairCode }),
      });
      addToast("Device paired! Now enter the Wireless Debugging IP:Port below to connect.", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Pairing failed", "error");
    }
  };

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const updated = await apiFetch<DeviceItem[]>("/devices/adb-connect", {
        method: "POST",
        body: JSON.stringify({ ip_port: connectIpPort }),
      });
      setDevices(updated);
      addToast("Wireless Android device connected & synced!", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Connection failed", "error");
    }
  };

  return (
    <AppShell>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Android Device Infrastructure</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Connected Android emulators and physical devices discovered via ADB.
          </p>
        </div>
        <button
          onClick={syncAdb}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
        >
          <RefreshCw className="h-4 w-4" /> Sync ADB Devices
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        <form onSubmit={handlePair} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Wifi className="h-4 w-4 text-[#635BFF]" />
            <span>1. First-Time Wireless Pair (Android 11+)</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              value={pairIpPort}
              onChange={(e) => setPairIpPort(e.target.value)}
              placeholder="Pairing IP:Port (192.168.0.105:37123)"
              className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs"
            />
            <input
              required
              value={pairCode}
              onChange={(e) => setPairCode(e.target.value)}
              placeholder="6-digit pairing code"
              className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs"
            />
          </div>
          <button type="submit" className="px-4 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs font-semibold hover:bg-[var(--surface-muted)]">
            Pair Device
          </button>
        </form>

        <form onSubmit={handleConnect} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Wifi className="h-4 w-4 text-[#16A36A]" />
            <span>2. Connect Wireless ADB Device</span>
          </div>
          <input
            required
            value={connectIpPort}
            onChange={(e) => setConnectIpPort(e.target.value)}
            placeholder="Wireless Debugging IP:Port (e.g. 192.168.0.105:41235)"
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs"
          />
          <button type="submit" className="px-4 py-1.5 rounded-lg bg-[#16A36A] text-white text-xs font-semibold">
            Connect &amp; Sync
          </button>
        </form>
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        {devices.length === 0 ? (
          <div className="p-10 text-center text-sm text-[var(--text-muted)]">
            No Android devices registered or connected via ADB.
          </div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
              <tr>
                <th className="py-3 px-4">Serial</th>
                <th className="py-3 px-4">Model</th>
                <th className="py-3 px-4">Type</th>
                <th className="py-3 px-4">Android</th>
                <th className="py-3 px-4">CPU ABI</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody>
              {devices.map((d) => (
                <tr key={d.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4 font-mono text-xs">{d.serial_number}</td>
                  <td className="py-3 px-4 font-medium">{d.model}</td>
                  <td className="py-3 px-4">{d.device_type}</td>
                  <td className="py-3 px-4">{d.android_version}</td>
                  <td className="py-3 px-4">{d.cpu_abi || "-"}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        d.status === "available"
                          ? "bg-[#16A36A]/10 text-[#16A36A]"
                          : "bg-[var(--surface-muted)] text-[var(--text-muted)]"
                      }`}
                    >
                      {d.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
