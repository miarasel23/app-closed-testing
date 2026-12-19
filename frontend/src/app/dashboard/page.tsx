"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { io } from "socket.io-client";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { Battery, Cast, FolderKanban, Globe, QrCode, Smartphone, Wifi, WifiOff } from "lucide-react";

interface Summary {
  total_registered_devices: number;
  online_devices: number;
  offline_devices: number;
  active_remote_sessions: number;
  total_groups: number;
  recent_commands_count: number;
}

interface DeviceItem {
  id: number;
  device_uid: string;
  device_name: string;
  device_type: string;
  model: string;
  os_version: string;
  ip_address: string | null;
  network_type: string | null;
  connection_status: string;
  battery_level: number | null;
  last_active_at: string | null;
}

interface LogItem {
  id: number;
  event_type: string;
  message: string;
  created_at: string;
}

export default function CentralDashboardPage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [logs, setLogs] = useState<LogItem[]>([]);

  const loadAll = () => {
    apiFetch<Summary>("/dashboard/summary").then(setSummary).catch(() => {});
    apiFetch<DeviceItem[]>("/devices").then(setDevices).catch(() => {});
    apiFetch<LogItem[]>("/logs?limit=8").then(setLogs).catch(() => {});
  };

  useEffect(() => {
    loadAll();
    const socket = io(process.env.NEXT_PUBLIC_SOCKET_URL || "http://localhost:8000", {
      transports: ["websocket", "polling"],
    });
    socket.on("device_status", () => loadAll());
    socket.on("device_telemetry", (t: Partial<DeviceItem> & { device_id: number }) => {
      setDevices((prev) => prev.map((d) => (d.id === t.device_id ? { ...d, ...t } : d)));
    });
    return () => {
      socket.disconnect();
    };
  }, []);

  const cards = [
    { label: "Total Registered Devices", value: summary?.total_registered_devices ?? 0, icon: Smartphone, color: "text-[#635BFF]" },
    { label: "Online Devices", value: summary?.online_devices ?? 0, icon: Wifi, color: "text-[#16A36A]" },
    { label: "Offline Devices", value: summary?.offline_devices ?? 0, icon: WifiOff, color: "text-[#E5484D]" },
    { label: "Active Remote Sessions", value: summary?.active_remote_sessions ?? 0, icon: Cast, color: "text-[#8B80F9]" },
    { label: "Device Groups", value: summary?.total_groups ?? 0, icon: FolderKanban, color: "text-[#F59E0B]" },
  ];

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">Central Device Control Dashboard</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Monitor authorized Android &amp; PC devices across all Wi-Fi and mobile networks.
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            href="/pairing"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-semibold"
          >
            <QrCode className="h-4 w-4" /> Pair Device
          </Link>
          <Link
            href="/control"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
          >
            <Cast className="h-4 w-4" /> Master Control
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex items-center justify-between">
              <div>
                <p className="text-xs text-[var(--text-muted)]">{c.label}</p>
                <p className="text-2xl font-bold mt-1">{c.value}</p>
              </div>
              <Icon className={`h-6 w-6 ${c.color}`} />
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <h2 className="font-semibold text-sm mb-3">Connected &amp; Registered Devices</h2>
          {devices.length === 0 ? (
            <div className="p-10 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text-muted)]">
              No devices paired yet. Go to <Link href="/pairing" className="text-[#635BFF] underline">Pair New Device</Link> to connect an Android phone or PC.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {devices.map((d) => (
                <div key={d.id} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="font-semibold text-sm">{d.device_name}</h3>
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        d.connection_status === "online"
                          ? "bg-[#16A36A]/10 text-[#16A36A]"
                          : "bg-[var(--surface-muted)] text-[var(--text-muted)]"
                      }`}
                    >
                      {d.connection_status}
                    </span>
                  </div>
                  <p className="text-xs text-[var(--text-muted)]">
                    {d.model} • {d.os_version} ({d.device_type})
                  </p>
                  <div className="mt-3 pt-3 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-muted)]">
                    <span className="inline-flex items-center gap-1">
                      <Globe className="h-3.5 w-3.5" /> {d.ip_address || "-"} ({d.network_type || "net"})
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Battery className="h-3.5 w-3.5" /> {d.battery_level !== null ? `${d.battery_level}%` : "-"}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-sm">Recent Activity Logs</h2>
            <Link href="/logs" className="text-xs text-[#635BFF] font-semibold hover:underline">
              View all
            </Link>
          </div>
          <div className="space-y-2.5 text-xs">
            {logs.length === 0 ? (
              <p className="text-[var(--text-muted)]">No activity recorded yet.</p>
            ) : (
              logs.map((l) => (
                <div key={l.id} className="p-2.5 rounded-lg bg-[var(--bg)] border border-[var(--border)]">
                  <p className="font-mono text-[11px] text-[#635BFF]">{l.event_type}</p>
                  <p className="mt-0.5">{l.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
