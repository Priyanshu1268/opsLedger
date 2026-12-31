import React, { useCallback, useEffect, useState } from "react";
import { Activity, CheckCircle2, Clock, Search, Wrench } from "lucide-react";
import { fetchTraces } from "../services/api";
import { formatDateTime } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";

export function TracesPage() {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchTraces({ search, status, limit: 80 });
      setItems(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, status]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Agent Execution Traces"
        description="Structured observability of tool calls, retrieval scores, retries, grounding verification, and escalations (zero private chain-of-thought exposed)."
      />

      <Card className="p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search trace ID, session, order ID, or prompt..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
            />
          </div>
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Statuses</option>
            <option value="success">Success</option>
            <option value="escalated">Escalated</option>
            <option value="blocked">Blocked</option>
            <option value="failed">Failed</option>
          </select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Activity}
              title="No execution traces yet"
              description="Send a message in the AI Support Workspace to record live agent execution traces here."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">Trace ID</th>
                  <th className="px-4 py-2.5">User Request</th>
                  <th className="px-4 py-2.5">Order</th>
                  <th className="px-4 py-2.5">Tools / Retries</th>
                  <th className="px-4 py-2.5">Tokens / Cost</th>
                  <th className="px-4 py-2.5">Latency</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {items.map((t) => (
                  <tr key={t.trace_id} onClick={() => setSelected(t)} className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50">
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-700 dark:text-indigo-400">{t.trace_id}</td>
                    <td className="max-w-xs truncate px-4 py-3 text-slate-700 dark:text-zinc-300">{t.user_request}</td>
                    <td className="px-4 py-3 font-mono">{t.order_id || "—"}</td>
                    <td className="px-4 py-3 font-mono text-[11px]">{t.tool_calls?.length || 0} / {t.retry_attempts}</td>
                    <td className="px-4 py-3 font-mono text-[11px]">{t.total_tokens || 0} / ${Number(t.cost_usd || 0).toFixed(4)}</td>
                    <td className="px-4 py-3 font-mono text-[11px]">{t.duration_ms} ms</td>
                    <td className="px-4 py-3"><StatusBadge value={t.status} /></td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(t.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? `Trace ${selected.trace_id}` : ""}
        subtitle={selected ? `Session: ${selected.session_id} · ${selected.duration_ms} ms` : ""}
        width="max-w-2xl"
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div className="mb-1 flex items-center justify-between">
                <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">User Request</span>
                <StatusBadge value={selected.status} />
              </div>
              <p className="text-slate-900 dark:text-zinc-100">{selected.user_request}</p>
              {selected.escalation_reason && (
                <div className="mt-2 font-mono text-[11px] text-rose-600 dark:text-rose-400">
                  Escalation reason: {selected.escalation_reason}
                </div>
              )}
            </div>

            {selected.grounding && (
              <div className="flex flex-wrap items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50/60 px-3.5 py-2.5 text-[11px] text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-200">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>Grounding Score: <b>{Math.round((selected.grounding.score ?? 1) * 100)}%</b></span>
                <span>Citations: <b>{selected.grounding.citation_count ?? 0}</b></span>
                {selected.conflict_detected && <span className="font-semibold text-amber-700 dark:text-amber-300">Policy Conflict Flagged</span>}
              </div>
            )}

            {/* Execution Timeline */}
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                <Wrench className="h-3.5 w-3.5" /> Execution Timeline
              </div>
              <div className="space-y-2.5 border-l-2 border-indigo-200 pl-4 dark:border-indigo-500/30">
                {(selected.tool_calls || []).map((step, i) => (
                  <div key={i} className="relative rounded-xl border border-slate-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950/60">
                    <span className="absolute -left-[22px] top-3.5 h-2.5 w-2.5 rounded-full bg-indigo-500 ring-4 ring-white dark:ring-zinc-900" />
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-900 dark:text-zinc-100">
                        {step.step}. {step.tool}
                      </span>
                      <div className="flex items-center gap-2">
                        {step.duration_ms !== undefined && (
                          <span className="font-mono text-[10px] text-slate-400">{step.duration_ms} ms</span>
                        )}
                        <StatusBadge value={step.status === "ok" ? "success" : step.status} />
                      </div>
                    </div>
                    <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <div>
                        <div className="text-[10px] font-medium text-slate-400">Input</div>
                        <pre className="mt-0.5 max-h-28 overflow-auto rounded bg-slate-50 p-2 font-mono text-[10px] dark:bg-zinc-900">
                          {JSON.stringify(step.input, null, 2)}
                        </pre>
                      </div>
                      <div>
                        <div className="text-[10px] font-medium text-slate-400">Output</div>
                        <pre className="mt-0.5 max-h-28 overflow-auto rounded bg-slate-50 p-2 font-mono text-[10px] dark:bg-zinc-900">
                          {JSON.stringify(step.output, null, 2)}
                        </pre>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {selected.retrieved_chunks?.length > 0 && (
              <div>
                <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  <Clock className="h-3.5 w-3.5" /> Retrieved Policy Sections
                </div>
                <div className="space-y-1.5">
                  {selected.retrieved_chunks.map((c, idx) => (
                    <div key={idx} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 dark:border-zinc-800">
                      <div>
                        <div className="font-mono text-[11px] font-semibold text-indigo-600 dark:text-indigo-400">{c.document}</div>
                        <div className="text-[11px] text-slate-500">{c.section}</div>
                      </div>
                      <span className="font-mono text-[10px] text-slate-400">RRF {c.score}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
