"use client";

import React, { useEffect, useMemo, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Copy, QrCode, Wifi } from "lucide-react";

interface PairingResponse {
  code: string;
  expires_at: string;
  qr_payload: string;
}

interface AdbQrResponse {
  qr_payload: string;
  service_name: string;
  expires_in_seconds: number;
}

export default function PairingPage() {
  const { addToast } = useToast();
  const [tab, setTab] = useState<"adb_qr" | "agent_qr">("adb_qr");
  const [groups, setGroups] = useState<{ id: number; name: string }[]>([]);
  const [groupId, setGroupId] = useState<string>("");
  const [serverUrl, setServerUrl] = useState<string>(
    process.env.NEXT_PUBLIC_SOCKET_URL || "http://localhost:8001"
  );
  const [pairing, setPairing] = useState<PairingResponse | null>(null);
  const [adbQr, setAdbQr] = useState<AdbQrResponse | null>(null);

  useEffect(() => {
    apiFetch<{ id: number; name: string }[]>("/groups").then(setGroups).catch(() => {});
    apiFetch<{ server_url: string }>("/pairing/server-info")
      .then((info) => {
        if (info.server_url) setServerUrl(info.server_url);
      })
      .catch(() => {});
  }, []);

  const generateAdbQr = async () => {
    try {
      const res = await apiFetch<AdbQrResponse>("/pairing/adb-qr", { method: "POST" });
      setAdbQr(res);
      addToast("Wireless Debugging QR ready — scan in Developer Options → Wireless debugging", "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to generate ADB QR", "error");
    }
  };

  const generateAgentCode = async () => {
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

  const agentQrValue = useMemo(() => {
    if (!pairing) return "";
    const cleanServer = serverUrl.trim().replace(/\/$/, "");
    const frontHost =
      typeof window !== "undefined"
        ? `${window.location.protocol}//${cleanServer.replace(/^https?:\/\//, "").split(":")[0]}:${window.location.port || "3000"}`
        : "http://localhost:3000";
    return `${frontHost}/pair?server=${encodeURIComponent(cleanServer)}&code=${encodeURIComponent(pairing.code)}`;
  }, [pairing, serverUrl]);

  return (
    <AppShell>
      <div className="max-w-2xl">
        <h1 className="text-2xl font-bold mb-1">Pair New Device via QR Code</h1>
        <p className="text-sm text-[var(--text-muted)] mb-6">
          Choose Android Wireless Debugging QR (system settings) or OmniControl Agent QR (any Wi-Fi / 4G/5G).
        </p>

        <div className="flex gap-2 mb-5">
          <button
            onClick={() => setTab("adb_qr")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold border ${
              tab === "adb_qr"
                ? "bg-[#635BFF] text-white border-[#635BFF]"
                : "bg-[var(--surface)] border-[var(--border)] text-[var(--text-muted)]"
            }`}
          >
            <Wifi className="h-4 w-4" /> Android Wireless Debugging QR
          </button>
          <button
            onClick={() => setTab("agent_qr")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold border ${
              tab === "agent_qr"
                ? "bg-[#635BFF] text-white border-[#635BFF]"
                : "bg-[var(--surface)] border-[var(--border)] text-[var(--text-muted)]"
            }`}
          >
            <QrCode className="h-4 w-4" /> OmniControl App / Remote QR
          </button>
        </div>

        {tab === "adb_qr" ? (
          <div className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
            <p className="text-sm text-[var(--text-muted)]">
              On your phone, open <strong>Developer options → Wireless debugging → Pair device with QR code</strong> and scan below. The system will pair and connect automatically.
            </p>
            <button
              onClick={generateAdbQr}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
            >
              <QrCode className="h-4 w-4" /> Generate Wireless Debugging QR
            </button>

            {adbQr && (
              <div className="mt-4 p-6 rounded-xl border border-[#635BFF]/40 bg-[#635BFF]/5 flex flex-col md:flex-row items-center gap-6">
                <div className="p-4 rounded-xl bg-white shadow-sm shrink-0">
                  <QRCodeSVG value={adbQr.qr_payload} size={210} level="M" />
                </div>
                <div className="space-y-2 text-xs">
                  <p className="font-semibold text-sm text-[#635BFF]">Listening for phone scan (120s)...</p>
                  <p className="text-[var(--text-muted)]">
                    Once you scan this in <strong>Wireless debugging → Pair device with QR code</strong>, your phone will automatically pair and appear online on Dashboard &amp; Master Control.
                  </p>
                  <pre className="p-2.5 rounded bg-[var(--surface)] border border-[var(--border)] font-mono break-all whitespace-pre-wrap">
                    {adbQr.qr_payload}
                  </pre>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium mb-1">Server URL (reachable by phone)</label>
                <input
                  value={serverUrl}
                  onChange={(e) => setServerUrl(e.target.value)}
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
              onClick={generateAgentCode}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
            >
              <QrCode className="h-4 w-4" /> Generate Remote QR &amp; Code
            </button>

            {pairing && (
              <div className="mt-4 p-6 rounded-xl border border-[#635BFF]/40 bg-[#635BFF]/5 flex flex-col md:flex-row items-center gap-6">
                <div className="p-4 rounded-xl bg-white shadow-sm shrink-0">
                  <QRCodeSVG value={agentQrValue} size={200} level="M" />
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
                    Scan with your phone Camera or OmniControl Android app to connect across any Wi-Fi or 4G/5G network.
                  </p>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
