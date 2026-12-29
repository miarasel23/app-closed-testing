"use client";

import React, { useEffect, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  BookmarkPlus,
  Bot,
  Camera,
  Clipboard,
  Home,
  Layers,
  Maximize2,
  Minimize2,
  Package,
  Play,
  Send,
  Smartphone,
  Square,
  StopCircle,
  Trash2,
  Video,
} from "lucide-react";

interface DeviceItem {
  id: number;
  device_uid: string;
  device_name: string;
  model: string;
  os_version: string;
  connection_status: string;
  battery_level: number | null;
}

interface AutoCheckReport {
  package_name: string;
  total_target_devices: number;
  installed_count: number;
  checked_count: number;
  passed_count: number;
  failed_count: number;
  device_reports: {
    device_id: number;
    device_name: string;
    model: string;
    installed: boolean;
    launch_ok: boolean;
    ui_ok: boolean;
    stability_ok: boolean;
    crash_count: number;
    anr_count: number;
    status: string;
    detail: string;
  }[];
}

type ControlMode = "all" | "selected" | "single";

interface SavedPackageItem {
  id: number;
  package_name: string;
  source_url?: string | null;
  created_at: string;
  expires_at: string;
  days_remaining: number;
}

interface BatchSummaryItem {
  package_name: string;
  runs_target: number;
  passed_checks: number;
  failed_checks: number;
  uninstalled: boolean;
}

