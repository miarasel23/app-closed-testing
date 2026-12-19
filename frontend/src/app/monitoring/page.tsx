"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { io } from "socket.io-client";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { StopCircle, RefreshCw } from "lucide-react";

interface JobItem {
  id: number;
  job_uid: string;
  application_id: number;
  status: string;
  current_test_case: string | null;
  progress_percent: number;
  started_at: string | null;
  ended_at: string | null;
  error_message: string | null;
}

export default function MonitoringPage() {
  const { addToast } = useToast();
  const [jobs, setJobs] = useState<JobItem[]>([]);

  const loadJobs = () => {
    apiFetch<JobItem[]>("/testing/jobs").then(setJobs).catch(() => {});
  };

  useEffect(() => {
    loadJobs();
    const socketUrl = process.env.NEXT_PUBLIC_SOCKET_URL || "http://localhost:8000";
    const socket = io(socketUrl, { transports: ["websocket", "polling"] });

    socket.on("test_job_update", (update: Partial<JobItem> & { job_id: number }) => {
      setJobs((prev) =>
        prev.map((j) => (j.id === update.job_id ? { ...j, ...update } : j))
      );
    });

    const interval = setInterval(loadJobs, 5000);
    return () => {
      clearInterval(interval);
      socket.disconnect();
    };
  }, []);

  const handleCancel = async (jobId: number) => {
    try {
      await apiFetch(`/testing/jobs/${jobId}/cancel`, { method: "POST" });
      addToast("Test job cancelled", "warning");
      loadJobs();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Cancel failed", "error");
    }
  };

  return (
    <AppShell>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Live Automated Testing Monitor</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Real-time Socket.IO status updates for queued and running Android test jobs.
          </p>
        </div>
        <button
          onClick={loadJobs}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm font-medium"
        >
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </div>

      <div className="space-y-4">
        {jobs.length === 0 ? (
          <div className="p-10 text-center rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text-muted)]">
            No automated testing jobs triggered yet.
          </div>
        ) : (
          jobs.map((job) => (
            <div key={job.id} className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div>
                  <p className="font-mono text-xs text-[var(--text-muted)]">Job UID: {job.job_uid}</p>
                  <p className="font-semibold text-sm mt-0.5">
                    {job.current_test_case || "Waiting for worker"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                      job.status === "passed"
                        ? "bg-[#16A36A]/10 text-[#16A36A]"
                        : job.status === "failed"
                        ? "bg-[#E5484D]/10 text-[#E5484D]"
                        : "bg-[#635BFF]/10 text-[#635BFF]"
                    }`}
                  >
                    {job.status.toUpperCase()}
                  </span>
                  {["pending", "queued", "running"].includes(job.status) && (
                    <button
                      onClick={() => handleCancel(job.id)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#E5484D]/10 text-[#E5484D] text-xs font-semibold"
                    >
                      <StopCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                  <Link href={`/reports/${job.id}`} className="text-xs font-semibold text-[#635BFF] hover:underline">
                    Report
                  </Link>
                </div>
              </div>
              <div className="w-full h-2 rounded-full bg-[var(--surface-muted)] overflow-hidden">
                <div
                  className="h-full bg-[#635BFF] transition-all duration-300"
                  style={{ width: `${job.progress_percent}%` }}
                />
              </div>
              {job.error_message && (
                <p className="text-xs text-[#E5484D] mt-2">{job.error_message}</p>
              )}
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
