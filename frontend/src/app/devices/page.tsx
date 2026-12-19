"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Plus, RefreshCw, ShieldOff, Trash2, Unplug, Upload } from "lucide-react";

interface GroupItem {
  id: number;
  name: string;
  description: string | null;
  color: string;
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
  group_id: number | null;
  is_authorized: boolean;
  accessibility_enabled: boolean;
  screen_capture_granted: boolean;
}

export default function DevicesAndGroupsPage() {
  const { addToast } = useToast();
  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [groups, setGroups] = useState<GroupItem[]>([]);
  const [groupName, setGroupName] = useState("");

  const load = () => {
    apiFetch<DeviceItem[]>("/devices").then(setDevices).catch(() => {});
    apiFetch<GroupItem[]>("/groups").then(setGroups).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const createGroup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!groupName.trim()) return;
    try {
      await apiFetch("/groups", { method: "POST", body: JSON.stringify({ name: groupName }) });
      setGroupName("");
      addToast("Device group created", "success");
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed", "error");
    }
  };

  const assignGroup = async (deviceId: number, groupId: number | null) => {
    await apiFetch(`/devices/${deviceId}`, {
      method: "PATCH",
      body: JSON.stringify({ group_id: groupId }),
    });
    addToast("Group updated", "success");
    load();
  };

  const disconnect = async (id: number) => {
    await apiFetch(`/devices/${id}/disconnect`, { method: "POST" });
    addToast("Device disconnected", "warning");
    load();
  };

  const revoke = async (id: number) => {
    await apiFetch(`/devices/${id}/revoke`, { method: "POST" });
    addToast("Device authorization revoked", "error");
    load();
  };

  const remove = async (id: number) => {
    await apiFetch(`/devices/${id}`, { method: "DELETE" });
    addToast("Device removed", "success");
    load();
  };

  const sendFile = async (deviceId: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await apiFetch(`/control/files/${deviceId}`, { method: "POST", body: fd });
      addToast(`File transfer requested for ${file.name}`, "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Transfer failed", "error");
    }
  };

  const syncAdb = async () => {
    try {
      const updated = await apiFetch<DeviceItem[]>("/devices/sync-adb", { method: "POST" });
      setDevices(updated);
      addToast(`Synced Wireless/USB ADB devices (${updated.length} total)`, "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Sync failed", "error");
    }
  };

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold mb-1">Devices &amp; Groups</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Organize devices into groups, transfer files with permission, or instantly disconnect/revoke access.
          </p>
        </div>
        <button
          onClick={syncAdb}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-semibold hover:bg-[var(--surface-muted)]"
        >
          <RefreshCw className="h-4 w-4" /> Auto-Connect Wireless ADB
        </button>
      </div>

      <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] mb-6">
        <form onSubmit={createGroup} className="flex flex-wrap gap-2 items-center">
          <input
            value={groupName}
            onChange={(e) => setGroupName(e.target.value)}
            placeholder="New group name (e.g. Office Androids)"
            className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm flex-1 min-w-[200px]"
          />
          <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold">
            <Plus className="h-4 w-4" /> Create Group
          </button>
        </form>
        {groups.length > 0 && (
          <div className="flex flex-wrap gap-2 mt-3">
            {groups.map((g) => (
              <span key={g.id} className="px-3 py-1 rounded-full text-xs font-semibold bg-[#635BFF]/10 text-[#635BFF]">
                {g.name}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border)] bg-[var(--surface-muted)]">
            <tr>
              <th className="py-3 px-4">Device</th>
              <th className="py-3 px-4">OS / Model</th>
              <th className="py-3 px-4">IP / Network</th>
              <th className="py-3 px-4">Battery</th>
              <th className="py-3 px-4">Group</th>
              <th className="py-3 px-4">Status</th>
              <th className="py-3 px-4">Actions</th>
            </tr>
          </thead>
          <tbody>
            {devices.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[var(--text-muted)]">
                  No devices registered yet.
                </td>
              </tr>
            ) : (
              devices.map((d) => (
                <tr key={d.id} className="border-b border-[var(--border)] last:border-0">
                  <td className="py-3 px-4">
                    <p className="font-semibold">{d.device_name}</p>
                    <p className="text-[11px] font-mono text-[var(--text-muted)]">{d.device_uid}</p>
                  </td>
                  <td className="py-3 px-4 text-xs">
                    {d.model} • {d.os_version}
                  </td>
                  <td className="py-3 px-4 text-xs">
                    {d.ip_address || "-"} ({d.network_type || "-"})
                  </td>
                  <td className="py-3 px-4 text-xs">
                    {d.battery_level !== null ? `${d.battery_level}%` : "-"}
                  </td>
                  <td className="py-3 px-4">
                    <select
                      value={d.group_id ?? ""}
                      onChange={(e) => assignGroup(d.id, e.target.value ? Number(e.target.value) : null)}
                      className="px-2 py-1 rounded border border-[var(--border)] bg-[var(--bg)] text-xs"
                    >
                      <option value="">Unassigned</option>
                      {groups.map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        d.connection_status === "online"
                          ? "bg-[#16A36A]/10 text-[#16A36A]"
                          : d.connection_status === "revoked"
                          ? "bg-[#E5484D]/10 text-[#E5484D]"
                          : "bg-[var(--surface-muted)] text-[var(--text-muted)]"
                      }`}
                    >
                      {d.connection_status}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      <label className="p-1.5 rounded hover:bg-[var(--surface-muted)] cursor-pointer" title="Send File">
                        <Upload className="h-4 w-4 text-[#635BFF]" />
                        <input type="file" onChange={(e) => sendFile(d.id, e)} className="hidden" />
                      </label>
                      <button onClick={() => disconnect(d.id)} className="p-1.5 rounded hover:bg-[var(--surface-muted)]" title="Disconnect">
                        <Unplug className="h-4 w-4 text-[#F59E0B]" />
                      </button>
                      <button onClick={() => revoke(d.id)} className="p-1.5 rounded hover:bg-[var(--surface-muted)]" title="Revoke Authorization">
                        <ShieldOff className="h-4 w-4 text-[#E5484D]" />
                      </button>
                      <button onClick={() => remove(d.id)} className="p-1.5 rounded hover:bg-[var(--surface-muted)]" title="Remove">
                        <Trash2 className="h-4 w-4 text-[var(--text-muted)]" />
                      </button>
                    </div>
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