export default function MasterControlPage() {
  const { addToast } = useToast();
  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [mode, setMode] = useState<ControlMode>("all");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [masterId, setMasterId] = useState<number | null>(null);
  const [frames, setFrames] = useState<Record<number, string>>({});
  const [textInput, setTextInput] = useState("");
  const [packageInput, setPackageInput] = useState("");
  const [clipboardText, setClipboardText] = useState("");
  const [recording, setRecording] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [checkReport, setCheckReport] = useState<AutoCheckReport | null>(null);
  const [apkFile, setApkFile] = useState<File | null>(null);
  const [checkingApk, setCheckingApk] = useState(false);
  const [progress, setProgress] = useState<{ percent: number; stage: string } | null>(null);
  const [aiGoal, setAiGoal] = useState("Explore all screens, test buttons, and check for crashes");
  const [aiModel, setAiModel] = useState("qwen2.5:3b");
  const [aiOnline, setAiOnline] = useState<boolean | null>(null);
  const [aiRunning, setAiRunning] = useState(false);
  const [aiSteps, setAiSteps] = useState<{ step: number; action: string; thought: string }[]>([]);
  const [savedPackages, setSavedPackages] = useState<SavedPackageItem[]>([]);
  const [selectedSavedPackages, setSelectedSavedPackages] = useState<string[]>([]);
  const [batchRunsPerPkg, setBatchRunsPerPkg] = useState(15);
  const [uninstallAfterTest, setUninstallAfterTest] = useState(true);
  const [batchRunning, setBatchRunning] = useState(false);
  const [batchSummary, setBatchSummary] = useState<BatchSummaryItem[] | null>(null);
  const [playStorePrompt, setPlayStorePrompt] = useState<{ package_name: string } | null>(null);
  const [tappingInstall, setTappingInstall] = useState(false);
  const socketRef = useRef<Socket | null>(null);
  const dragStartRef = useRef<{ x: number; y: number } | null>(null);
  const lastPreparedRef = useRef<string>("");

  const loadDevices = () => {
    apiFetch<DeviceItem[]>("/devices")
      .then((list) => {
        setDevices(list);
        setMasterId((prev) => {
          if (prev && list.some((d) => d.id === prev && d.connection_status === "online")) return prev;
          const firstOnline = list.find((d) => d.connection_status === "online");
          return firstOnline ? firstOnline.id : list[0]?.id ?? null;
        });
        const onlineIds = list.filter((d) => d.connection_status === "online").map((d) => d.id);
        if (onlineIds.length > 0 && socketRef.current) {
          socketRef.current.emit("start_adb_stream", { device_ids: onlineIds });
        }
      })
      .catch(() => {});
  };

  const loadSavedPackages = () => {
    apiFetch<SavedPackageItem[]>("/saved-packages")
      .then((list) => setSavedPackages(list))
      .catch(() => {});
  };

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("omnicontrol_saved_pkg_input") : null;
    if (saved) setPackageInput(saved);
    loadSavedPackages();

    const socket = io(process.env.NEXT_PUBLIC_SOCKET_URL || "http://localhost:8001", {
      transports: ["websocket", "polling"],
    });
    socketRef.current = socket;

    socket.on("connect", () => loadDevices());
    socket.on("device_status", () => loadDevices());
    socket.on("screen_frame", (data: { device_id: number; frame_b64?: string }) => {
      if (data.frame_b64) {
        setFrames((prev) => ({ ...prev, [data.device_id]: data.frame_b64! }));
      }
    });
    socket.on("autocheck_progress", (p: { percent: number; stage: string }) => {
      setProgress(p);
    });
    socket.on("ai_agent_step", (s: { step: number; action: string; thought: string }) => {
      setAiSteps((prev) => [...prev, s]);
    });

    apiFetch<{ ollama_online: boolean; default_model: string }>("/ai-agent/status")
      .then((st) => {
        setAiOnline(st.ollama_online);
        if (st.default_model) setAiModel(st.default_model);
      })
      .catch(() => setAiOnline(false));

    loadDevices();
    return () => {
      socket.disconnect();
    };
  }, []);

  useEffect(() => {
    const onlineIds = devices.filter((d) => d.connection_status === "online").map((d) => d.id);
    if (onlineIds.length > 0 && socketRef.current) {
      socketRef.current.emit("start_adb_stream", { device_ids: onlineIds });
    }
  }, [masterId, devices]);

  useEffect(() => {
    const raw = packageInput.trim();
    const looksValid = /^[a-zA-Z0-9_]+\.[a-zA-Z0-9_.]+$/.test(raw) || raw.includes("play.google.com");
    const hasOnline = devices.some((d) => d.connection_status === "online");
    if (!looksValid || !hasOnline || raw === lastPreparedRef.current) return;

    const timer = setTimeout(async () => {
      lastPreparedRef.current = raw;
      try {
        const res = await apiFetch<{ package_name: string; any_not_installed: boolean }>(
          "/control/prepare-package",
          {
            method: "POST",
            body: JSON.stringify({
              package_name: raw,
              control_mode: mode,
              target_device_ids: targetIdsForDispatch(),
            }),
          }
        );
        if (res.any_not_installed) {
          setPlayStorePrompt({ package_name: res.package_name });
        } else {
          setPlayStorePrompt(null);
        }
      } catch {
        // ignore transient errors while typing
      }
    }, 700);
    return () => clearTimeout(timer);
  }, [packageInput, devices.length]);

  const handleTapInstall = async () => {
    setTappingInstall(true);
    try {
      const res = await apiFetch<{ tapped_count: number; total_devices: number }>("/control/tap-install", {
        method: "POST",
        body: JSON.stringify({
          control_mode: mode,
          target_device_ids: targetIdsForDispatch(),
        }),
      });
      if (res.tapped_count > 0) {
        addToast(`Tapped Install on ${res.tapped_count} device(s)`, "success");
      } else {
        addToast("Install button not found automatically — tap Install directly on the live screen", "warning");
      }
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Tap Install failed", "error");
    } finally {
      setTappingInstall(false);
    }
  };

  const targetIdsForDispatch = (): number[] => {
    if (mode === "all") return devices.filter((d) => d.connection_status === "online").map((d) => d.id);
    if (mode === "selected") return selectedIds;
    return masterId ? [masterId] : [];
  };

  const dispatchAction = async (actionType: string, payload: Record<string, unknown> = {}) => {
    const targets = targetIdsForDispatch();
    if (mode !== "all" && targets.length === 0) {
      addToast("Select at least one target device", "warning");
      return;
    }
    try {
      const res = await apiFetch<{
        dispatched_count: number;
        offline_device_ids: number[];
        check_report?: AutoCheckReport | null;
      }>(
        "/control/dispatch",
        {
          method: "POST",
          body: JSON.stringify({
            control_mode: mode,
            target_device_ids: targets,
            action_type: actionType,
            payload,
          }),
        }
      );
      if (res.check_report) {
        setCheckReport(res.check_report);
      }
      addToast(
        `Executed '${actionType}' on ${res.dispatched_count} online device(s)`,
        res.dispatched_count > 0 ? "success" : "warning"
      );
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Dispatch failed", "error");
    }
  };

  const handleRunAiAgent = async () => {
    if (!masterId || !packageInput) {
      addToast("Select a target device and enter a package name", "warning");
      return;
    }
    setAiRunning(true);
    setAiSteps([]);
    try {
      const res = await apiFetch<{ status: string; steps_executed: number; crash_count: number }>(
        "/ai-agent/run",
        {
          method: "POST",
          body: JSON.stringify({
            device_id: masterId,
            package_name: packageInput,
            goal: aiGoal,
            model: aiModel,
            max_steps: 12,
          }),
        }
      );
      addToast(`AI Agent finished: ${res.status} (${res.steps_executed} steps, ${res.crash_count} crashes)`, res.crash_count > 0 ? "error" : "success");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "AI Agent failed", "error");
    } finally {
      setAiRunning(false);
    }
  };

  const updatePackageInput = (val: string) => {
    setPackageInput(val);
    if (typeof window !== "undefined") {
      if (val) {
        localStorage.setItem("omnicontrol_saved_pkg_input", val);
      } else {
        localStorage.removeItem("omnicontrol_saved_pkg_input");
      }
    }
  };

  const handleSavePackage = async () => {
    if (!packageInput.trim()) {
      addToast("Enter a package name or Play Store URL first", "warning");
      return;
    }
    try {
      const saved = await apiFetch<SavedPackageItem>("/saved-packages", {
        method: "POST",
        body: JSON.stringify({ package_name: packageInput.trim() }),
      });
      addToast(`Saved ${saved.package_name} (expires in ${saved.days_remaining}d)`, "success");
      loadSavedPackages();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to save package", "error");
    }
  };

  const handleDeleteSavedPackage = async (id: number, pkgName: string) => {
    try {
      await apiFetch(`/saved-packages/${id}`, { method: "DELETE" });
      setSelectedSavedPackages((prev) => prev.filter((p) => p !== pkgName));
      loadSavedPackages();
      addToast(`Deleted ${pkgName}`, "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Delete failed", "error");
    }
  };

  const toggleSavedPackage = (pkgName: string) => {
    setSelectedSavedPackages((prev) =>
      prev.includes(pkgName) ? prev.filter((p) => p !== pkgName) : [...prev, pkgName]
    );
  };

  const handleRunBatch = async () => {
    if (selectedSavedPackages.length === 0) {
      addToast("Select at least one saved package", "warning");
      return;
    }
    if (batchRunsPerPkg < 15) {
      addToast("Minimum 15 runs per package required", "warning");
      return;
    }
    setBatchRunning(true);
    setBatchSummary(null);
    setProgress({ percent: 2, stage: `Starting batch (${selectedSavedPackages.length} packages x ${batchRunsPerPkg} runs)...` });
    try {
      const res = await apiFetch<{
        cancelled: boolean;
        packages_tested: number;
        runs_per_package: number;
        summaries: BatchSummaryItem[];
      }>("/control/batch-check", {
        method: "POST",
        body: JSON.stringify({
          package_names: selectedSavedPackages,
          runs_per_package: batchRunsPerPkg,
          uninstall_after_test: uninstallAfterTest,
          control_mode: mode,
          target_device_ids: targetIdsForDispatch(),
        }),
      });
      setBatchSummary(res.summaries);
      addToast(
        res.cancelled
          ? "Batch testing stopped"
          : `Batch complete: ${res.packages_tested} package(s) x ${res.runs_per_package} runs`,
        res.cancelled ? "warning" : "success"
      );
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Batch test failed", "error");
    } finally {
      setBatchRunning(false);
    }
  };

  const handleCancelBatch = async () => {
    try {
      await apiFetch("/control/batch-cancel", { method: "POST" });
      addToast("Stopping batch after current step...", "warning");
    } catch {
      // ignore
    }
  };

  const handleAutoCheck = async () => {
    if (apkFile) {
      setCheckingApk(true);
      setProgress({ percent: 10, stage: "Uploading APK to OmniControl..." });
      try {
        const fd = new FormData();
        fd.append("file", apkFile);
        fd.append("package_name", packageInput);
        fd.append("control_mode", mode);
        fd.append("target_device_ids", JSON.stringify(targetIdsForDispatch()));
        const res = await apiFetch<{
          dispatched_count: number;
          check_report?: AutoCheckReport | null;
        }>("/control/install-and-check", { method: "POST", body: fd });
        if (res.check_report) setCheckReport(res.check_report);
        setProgress({ percent: 100, stage: "Install & Auto-Check complete!" });
        addToast(`APK installed & checked on ${res.dispatched_count} device(s)`, "success");
      } catch (err: unknown) {
        setProgress(null);
        addToast(err instanceof Error ? err.message : "Auto-check failed", "error");
      } finally {
        setCheckingApk(false);
      }
      return;
    }
    if (packageInput) {
      setCheckingApk(true);
      setProgress({ percent: 25, stage: "Checking device / waiting for Play Store install (up to 60s)..." });
      try {
        await dispatchAction("check_app", { package_name: packageInput });
        setProgress({ percent: 100, stage: "Auto-Check finished!" });
      } finally {
        setCheckingApk(false);
      }
    }
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    dragStartRef.current = {
      x: (e.clientX - rect.left) / rect.width,
      y: (e.clientY - rect.top) / rect.height,
    };
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    const start = dragStartRef.current;
    dragStartRef.current = null;
    if (!start) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const endX = (e.clientX - rect.left) / rect.width;
    const endY = (e.clientY - rect.top) / rect.height;
    const dist = Math.hypot(endX - start.x, endY - start.y);

    if (dist > 0.04) {
      dispatchAction("swipe", {
        x1_norm: Number(start.x.toFixed(4)),
        y1_norm: Number(start.y.toFixed(4)),
        x2_norm: Number(endX.toFixed(4)),
        y2_norm: Number(endY.toFixed(4)),
      });
    } else {
      dispatchAction("tap", {
        x_norm: Number(endX.toFixed(4)),
        y_norm: Number(endY.toFixed(4)),
      });
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]));
  };

  const masterDevice = devices.find((d) => d.id === masterId);

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">Master &amp; Synchronized Multi-Device Control</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Actions performed on the master screen execute simultaneously across all selected devices.
          </p>
        </div>

        <div className="flex rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1 text-xs font-semibold">
          {(["all", "selected", "single"] as ControlMode[]).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`px-3 py-1.5 rounded-md capitalize transition-colors ${
                mode === m ? "bg-[#635BFF] text-white" : "text-[var(--text-muted)]"
              }`}
            >
              {m === "all" ? "All Devices" : m === "selected" ? "Selected Devices" : "Single Device"}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Master Interactive Screen */}
        <div
          className={
            fullscreen
              ? "fixed inset-0 z-50 bg-[var(--bg)] p-4 flex flex-col items-center justify-center"
              : "lg:col-span-5 p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex flex-col items-center"
          }
        >
          <div className="w-full flex items-center justify-between gap-2 mb-3">
            <span className="text-xs font-semibold uppercase text-[var(--text-muted)]">
              Master Control Surface ({mode.toUpperCase()})
            </span>
            <div className="flex items-center gap-2">
              <select
                value={masterId ?? ""}
                onChange={(e) => setMasterId(Number(e.target.value))}
                className="px-2 py-1 rounded border border-[var(--border)] bg-[var(--bg)] text-xs"
              >
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.device_name} ({d.connection_status})
                  </option>
                ))}
              </select>
              <button
                onClick={() => setFullscreen((f) => !f)}
                className="p-1.5 rounded border border-[var(--border)] hover:bg-[var(--surface-muted)]"
                title={fullscreen ? "Exit Fullscreen" : "Fullscreen"}
              >
                {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div
            onPointerDown={handlePointerDown}
            onPointerUp={handlePointerUp}
            className={`${
              fullscreen ? "h-[80vh] aspect-[9/20]" : "w-72 h-[540px]"
            } rounded-2xl border-2 border-[var(--border)] bg-black flex items-center justify-center overflow-hidden cursor-crosshair relative select-none touch-none`}
            title="Click to tap or drag to swipe simultaneously on target devices"
          >
            {masterId && frames[masterId] ? (
              <img
                src={`data:image/jpeg;base64,${frames[masterId]}`}
                alt="Live Master Screen"
                className="w-full h-full object-fill pointer-events-none"
              />
            ) : (
              <div className="text-center px-4 text-xs text-slate-400">
                <Smartphone className="h-8 w-8 mx-auto mb-2 opacity-60" />
                <p>{masterDevice ? masterDevice.device_name : "No device selected"}</p>
                <p className="mt-1 opacity-75">
                  Connecting live screen stream... Click or drag to control.
                </p>
              </div>
            )}
          </div>

          {/* Hardware Navigation */}
          {playStorePrompt && (
            <div className="w-full mt-3 p-3 rounded-lg border border-[#F59E0B]/40 bg-[#F59E0B]/10 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span>
                <strong>{playStorePrompt.package_name}</strong> is not installed. Google Play Store is open on screen — click <strong>Install</strong> on the screen or tap below:
              </span>
              <button
                onClick={handleTapInstall}
                disabled={tappingInstall}
                className="px-3 py-1 rounded-md bg-[#16A36A] text-white font-semibold disabled:opacity-50"
              >
                {tappingInstall ? "Tapping..." : "Tap Install"}
              </button>
            </div>
          )}
          <div className="flex items-center gap-3 mt-4">
            <button onClick={() => dispatchAction("back")} className="p-2.5 rounded-lg border border-[var(--border)] hover:bg-[var(--surface-muted)]" title="Back">
              <ArrowLeft className="h-4 w-4" />
            </button>
            <button onClick={() => dispatchAction("home")} className="p-2.5 rounded-lg border border-[var(--border)] hover:bg-[var(--surface-muted)]" title="Home">
              <Home className="h-4 w-4" />
            </button>
            <button onClick={() => dispatchAction("recents")} className="p-2.5 rounded-lg border border-[var(--border)] hover:bg-[var(--surface-muted)]" title="Recents">
              <Layers className="h-4 w-4" />
            </button>
            <button onClick={() => dispatchAction("screenshot")} className="p-2.5 rounded-lg border border-[var(--border)] hover:bg-[var(--surface-muted)]" title="Screenshot">
              <Camera className="h-4 w-4" />
            </button>
            <button
              onClick={() => {
                const next = !recording;
                setRecording(next);
                dispatchAction(next ? "record_start" : "record_stop");
              }}
              className={`p-2.5 rounded-lg border ${
                recording ? "border-[#E5484D] text-[#E5484D]" : "border-[var(--border)]"
              }`}
              title="Toggle Screen Recording"
            >
              {recording ? <Square className="h-4 w-4" /> : <Video className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Synchronized Actions & Device Grid */}
        <div className="lg:col-span-7 space-y-6">
          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
            <h2 className="font-semibold text-sm">Synchronized Input &amp; App Actions</h2>

            <div className="flex gap-2">
              <input
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder="Type text to send simultaneously..."
                className="flex-1 px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
              />
              <button
                onClick={() => {
                  if (textInput) {
                    dispatchAction("text", { text: textInput });
                    setTextInput("");
                  }
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold"
              >
                <Send className="h-4 w-4" /> Type
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              <button onClick={() => dispatchAction("swipe", { direction: "up" })} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-medium">
                <ArrowUp className="h-3.5 w-3.5" /> Scroll Down
              </button>
              <button onClick={() => dispatchAction("swipe", { direction: "down" })} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-medium">
                <ArrowDown className="h-3.5 w-3.5" /> Scroll Up
              </button>
              <button onClick={() => dispatchAction("swipe", { direction: "left" })} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-medium">
                <ArrowLeft className="h-3.5 w-3.5" /> Swipe Left
              </button>
              <button onClick={() => dispatchAction("swipe", { direction: "right" })} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-medium">
                <ArrowRight className="h-3.5 w-3.5" /> Swipe Right
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="flex flex-wrap gap-2">
                <input
                  value={packageInput}
                  onChange={(e) => updatePackageInput(e.target.value)}
                  placeholder="Package or Play Store URL (persists until cleared)"
                  className="flex-1 min-w-[160px] px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs font-mono"
                />
                {packageInput && (
                  <button
                    onClick={() => updatePackageInput("")}
                    title="Clear saved input"
                    className="px-2 py-1.5 rounded-lg border border-[var(--border)] text-xs text-[var(--text-muted)] hover:text-[#E5484D]"
                  >
                    ✕
                  </button>
                )}
                <button
                  onClick={handleSavePackage}
                  title="Save package for 60 days"
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#635BFF]/40 text-[#635BFF] text-xs font-semibold hover:bg-[#635BFF]/10"
                >
                  <BookmarkPlus className="h-3.5 w-3.5" /> Save
                </button>
                <label className="px-2.5 py-1.5 rounded-lg border border-[var(--border)] text-xs font-medium cursor-pointer hover:bg-[var(--surface-muted)]">
                  {apkFile ? apkFile.name.slice(0, 14) : "+ APK"}
                  <input
                    type="file"
                    accept=".apk"
                    onChange={(e) => setApkFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
                <button
                  onClick={() => packageInput && dispatchAction("launch_app", { package_name: packageInput })}
                  className="px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-semibold"
                >
                  Launch
                </button>
                <button
                  onClick={handleAutoCheck}
                  disabled={checkingApk}
                  className="px-3 py-1.5 rounded-lg bg-[#16A36A] text-white text-xs font-semibold disabled:opacity-60"
                >
                  {checkingApk ? "Installing..." : "Auto-Check"}
                </button>
              </div>

              <div className="flex gap-2">
                <input
                  value={clipboardText}
                  onChange={(e) => setClipboardText(e.target.value)}
                  placeholder="Sync clipboard text..."
                  className="flex-1 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs"
                />
                <button
                  onClick={() => clipboardText && dispatchAction("clipboard", { text: clipboardText })}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[var(--border)] text-xs font-semibold"
                >
                  <Clipboard className="h-3.5 w-3.5" /> Sync
                </button>
              </div>
            </div>
          </div>

          {/* Saved Packages & Multi-Package Batch Runner (15x each) */}
          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Package className="h-4 w-4 text-[#635BFF]" />
                <h2 className="font-semibold text-sm">Saved Packages &amp; Batch Runner (Min 15x / Package)</h2>
              </div>
              <span className="text-[11px] text-[var(--text-muted)]">Auto-deletes after 60 days</span>
            </div>

            {savedPackages.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No saved packages yet. Enter a package name above and click <strong>Save</strong> to store it for 60 days.
              </p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {savedPackages.map((pkg) => {
                  const checked = selectedSavedPackages.includes(pkg.package_name);
                  return (
                    <div
                      key={pkg.id}
                      className={`flex items-center justify-between gap-2 px-3 py-2 rounded-lg border text-xs ${
                        checked ? "border-[#635BFF] bg-[#635BFF]/5" : "border-[var(--border)] bg-[var(--bg)]"
                      }`}
                    >
                      <label className="flex items-center gap-2.5 flex-1 cursor-pointer min-w-0">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSavedPackage(pkg.package_name)}
                          className="rounded border-[var(--border)]"
                        />
                        <span
                          className="font-mono truncate"
                          onClick={(e) => {
                            e.preventDefault();
                            updatePackageInput(pkg.source_url || pkg.package_name);
                          }}
                          title="Click to load into input"
                        >
                          {pkg.package_name}
                        </span>
                      </label>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="px-2 py-0.5 rounded-full bg-[var(--surface-muted)] text-[10px] font-medium">
                          Expires in {pkg.days_remaining}d
                        </span>
                        <button
                          onClick={() => handleDeleteSavedPackage(pkg.id, pkg.package_name)}
                          className="p-1 rounded hover:bg-[#E5484D]/10 text-[var(--text-muted)] hover:text-[#E5484D]"
                          title="Delete saved package"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border)]">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <label className="flex items-center gap-1.5">
                  <span className="text-[var(--text-muted)]">Runs / Package:</span>
                  <input
                    type="number"
                    min={15}
                    max={100}
                    value={batchRunsPerPkg}
                    onChange={(e) => setBatchRunsPerPkg(Math.max(15, Number(e.target.value) || 15))}
                    className="w-16 px-2 py-1 rounded border border-[var(--border)] bg-[var(--bg)] font-mono text-xs"
                  />
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={uninstallAfterTest}
                    onChange={(e) => setUninstallAfterTest(e.target.checked)}
                  />
                  <span>Uninstall app after test</span>
                </label>
              </div>
              <div className="flex items-center gap-2">
                {batchRunning && (
                  <button
                    onClick={handleCancelBatch}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#E5484D] text-white text-xs font-semibold"
                  >
                    <StopCircle className="h-3.5 w-3.5" /> Stop Batch
                  </button>
                )}
                <button
                  onClick={handleRunBatch}
                  disabled={batchRunning || selectedSavedPackages.length === 0}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#635BFF] text-white text-xs font-semibold disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" />
                  {batchRunning
                    ? "Running Batch..."
                    : `Run Batch (${selectedSavedPackages.length} x ${batchRunsPerPkg})`}
                </button>
              </div>
            </div>

            {batchSummary && (
              <div className="p-3 rounded-lg bg-[var(--bg)] border border-[var(--border)] space-y-1.5 text-xs">
                <div className="font-semibold">Batch Summary</div>
                {batchSummary.map((s) => (
                  <div key={s.package_name} className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono">{s.package_name}</span>
                    <div className="flex gap-3">
                      <span className="text-[#16A36A]">Passed: {s.passed_checks}</span>
                      <span className="text-[#E5484D]">Failed: {s.failed_checks}</span>
                      <span className="text-[var(--text-muted)]">
                        {s.uninstalled ? "Uninstalled" : "Kept installed"}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Live Auto-Check Progress Bar */}
          {progress && (
            <div className="p-4 rounded-xl border border-[#635BFF]/40 bg-[var(--surface)] space-y-2">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span>{progress.stage}</span>
                <span>{progress.percent}%</span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-[var(--surface-muted)] overflow-hidden">
                <div
                  className="h-full bg-[#635BFF] transition-all duration-300"
                  style={{ width: `${progress.percent}%` }}
                />
              </div>
            </div>
          )}

          {/* Auto-Check Verification Report */}
          {checkReport && (
            <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-sm">Auto-Check Functional Report</h2>
                  <p className="text-xs font-mono text-[var(--text-muted)]">{checkReport.package_name}</p>
                </div>
                <div className="flex gap-3 text-xs font-semibold">
                  <span>Targets: {checkReport.total_target_devices}</span>
                  <span className="text-[#635BFF]">Installed: {checkReport.installed_count}</span>
                  <span className="text-[#16A36A]">Passed: {checkReport.passed_count}</span>
                  <span className="text-[#E5484D]">Failed: {checkReport.failed_count}</span>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="text-[var(--text-muted)] border-b border-[var(--border)]">
                    <tr>
                      <th className="py-2 pr-3">Device</th>
                      <th className="py-2 pr-3">Installed</th>
                      <th className="py-2 pr-3">Launch</th>
                      <th className="py-2 pr-3">UI Functions</th>
                      <th className="py-2 pr-3">Stability</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {checkReport.device_reports.map((r) => (
                      <tr key={r.device_id} className="border-b border-[var(--border)] last:border-0">
                        <td className="py-2 pr-3 font-medium">{r.device_name}</td>
                        <td className="py-2 pr-3">{r.installed ? "Yes" : "No"}</td>
                        <td className="py-2 pr-3">{r.launch_ok ? "OK" : "Fail"}</td>
                        <td className="py-2 pr-3">{r.ui_ok ? "OK" : "Fail"}</td>
                        <td className="py-2 pr-3">{r.stability_ok ? "No Crash" : `${r.crash_count} Crash`}</td>
                        <td className="py-2">
                          <span
                            className={`px-2 py-0.5 rounded-full font-semibold ${
                              r.status === "passed"
                                ? "bg-[#16A36A]/10 text-[#16A36A]"
                                : "bg-[#E5484D]/10 text-[#E5484D]"
                            }`}
                          >
                            {r.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* AI Mobile QA Agent Panel */}
          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-sm">
                <Bot className="h-4 w-4 text-[#635BFF]" />
                <span>AI Mobile QA Agent (Small Local LLM)</span>
              </div>
              <span
                className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                  aiOnline ? "bg-[#16A36A]/10 text-[#16A36A]" : "bg-[#F59E0B]/10 text-[#F59E0B]"
                }`}
              >
                {aiOnline ? "Ollama Online" : "Ollama Offline"}
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              <input
                value={aiGoal}
                onChange={(e) => setAiGoal(e.target.value)}
                placeholder="Testing goal (e.g. Test calculator operations & verify results)"
                className="flex-1 min-w-[200px] px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs"
              />
              <input
                value={aiModel}
                onChange={(e) => setAiModel(e.target.value)}
                className="w-32 px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-xs font-mono"
              />
              <button
                onClick={handleRunAiAgent}
                disabled={aiRunning}
                className="px-4 py-1.5 rounded-lg bg-[#635BFF] text-white text-xs font-semibold disabled:opacity-60"
              >
                {aiRunning ? "AI Testing..." : "Run AI Agent"}
              </button>
            </div>
            {!aiOnline && (
              <p className="text-[11px] text-[var(--text-muted)]">
                Start local small model: <code>brew install ollama &amp;&amp; ollama serve &amp;&amp; ollama pull qwen2.5:3b</code>
              </p>
            )}
            {aiSteps.length > 0 && (
              <div className="max-h-40 overflow-y-auto space-y-1.5 pt-2 border-t border-[var(--border)] text-xs">
                {aiSteps.map((s) => (
                  <div key={s.step} className="p-2 rounded bg-[var(--bg)] border border-[var(--border)]">
                    <span className="font-semibold text-[#635BFF]">Step {s.step} ({s.action}): </span>
                    <span className="text-[var(--text-muted)]">{s.thought}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Live Multi-Device Screen Grid */}
          <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
            <h2 className="font-semibold text-sm mb-3">
              Target Devices ({mode === "all" ? "All Online" : `${selectedIds.length} Selected`})
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {devices.map((d) => {
                const isSelected = selectedIds.includes(d.id);
                return (
                  <div
                    key={d.id}
                    onClick={() => mode === "selected" && toggleSelect(d.id)}
                    className={`p-3 rounded-xl border transition-colors ${
                      mode === "selected" ? "cursor-pointer" : ""
                    } ${
                      isSelected && mode === "selected"
                        ? "border-[#635BFF] bg-[#635BFF]/5"
                        : "border-[var(--border)] bg-[var(--bg)]"
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs mb-2">
                      <span className="font-semibold truncate">{d.device_name}</span>
                      <span
                        className={`h-2 w-2 rounded-full ${
                          d.connection_status === "online" ? "bg-[#16A36A]" : "bg-slate-400"
                        }`}
                      />
                    </div>
                    <div className="h-28 rounded-lg bg-black/80 flex items-center justify-center overflow-hidden">
                      {frames[d.id] ? (
                        <img
                          src={`data:image/jpeg;base64,${frames[d.id]}`}
                          alt={d.device_name}
                          className="w-full h-full object-contain"
                        />
                      ) : (
                        <span className="text-[10px] text-slate-400">{d.model}</span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
