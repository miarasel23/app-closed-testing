"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Smartphone } from "lucide-react";

function PairContent() {
  const params = useSearchParams();
  const server = params.get("server") || "";
  const code = params.get("code") || "";
  const [deviceName, setDeviceName] = useState("My Mobile Phone");
  const [status, setStatus] = useState<"idle" | "authorizing" | "connected" | "error">("idle");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (typeof navigator !== "undefined" && navigator.userAgent) {
      if (/Android/i.test(navigator.userAgent)) setDeviceName("Android Phone");
      else if (/iPhone|iPad/i.test(navigator.userAgent)) setDeviceName("iOS Device");
    }
  }, []);

  const authorizeNow = async () => {
    if (!server || !code) {
      setStatus("error");
      setMessage("Missing server URL or pairing code.");
      return;
    }
    setStatus("authorizing");
    try {
      const uid =
        localStorage.getItem("omnicontrol_mobile_uid") ||
        `mobile-${Math.random().toString(36).slice(2, 12)}`;
      localStorage.setItem("omnicontrol_mobile_uid", uid);

      const resp = await fetch(`${server.replace(/\/$/, "")}/api/pairing/authorize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pairing_code: code,
          device_uid: uid,
          device_name: deviceName,
          device_type: "android",
          model: navigator.platform || "Mobile Browser",
          os_version: /Android/i.test(navigator.userAgent) ? "Android" : "Mobile",
          network_type: "wifi",
          screen_width: window.screen.width,
          screen_height: window.screen.height,
          accessibility_enabled: false,
          screen_capture_granted: false,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Authorization failed");

      setStatus("connected");
      setMessage(`Authorized! Device ID: ${data.device_uid}`);

      // Keep live WebSocket connection open while this tab is open
      const ws = new WebSocket(data.ws_url);
      ws.onopen = () => {
        ws.send(
          JSON.stringify({
            type: "telemetry",
            network_type: "wifi",
            screen_width: window.screen.width,
            screen_height: window.screen.height,
          })
        );
      };
    } catch (err: unknown) {
      setStatus("error");
      setMessage(err instanceof Error ? err.message : "Failed to connect");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] px-4">
      <div className="w-full max-w-md p-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] space-y-4 text-center">
        <div className="h-12 w-12 rounded-xl bg-[#635BFF]/10 text-[#635BFF] flex items-center justify-center mx-auto">
          <Smartphone className="h-6 w-6" />
        </div>
        <h1 className="text-xl font-bold">Pair Device with OmniControl</h1>
        <p className="text-xs text-[var(--text-muted)] font-mono break-all">
          Code: <strong>{code || "-"}</strong> • Server: {server || "-"}
        </p>

        <input
          value={deviceName}
          onChange={(e) => setDeviceName(e.target.value)}
          placeholder="Device Name"
          className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
        />

        {status === "connected" ? (
          <div className="p-4 rounded-xl bg-[#16A36A]/10 text-[#16A36A] text-sm font-semibold flex items-center justify-center gap-2">
            <CheckCircle2 className="h-5 w-5" />
            <span>{message}</span>
          </div>
        ) : (
          <button
            onClick={authorizeNow}
            disabled={status === "authorizing"}
            className="w-full py-2.5 rounded-lg bg-[#635BFF] text-white font-semibold text-sm disabled:opacity-60"
          >
            {status === "authorizing" ? "Connecting..." : "Authorize & Connect This Device"}
          </button>
        )}

        {status === "error" && <p className="text-xs text-[#E5484D]">{message}</p>}
      </div>
    </div>
  );
}

export default function MobilePairPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-sm">Loading...</div>}>
      <PairContent />
    </Suspense>
  );
}
