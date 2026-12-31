import React, { useCallback, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  CheckCircle2,
  Cpu,
  Database,
  Play,
  Save,
  Server,
  ShieldAlert,
} from "lucide-react";
import { fetchSettings, runChaosScenario, updateSettings } from "../services/api";
import { useApp } from "../context/AppContext";
import { Card, ErrorBanner, PageHeader, Skeleton } from "../components/ui";

const settingsSchema = z.object({
  chaos_mode_enabled: z.boolean(),
  max_retry_attempts: z.coerce.number().int().min(1).max(5),
  retry_base_delay_ms: z.coerce.number().int().min(50).max(2000),
  auto_escalate_fraud: z.boolean(),
  theme_default: z.enum(["light", "dark"]),
  eval_suite_default: z.enum(["mandatory_15", "extended_35"]),
});

export function SettingsPage() {
  const { addToast, setTheme, refreshGlobalState } = useApp();
  const [env, setEnv] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [chaosReceipt, setChaosReceipt] = useState(null);
  const [runningChaos, setRunningChaos] = useState("");

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(settingsSchema),
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchSettings();
      setEnv(res.environment);
      reset(res.settings);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [reset]);

  useEffect(() => {
    load();
  }, [load]);

  const onSubmit = async (values) => {
    try {
      const res = await updateSettings(values);
      setEnv(res.environment);
      setTheme(values.theme_default);
      await refreshGlobalState();
      addToast("Settings saved and persisted to backend.", "success");
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  const triggerChaos = async (scenario) => {
    setRunningChaos(scenario);
    try {
      const res = await runChaosScenario(scenario);
      setChaosReceipt(res);
      addToast(
        scenario === "503"
          ? `Scenario A recovered after ${res.attempts_used} attempts.`
          : `Scenario B compensated shipment back to '${res.final_shipment_status}'.`,
        scenario === "503" ? "success" : "warning"
      );
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setRunningChaos("");
    }
  };

  if (loading && !env) return <Skeleton className="h-96" />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings & System Health"
        description="Configure Chaos Mode, retry policies, theme defaults, and inspect AI/database health without exposing API keys."
      />

      {/* Health Status Cards */}
      {env && (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
          <Card className="p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-900 dark:text-zinc-100">
              <Server className="h-4 w-4 text-emerald-500" /> Backend API
            </div>
            <div className="mt-2 flex items-center justify-between text-xs">
              <span className="text-slate-500">Version {env.app_version} ({env.app_env})</span>
              <span className="inline-flex items-center gap-1 font-medium text-emerald-600 dark:text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" /> Healthy
              </span>
            </div>
          </Card>

          <Card className="p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-900 dark:text-zinc-100">
              <Database className="h-4 w-4 text-indigo-500" /> Database
            </div>
            <div className="mt-2 flex items-center justify-between text-xs">
              <span className="text-slate-500">{env.database_backend}</span>
              <span className="inline-flex items-center gap-1 font-medium text-emerald-600 dark:text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" /> {env.database_healthy ? "Connected" : "Error"}
              </span>
            </div>
          </Card>

          <Card className="p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-900 dark:text-zinc-100">
              <Cpu className="h-4 w-4 text-violet-500" /> AI Model Engine
            </div>
            <div className="mt-2 text-xs text-slate-500">
              Provider: <b className="text-slate-800 dark:text-zinc-200">{env.llm?.provider}</b> · Model:{" "}
              <code className="font-mono text-[11px]">{env.llm?.model}</code>
            </div>
            <div className="mt-1 text-[10px] text-emerald-600 dark:text-emerald-400">
              Paid API key required: No (deterministic grounded fallback active)
            </div>
          </Card>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Application Settings Form */}
        <Card className="p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-900 dark:text-zinc-50">Operational Configuration</h2>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 text-xs">
            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-200 p-3 dark:border-zinc-800">
              <div>
                <div className="font-medium text-slate-900 dark:text-zinc-100">Chaos Mode (Global Default)</div>
                <div className="text-[11px] text-slate-500">Triggers real fault recovery on ORD-CHAOS-503 & ORD-CHAOS-PARTIAL</div>
              </div>
              <input type="checkbox" {...register("chaos_mode_enabled")} className="h-4 w-4 accent-indigo-600" />
            </label>

            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-200 p-3 dark:border-zinc-800">
              <div>
                <div className="font-medium text-slate-900 dark:text-zinc-100">Auto-Escalate Fraud Flags</div>
                <div className="text-[11px] text-slate-500">Enforces Trust & Safety routing per FR-01</div>
              </div>
              <input type="checkbox" {...register("auto_escalate_fraud")} className="h-4 w-4 accent-indigo-600" />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-medium text-slate-700 dark:text-zinc-300">Max Retry Attempts</label>
                <input type="number" {...register("max_retry_attempts")} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono dark:border-zinc-700 dark:bg-zinc-950" />
                {errors.max_retry_attempts && <p className="mt-1 text-[11px] text-rose-500">{errors.max_retry_attempts.message}</p>}
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-700 dark:text-zinc-300">Base Backoff (ms)</label>
                <input type="number" {...register("retry_base_delay_ms")} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono dark:border-zinc-700 dark:bg-zinc-950" />
                {errors.retry_base_delay_ms && <p className="mt-1 text-[11px] text-rose-500">{errors.retry_base_delay_ms.message}</p>}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-medium text-slate-700 dark:text-zinc-300">Default Theme</label>
                <select {...register("theme_default")} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950">
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-700 dark:text-zinc-300">Default Eval Suite</label>
                <select {...register("eval_suite_default")} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950">
                  <option value="mandatory_15">Mandatory 15</option>
                  <option value="extended_35">Extended 35</option>
                </select>
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" /> {isSubmitting ? "Saving..." : "Save Settings"}
            </button>
          </form>
        </Card>

        {/* Live Chaos Mode Test Harness */}
        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-rose-500" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Chaos Mode Live Harness</h2>
          </div>
          <p className="mb-4 text-xs text-slate-500 dark:text-zinc-400">
            Execute the two real backend fault-injection fixtures and inspect the recovery & compensation receipt directly.
          </p>

          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3 dark:border-zinc-800">
              <div>
                <div className="font-semibold text-slate-900 dark:text-zinc-100">Scenario A — ORD-CHAOS-503</div>
                <div className="text-[11px] text-slate-500">2x HTTP 503 → exponential backoff → recovers on attempt 3</div>
              </div>
              <button
                onClick={() => triggerChaos("503")}
                disabled={Boolean(runningChaos)}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300"
              >
                <Play className="h-3 w-3" /> {runningChaos === "503" ? "Running..." : "Trigger"}
              </button>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3 dark:border-zinc-800">
              <div>
                <div className="font-semibold text-slate-900 dark:text-zinc-100">Scenario B — ORD-CHAOS-PARTIAL</div>
                <div className="text-[11px] text-slate-500">Cancels shipment → 504 timeout → reconciles → reverts shipment</div>
              </div>
              <button
                onClick={() => triggerChaos("partial")}
                disabled={Boolean(runningChaos)}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50 dark:border-rose-500/30 dark:bg-rose-500/15 dark:text-rose-300"
              >
                <Play className="h-3 w-3" /> {runningChaos === "partial" ? "Running..." : "Trigger"}
              </button>
            </div>
          </div>

          {chaosReceipt && (
            <div className="mt-4">
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                Latest Execution Receipt
              </div>
              <pre className="max-h-56 overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-[10px] dark:border-zinc-800 dark:bg-zinc-950">
                {JSON.stringify(chaosReceipt, null, 2)}
              </pre>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
