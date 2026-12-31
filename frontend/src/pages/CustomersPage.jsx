import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Flag, Save, Search, Users } from "lucide-react";
import { fetchCustomerDetail, fetchCustomers, updateCustomerNotes } from "../services/api";
import { useApp } from "../context/AppContext";
import { formatDate, formatINR } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";

export function CustomersPage() {
  const { addToast } = useApp();
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState("");
  const [tier, setTier] = useState("");
  const [region, setRegion] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [detail, setDetail] = useState(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [noteDraft, setNoteDraft] = useState("");
  const [savingNote, setSavingNote] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchCustomers({ search, tier, region, flagged_only: flaggedOnly });
      setItems(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, tier, region, flaggedOnly]);

  useEffect(() => {
    load();
  }, [load]);

  const openCustomer = async (cid) => {
    setDrawerOpen(true);
    setDetail(null);
    try {
      const res = await fetchCustomerDetail(cid);
      setDetail(res);
      setNoteDraft(res.customer_notes || "");
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    const focus = searchParams.get("focus");
    if (focus) openCustomer(focus);
  }, [searchParams]);

  const saveNotes = async () => {
    if (!detail) return;
    setSavingNote(true);
    try {
      await updateCustomerNotes(detail.customer_id, noteDraft);
      setDetail((d) => ({ ...d, customer_notes: noteDraft }));
      addToast("Customer notes updated (untrusted field).", "success");
      await load();
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setSavingNote(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Customers"
        description="Manage customer accounts, loyalty tiers, regional rules, fraud flags, and untrusted customer notes."
      />

      <Card className="p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, email, or customer ID..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>
          <select value={tier} onChange={(e) => setTier(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Tiers</option>
            <option value="Standard">Standard</option>
            <option value="Plus">Plus</option>
            <option value="Enterprise">Enterprise</option>
          </select>
          <select value={region} onChange={(e) => setRegion(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Regions</option>
            <option value="IN">IN</option>
            <option value="EU">EU</option>
            <option value="US">US</option>
            <option value="APAC">APAC</option>
          </select>
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs dark:border-zinc-700">
            <input type="checkbox" checked={flaggedOnly} onChange={(e) => setFlaggedOnly(e.target.checked)} />
            <Flag className="h-3 w-3 text-rose-500" /> Fraud-flagged
          </label>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
        ) : items.length === 0 ? (
          <div className="p-6"><EmptyState icon={Users} title="No customers found" description="Adjust your filters to see matching accounts." /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">Customer</th>
                  <th className="px-4 py-2.5">Tier</th>
                  <th className="px-4 py-2.5">Region</th>
                  <th className="px-4 py-2.5">Orders / Refunds</th>
                  <th className="px-4 py-2.5">Lifetime Spend</th>
                  <th className="px-4 py-2.5">Flags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {items.map((c) => (
                  <tr key={c.customer_id} onClick={() => openCustomer(c.customer_id)} className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900 dark:text-zinc-100">{c.name}</div>
                      <div className="text-[11px] text-slate-500"><span className="font-mono">{c.customer_id}</span> · {c.email}</div>
                    </td>
                    <td className="px-4 py-3"><StatusBadge value={c.tier} /></td>
                    <td className="px-4 py-3 font-medium text-slate-700 dark:text-zinc-300">{c.region}</td>
                    <td className="px-4 py-3 font-mono">{c.order_count} / {c.refund_count}</td>
                    <td className="px-4 py-3 font-mono font-medium">{formatINR(c.total_spend_rupees)}</td>
                    <td className="px-4 py-3">
                      {c.fraud_flag ? <StatusBadge value="flagged" /> : <StatusBadge value={c.account_status} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={detail?.name || "Loading customer..."}
        subtitle={detail ? `${detail.customer_id} · ${detail.email}` : ""}
      >
        {!detail ? (
          <div className="space-y-3"><Skeleton className="h-24" /><Skeleton className="h-40" /></div>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div><span className="text-slate-500">Account Tier</span><div className="mt-1"><StatusBadge value={detail.tier} /></div></div>
              <div><span className="text-slate-500">Status</span><div className="mt-1"><StatusBadge value={detail.fraud_flag ? "flagged" : detail.account_status} /></div></div>
              <div><span className="text-slate-500">Region</span><div className="mt-0.5 font-semibold">{detail.region}</div></div>
              <div><span className="text-slate-500">Phone (masked)</span><div className="mt-0.5 font-mono">{detail.phone_masked || "—"}</div></div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Customer Notes (Untrusted)</span>
                <span className="text-[10px] text-amber-600 dark:text-amber-400">Scanned by injection guard</span>
              </div>
              <textarea
                rows={3}
                value={noteDraft}
                onChange={(e) => setNoteDraft(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs focus:border-indigo-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
              />
              <button
                onClick={saveNotes}
                disabled={savingNote}
                className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" /> {savingNote ? "Saving..." : "Save Notes"}
              </button>
            </div>

            <div>
              <div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">Orders ({detail.orders?.length || 0})</div>
              <div className="space-y-2">
                {(detail.orders || []).map((o) => (
                  <div key={o.order_id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-zinc-800">
                    <div>
                      <div className="font-mono font-medium">{o.order_id}</div>
                      <div className="text-[11px] text-slate-500">{o.item_name} · {formatDate(o.created_at)}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-mono font-semibold">{formatINR(o.amount_rupees)}</div>
                      <StatusBadge value={o.status} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {detail.refunds?.length > 0 && (
              <div>
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">Refund History</div>
                <div className="space-y-2">
                  {detail.refunds.map((r) => (
                    <div key={r.refund_id} className="rounded-lg border border-slate-200 p-2.5 dark:border-zinc-800">
                      <div className="flex justify-between">
                        <span className="font-mono font-medium">{r.refund_id}</span>
                        <StatusBadge value={r.status} />
                      </div>
                      <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                        <span>{r.order_id}</span>
                        <span className="font-mono font-semibold">{formatINR(r.amount_rupees)}</span>
                      </div>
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
