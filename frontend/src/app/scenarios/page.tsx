"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { Plus, Trash2 } from "lucide-react";

interface StepDraft {
  step_order: number;
  action: string;
  target_selector: string;
  selector_type: string;
  input_value: string;
  expected_outcome: string;
  capture_screenshot: boolean;
}

interface ScenarioItem {
  id: number;
  application_id: number;
  name: string;
  starting_screen: string | null;
  expected_result: string | null;
  steps: StepDraft[];
}

export default function ScenariosPage() {
  const { addToast } = useToast();
  const [apps, setApps] = useState<{ id: number; app_name: string }[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [appId, setAppId] = useState<number>(0);
  const [name, setName] = useState("");
  const [startingScreen, setStartingScreen] = useState("");
  const [expectedResult, setExpectedResult] = useState("");
  const [steps, setSteps] = useState<StepDraft[]>([
    {
      step_order: 1,
      action: "tap",
      target_selector: "",
      selector_type: "id",
      input_value: "",
      expected_outcome: "",
      capture_screenshot: true,
    },
  ]);

  const load = () => {
    apiFetch<ScenarioItem[]>("/scenarios").then(setScenarios).catch(() => {});
  };

  useEffect(() => {
    apiFetch<{ id: number; app_name: string }[]>("/applications").then((a) => {
      setApps(a);
      if (a.length > 0) setAppId(a[0].id);
    });
    load();
  }, []);

  const addStep = () => {
    setSteps((prev) => [
      ...prev,
      {
        step_order: prev.length + 1,
        action: "tap",
        target_selector: "",
        selector_type: "id",
        input_value: "",
        expected_outcome: "",
        capture_screenshot: true,
      },
    ]);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!appId) {
      addToast("Submit an application first.", "error");
      return;
    }
    try {
      await apiFetch("/scenarios", {
        method: "POST",
        body: JSON.stringify({
          application_id: appId,
          name,
          starting_screen: startingScreen || null,
          expected_result: expectedResult || null,
          steps,
        }),
      });
      setName("");
      setStartingScreen("");
      setExpectedResult("");
      addToast("Test scenario saved", "success");
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to save scenario", "error");
    }
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/scenarios/${id}`, { method: "DELETE" });
    addToast("Scenario deleted", "success");
    load();
  };

  return (
    <AppShell>
      <h1 className="text-2xl font-bold mb-1">Test Scenario Builder</h1>
      <p className="text-sm text-[var(--text-muted)] mb-6">
        Define Appium UIAutomator2 test steps with explicit expected outcomes and per-step screenshots.
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleSave}
          className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4"
        >
          <h2 className="font-semibold text-base">Create New Scenario</h2>
          <div>
            <label className="block text-xs font-medium mb-1">Target Application</label>
            <select
              value={appId}
              onChange={(e) => setAppId(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            >
              {apps.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.app_name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Scenario name (e.g. User Login)"
              className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
            <input
              value={startingScreen}
              onChange={(e) => setStartingScreen(e.target.value)}
              placeholder="Starting screen (e.g. LoginActivity)"
              className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
            />
          </div>
          <input
            value={expectedResult}
            onChange={(e) => setExpectedResult(e.target.value)}
            placeholder="Overall expected result"
            className="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-sm"
          />

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold">Steps</span>
              <button type="button" onClick={addStep} className="text-xs text-[#635BFF] font-semibold inline-flex items-center gap-1">
                <Plus className="h-3.5 w-3.5" /> Add Step
              </button>
            </div>
            {steps.map((s, idx) => (
              <div key={idx} className="p-3 rounded-lg border border-[var(--border)] bg-[var(--bg)] grid grid-cols-2 gap-2 text-xs">
                <select
                  value={s.action}
                  onChange={(e) => {
                    const copy = [...steps];
                    copy[idx].action = e.target.value;
                    setSteps(copy);
                  }}
                  className="px-2 py-1.5 rounded border border-[var(--border)] bg-[var(--surface)]"
                >
                  <option value="tap">Tap</option>
                  <option value="input">Input Text</option>
                  <option value="assert_text">Assert Text</option>
                  <option value="scroll">Scroll</option>
                  <option value="back">Back</option>
                  <option value="wait">Wait</option>
                </select>
                <input
                  value={s.target_selector}
                  onChange={(e) => {
                    const copy = [...steps];
                    copy[idx].target_selector = e.target.value;
                    setSteps(copy);
                  }}
                  placeholder="Selector (id / text / xpath)"
                  className="px-2 py-1.5 rounded border border-[var(--border)] bg-[var(--surface)]"
                />
                <input
                  value={s.input_value}
                  onChange={(e) => {
                    const copy = [...steps];
                    copy[idx].input_value = e.target.value;
                    setSteps(copy);
                  }}
                  placeholder="Input value (if any)"
                  className="px-2 py-1.5 rounded border border-[var(--border)] bg-[var(--surface)]"
                />
                <input
                  value={s.expected_outcome}
                  onChange={(e) => {
                    const copy = [...steps];
                    copy[idx].expected_outcome = e.target.value;
                    setSteps(copy);
                  }}
                  placeholder="Expected outcome"
                  className="px-2 py-1.5 rounded border border-[var(--border)] bg-[var(--surface)]"
                />
              </div>
            ))}
          </div>

          <button type="submit" className="px-5 py-2 rounded-lg bg-[#635BFF] text-white text-sm font-semibold">
            Save Scenario
          </button>
        </form>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          <h2 className="font-semibold text-base mb-4">Saved Scenarios ({scenarios.length})</h2>
          {scenarios.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">No scenarios created yet.</p>
          ) : (
            <div className="space-y-3">
              {scenarios.map((sc) => (
                <div key={sc.id} className="p-3.5 rounded-lg border border-[var(--border)] bg-[var(--bg)]">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-sm">{sc.name}</h3>
                    <button onClick={() => handleDelete(sc.id)} className="text-[#E5484D] hover:opacity-80">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <p className="text-xs text-[var(--text-muted)] mt-1">
                    {sc.steps.length} step(s) • Start: {sc.starting_screen || "Launcher"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
