import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, FlaskConical, Play, XCircle } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchEvaluations, runAblationStudy, runEvaluations } from "../services/api";
import { useApp } from "../context/AppContext";
import { formatDateTime } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";

export function EvaluationsPage() {
  const { addToast, theme } = useApp();
  const [history, setHistory] = useState([]);
  const [activeRun, setActiveRun] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [ablation, setAblation] = useState(null);
  const [runningAblation, setRunningAblation] = useState(false);
  const [error, setError] = useState("");
  const [groupFilter, setGroupFilter] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchEvaluations();
      const hist = res.history || [];
      setHistory(hist);
      setActiveRun((prev) => prev || res.latest || hist[0] || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleRun = async (suite) => {
    setRunning(true);
    try {
      const res = await runEvaluations(suite);
      addToast(`Completed ${suite}: ${res.passed_cases}/${res.total_cases} passed (${res.pass_rate}%).`, res.failed_cases === 0 ? "success" : "warning");
      setActiveRun(res);
      await load();
    } catch (err) {
      addToast(`Evaluation failed: ${err.message}`, "error");
    } finally {
      setRunning(false);
    }
  };

  const handleAblation = async () => {
    setRunningAblation(true);
    try {
      const res = await runAblationStudy("mandatory_15");
      setAblation(res);
      addToast(`Ablation complete: Hybrid RRF improved pass rate by +${res.delta_pass_rate}%.`, "success");
    } catch (err) {
      addToast(`Ablation failed: ${err.message}`, "error");
    } finally {
      setRunningAblation(false);
    }
  };

  const chartData = activeRun
    ? Object.entries(activeRun.group_scores || {}).map(([group, s]) => ({
        group: group.replace(/_/g, " "),
        rate: s.rate,
        passed: s.passed,
        total: s.total,
      }))
    : [];

  const filteredResults = (activeRun?.results || []).filter(
    (r) => !groupFilter || r.group === groupFilter
  );

  const axisColor = theme === "dark" ? "#71717a" : "#64748b";
  const gridColor = theme === "dark" ? "#27272a" : "#e2e8f0";

  return (
    <div className="space-y-5">
      <PageHeader
        title="Evaluations"
        description="Automated isolated test runner covering conflicting policies, multi-step tools, Chaos Mode, abstention, and prompt injections."
        actions={
          <>
            <button
              onClick={handleAblation}
              disabled={runningAblation}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300"
            >
              <FlaskConical className="h-3.5 w-3.5" /> {runningAblation ? "Comparing..." : "Run Ablation Study"}
            </button>
            <button
              onClick={() => handleRun("mandatory_15")}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              <Play className="h-3.5 w-3.5" /> {running ? "Running..." : "Run Mandatory 15"}
            </button>
            <button
              onClick={() => handleRun("extended_35")}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <FlaskConical className="h-3.5 w-3.5" /> {running ? "Running..." : "Run Extended 35"}
            </button>
          </>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}

      {ablation && (
        <Card className="p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">
                Ablation Study — Legacy BM25 vs. Hybrid BM25 + TF-IDF Vector (RRF)
              </h2>
              <p className="text-[11px] text-slate-500">
                Same 15-case isolated suite run on both retrieval setups.
              </p>
            </div>
            <span className="rounded-full bg-emerald-50 px-2.5 py-1 font-mono text-xs font-semibold text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
              Delta: {ablation.delta_pass_rate >= 0 ? "+" : ""}{ablation.delta_pass_rate}%
            </span>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
            {[ablation.baseline_legacy_bm25, ablation.hybrid_rrf].map((s) => (
              <div key={s.setup} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 dark:text-zinc-100">{s.label}</span>
                  <span className="font-mono text-sm font-bold text-indigo-600 dark:text-indigo-400">
                    {s.passed_cases}/{s.total_cases} ({s.pass_rate}%)
                  </span>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-1.5 text-[11px]">
                  {Object.entries(s.group_scores || {}).map(([g, gs]) => (
                    <div key={g} className="flex justify-between rounded bg-white px-2 py-1 dark:bg-zinc-900">
                      <span className="truncate text-slate-500">{g.replace(/_/g, " ")}</span>
                      <span className="font-mono font-medium">{gs.passed}/{gs.total}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-2 text-[10px] text-slate-400">
                  p50: {s.p50_ms} ms · p95: {s.p95_ms} ms · Avg tokens: {s.avg_tokens} · Avg cost: ${Number(s.avg_cost_usd || 0).toFixed(4)}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {loading && !activeRun ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />)}
        </div>
      ) : !activeRun ? (
        <EmptyState
          icon={FlaskConical}
          title="No evaluation runs yet"
          description="Click Run Mandatory 15 or Run Extended 35 to execute real isolated evaluations against the backend."
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
            <Card className="p-4">
              <div className="text-[11px] text-slate-500">Overall Pass Rate</div>
              <div className="mt-1 font-mono text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {activeRun.pass_rate}%
              </div>
              <div className="text-[10px] text-slate-400">{activeRun.suite}</div>
            </Card>
            <Card className="p-4">
              <div className="text-[11px] text-slate-500">Passed / Total</div>
              <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-zinc-50">
                {activeRun.passed_cases}/{activeRun.total_cases}
              </div>
              <div className="text-[10px] text-slate-400">{activeRun.failed_cases} failed</div>
            </Card>
            <Card className="p-4">
              <div className="text-[11px] text-slate-500">Avg Tokens / Cost</div>
              <div className="mt-1 font-mono text-xl font-bold text-slate-900 dark:text-zinc-50">
                {activeRun.avg_tokens || 0} <span className="text-xs font-normal text-slate-400">tok</span>
              </div>
              <div className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400">
                ${Number(activeRun.avg_cost_usd || 0).toFixed(4)} / ticket
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-[11px] text-slate-500">p50 / p95 Latency</div>
              <div className="mt-1 font-mono text-xl font-bold text-indigo-600 dark:text-indigo-400">
                {activeRun.p50_ms} / {activeRun.p95_ms} ms
              </div>
              <div className="text-[10px] text-slate-400">Total: {activeRun.duration_ms} ms</div>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="p-4 lg:col-span-2">
              <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-zinc-50">Group-wise Pass Rate (%)</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                    <XAxis dataKey="group" tick={{ fill: axisColor, fontSize: 10 }} axisLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: axisColor, fontSize: 10 }} axisLine={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: theme === "dark" ? "#18181b" : "#fff",
                        borderColor: gridColor,
                        borderRadius: 10,
                        fontSize: 12,
                      }}
                      formatter={(v, _n, p) => [`${v}% (${p.payload.passed}/${p.payload.total})`, "Pass Rate"]}
                    />
                    <Bar dataKey="rate" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-zinc-50">Execution History</h2>
              <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                {history.map((h) => (
                  <button
                    key={h.run_id}
                    onClick={() => setActiveRun(h)}
                    className={`w-full rounded-lg border p-2.5 text-left text-xs transition-colors ${
                      activeRun.run_id === h.run_id
                        ? "border-indigo-300 bg-indigo-50/70 dark:border-indigo-500/40 dark:bg-indigo-500/15"
                        : "border-slate-200 hover:bg-slate-50 dark:border-zinc-800 dark:hover:bg-zinc-800/50"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold">{h.run_id}</span>
                      <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                        {h.passed_cases}/{h.total_cases}
                      </span>
                    </div>
                    <div className="mt-0.5 flex justify-between text-[10px] text-slate-500">
                      <span>{h.suite}</span>
                      <span>{formatDateTime(h.created_at)}</span>
                    </div>
                  </button>
                ))}
              </div>
            </Card>
          </div>

          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 px-4 py-3 dark:border-zinc-800">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">
                Case Results ({filteredResults.length})
              </h2>
              <select
                value={groupFilter}
                onChange={(e) => setGroupFilter(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs dark:border-zinc-700 dark:bg-zinc-950"
              >
                <option value="">All Groups</option>
                {Object.keys(activeRun.group_scores || {}).map((g) => (
                  <option key={g} value={g}>{g.replace(/_/g, " ")}</option>
                ))}
              </select>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:bg-zinc-950/60 dark:text-zinc-400">
                  <tr>
                    <th className="px-4 py-2">ID</th>
                    <th className="px-4 py-2">Group</th>
                    <th className="px-4 py-2">Test Case</th>
                    <th className="px-4 py-2">Result</th>
                    <th className="px-4 py-2">Latency</th>
                    <th className="px-4 py-2">Detail / Failure Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                  {filteredResults.map((r) => (
                    <tr key={r.id}>
                      <td className="px-4 py-2.5 font-mono font-semibold text-slate-700 dark:text-zinc-300">{r.id}</td>
                      <td className="px-4 py-2.5"><StatusBadge value={r.group} /></td>
                      <td className="px-4 py-2.5 font-medium text-slate-900 dark:text-zinc-100">{r.title}</td>
                      <td className="px-4 py-2.5">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 font-medium text-emerald-600 dark:text-emerald-400">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 font-medium text-rose-600 dark:text-rose-400">
                            <XCircle className="h-3.5 w-3.5" /> Fail
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{r.duration_ms} ms</td>
                      <td className="max-w-md px-4 py-2.5 text-[11px] text-slate-600 dark:text-zinc-400">
                        {r.passed ? r.detail : <span className="text-rose-600 dark:text-rose-400">{r.failure_reason}</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
