"use client";

import React, { useEffect, useMemo, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Copy, QrCode } from "lucide-react";

interface PairingResponse {
  code: string;
  expires_at: string;
  qr_payload: string;
}

export default function PairingPage() {
  const { addToast } = useToast();
  const [groups, setGroups] = useState<{ id: number; name: string }[]>([]);
  const [groupId, setGroupId] = useState<string>("");
  const [serverUrl, setServerUrl] = useState<string>(() => {
    const api = process.env.NEXT_PUBLIC_SOCKET_URL || "http://localhost:8001";
    return api;
  });
  const [pairing, setPairing] = useState<PairingResponse | null>(null);

  useEffect(() => {
    apiFetch<{ id: number; name: string }[]>("/groups").then(setGroups).catch(() => {});
  }, []);

  const generateCode = async () => {
    try {
      const res = await apiFetch<PairingResponse>("/pairing/create", {
        method: "POST",
        body: JSON.stringify({
          group_id: groupId ? Number(groupId) : null,
          expires_in_minutes: 15,
        }),
      });
      setPairing(res);
      addToast("QR & pairing code generated", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to generate code", "error");
    }
  };

  const qrValue = useMemo(() => {
    if (!pairing) return "";
    return JSON.stringify({
      server: serverUrl.trim().replace(/\/$/, ""),
      pairing_code: pairing.code,
    });
  }, [pairing, serverUrl]);

  return (
    <AppShell>
      <div className="max-w-2xl">
        <h1 className="text-2xl font-bold mb-1">Pair New Device via QR Code</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">
          Scan the QR code from the OmniControl Android app to automatically authorize and connect over Wi-Fi or mobile data.
        </p>

        <div className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Server URL (reachable by phone)</label>
              <input
                value={serverUrl}
                onChange={(e) => setServerUrl(e.target.value)}
                placeholder="http://192.168.0.100:8001"
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Assign to Group (Optional)</label>
              <select
                value={groupId}
                onChange={(e) => setGroupId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              >
                <option value="">No group</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            onClick={generateCode}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
          >
            <QrCode className="h-4 w-4" /> Generate QR Code &amp; Pairing Code
          </button>

          {pairing && (
            <div className="mt-6 p-6 rounded-xl border border-[#635BFF]/40 bg-[#635BFF]/5 flex flex-col md:flex-row items-center gap-6">
              <div className="p-4 rounded-xl bg-white shadow-sm shrink-0">
                <QRCodeSVG value={qrValue} size={200} level="M" />
              </div>
              <div className="space-y-3 flex-1 min-w-0">
                <p className="text-xs uppercase font-semibold text-[#635BFF]">6-Digit Pairing Code</p>
                <div className="flex items-center gap-3">
                  <span className="text-3xl font-mono font-extrabold tracking-widest">{pairing.code}</span>
                  <button
                    onClick={() => {
                      navigator.clipboard.writeText(pairing.code);
                      addToast("Pairing code copied", "success");
                    }}
                    className="p-2 rounded-lg border border-[var(--border)] bg-[var(--surface)]"
                  >
                    <Copy className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-xs text-[var(--text-muted)]">
                  Scan this QR code in the OmniControl Android app (or enter the code in the PC agent) to connect automatically.
                </p>
                <pre className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[11px] font-mono overflow-x-auto">
                  {qrValue}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
