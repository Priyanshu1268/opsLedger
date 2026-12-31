import React, { useCallback, useEffect, useState } from "react";
import { ScrollText, Search } from "lucide-react";
import { fetchAuditLogs } from "../services/api";
import { formatDateTime } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";

export function AuditLogsPage() {
  const [items, setItems] = useState([]);
  const [eventTypes, setEventTypes] = useState([]);
  const [eventType, setEventType] = useState("");
  const [severity, setSeverity] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAuditLogs({ event_type: eventType, severity, search, limit: 150 });
      setItems(res.items || []);
      setEventTypes(res.event_types || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [eventType, severity, search]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Audit Logs"
        description="Immutable ledger of refund approvals, executions, idempotency conflicts, blocked prompt injections, fraud escalations, and Chaos Mode events."
      />

      <Card className="p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search event ID, entity, actor, payload..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
            />
          </div>
          <select value={eventType} onChange={(e) => setEventType(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Event Types</option>
            {eventTypes.map((et) => <option key={et} value={et}>{et}</option>)}
          </select>
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Severities</option>
            <option value="info">Info</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
            <option value="critical">Critical</option>
          </select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
        ) : items.length === 0 ? (
          <div className="p-6"><EmptyState icon={ScrollText} title="No audit events match" description="Adjust filters to view security and operational events." /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">Event ID</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Actor</th>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {items.map((a) => (
                  <tr key={a.event_id} onClick={() => setSelected(a)} className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50">
                    <td className="px-4 py-3 font-mono text-[11px] text-indigo-700 dark:text-indigo-400">{a.event_id}</td>
                    <td className="px-4 py-3 font-mono text-[11px] font-semibold">{a.event_type}</td>
                    <td className="px-4 py-3"><StatusBadge value={a.severity} /></td>
                    <td className="px-4 py-3 text-slate-600 dark:text-zinc-300">{a.actor}</td>
                    <td className="px-4 py-3 font-mono text-[11px]">{a.entity_type}:{a.entity_id || "—"}</td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(a.created_at)}</td>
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
        title={selected?.event_type || ""}
        subtitle={selected ? `${selected.event_id} · ${formatDateTime(selected.created_at)}` : ""}
      >
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div><span className="text-slate-500">Severity</span><div className="mt-1"><StatusBadge value={selected.severity} /></div></div>
              <div><span className="text-slate-500">Actor</span><div className="mt-0.5 font-mono">{selected.actor}</div></div>
              <div><span className="text-slate-500">Entity Type</span><div className="mt-0.5">{selected.entity_type}</div></div>
              <div><span className="text-slate-500">Entity ID</span><div className="mt-0.5 font-mono">{selected.entity_id || "—"}</div></div>
            </div>
            <div>
              <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">Event Payload</div>
              <pre className="overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-3.5 font-mono text-[11px] dark:border-zinc-800 dark:bg-zinc-950">
                {JSON.stringify(selected.details, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
