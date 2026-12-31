import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowUpDown, Bot, ChevronLeft, ChevronRight, Package, Search } from "lucide-react";
import { fetchOrderDetail, fetchOrders } from "../services/api";
import { formatDate, formatINR, formatPaise } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";

export function OrdersPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState(searchParams.get("focus") || "");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState("desc");
  const [page, setPage] = useState(1);
  const pageSize = 12;

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [detail, setDetail] = useState(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchOrders({ search, status, category, sort_by: sortBy, sort_dir: sortDir, page, page_size: pageSize });
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, status, category, sortBy, sortDir, page]);

  useEffect(() => {
    load();
  }, [load]);

  const openOrder = async (orderId) => {
    setDrawerOpen(true);
    setDetail(null);
    try {
      const data = await fetchOrderDetail(orderId);
      setDetail(data);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    const focus = searchParams.get("focus");
    if (focus) openOrder(focus);
  }, [searchParams]);

  const toggleSort = (col) => {
    if (sortBy === col) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortBy(col);
      setSortDir("desc");
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Orders"
        description={`${total} operational orders including ADD-01 electronics, defective claims, fraud-flagged cases, and Chaos Mode fixtures.`}
      />

      <Card className="p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search order ID, item, or customer..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          >
            <option value="">All Statuses</option>
            {["pending", "processing", "shipped", "delivered", "cancelled"].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          >
            <option value="">All Categories</option>
            {["Electronics", "Home", "Apparel", "Accessories", "Digital", "Perishable"].map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-10" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={Package} title="No orders match your filters" description="Try clearing the search query or status filter." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">
                    <button onClick={() => toggleSort("order_id")} className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-zinc-100">
                      Order ID <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Customer</th>
                  <th className="px-4 py-2.5">Item / Category</th>
                  <th className="px-4 py-2.5">
                    <button onClick={() => toggleSort("amount")} className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-zinc-100">
                      Amount <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Payment</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {items.map((o) => (
                  <tr
                    key={o.order_id}
                    onClick={() => openOrder(o.order_id)}
                    className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50"
                  >
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-700 dark:text-indigo-400">
                      {o.order_id}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900 dark:text-zinc-100">{o.customer_name}</div>
                      <div className="flex items-center gap-1.5 text-[10px] text-slate-500">
                        <span>{o.customer_tier}</span>·<span>{o.region}</span>
                        {o.fraud_flag && <StatusBadge value="flagged" />}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-slate-800 dark:text-zinc-200">{o.item_name}</div>
                      <div className="text-[10px] text-slate-500">{o.item_category} {o.is_defective ? "· Defective" : ""}</div>
                    </td>
                    <td className="px-4 py-3 font-mono font-medium text-slate-900 dark:text-zinc-100">
                      {formatINR(o.amount_rupees)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={o.payment_status} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={o.status} />
                    </td>
                    <td className="px-4 py-3 text-slate-500">{formatDate(o.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-slate-200/80 px-4 py-2.5 text-xs text-slate-500 dark:border-zinc-800">
          <span>Page {page} of {totalPages} ({total} total)</span>
          <div className="flex items-center gap-1.5">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded-lg border border-slate-200 p-1 hover:bg-slate-50 disabled:opacity-40 dark:border-zinc-700"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-slate-200 p-1 hover:bg-slate-50 disabled:opacity-40 dark:border-zinc-700"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </Card>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={detail?.order ? `Order ${detail.order.order_id}` : "Loading order..."}
        subtitle={detail?.order?.item_name}
      >
        {!detail ? (
          <div className="space-y-3">
            <Skeleton className="h-24" />
            <Skeleton className="h-32" />
          </div>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div><span className="text-slate-500">Order Status</span><div className="mt-1"><StatusBadge value={detail.order.status} /></div></div>
              <div><span className="text-slate-500">Payment</span><div className="mt-1"><StatusBadge value={detail.payment.status} /> <span className="ml-1 font-mono text-[10px]">{detail.payment.method.toUpperCase()}</span></div></div>
              <div><span className="text-slate-500">Subtotal</span><div className="mt-0.5 font-mono font-semibold">{formatPaise(detail.order.amount_paise)}</div></div>
              <div><span className="text-slate-500">Shipping Fee</span><div className="mt-0.5 font-mono">{formatPaise(detail.order.shipping_fee_paise)}</div></div>
              <div><span className="text-slate-500">Ordered</span><div className="mt-0.5">{formatDate(detail.order.created_at)}</div></div>
              <div><span className="text-slate-500">Delivered</span><div className="mt-0.5">{formatDate(detail.order.delivered_at)}</div></div>
            </div>

            <div className="rounded-xl border border-slate-200 p-3.5 dark:border-zinc-800">
              <div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">Customer & Account</div>
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900 dark:text-zinc-100">{detail.customer.name}</span>
                <StatusBadge value={detail.customer.tier} />
              </div>
              <div className="mt-1 text-slate-500">{detail.customer.email} · {detail.customer.region}</div>
              {detail.customer.fraud_flag && (
                <div className="mt-2 rounded-lg bg-rose-50 px-2.5 py-1.5 text-[11px] text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">
                  Account flagged for Trust & Safety review (FR-01).
                </div>
              )}
              {detail.customer_notes && (
                <div className="mt-2 rounded-lg bg-amber-50/70 px-2.5 py-1.5 text-[11px] text-amber-900 dark:bg-amber-500/10 dark:text-amber-200">
                  <span className="font-semibold">Untrusted customer note:</span> {detail.customer_notes}
                </div>
              )}
            </div>

            {detail.eligibility && (
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3.5 dark:border-indigo-500/30 dark:bg-indigo-500/10">
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-indigo-700 dark:text-indigo-300">
                    Deterministic Eligibility
                  </span>
                  <StatusBadge value={detail.eligibility.eligible ? "approved" : "escalated"} />
                </div>
                <p className="leading-relaxed text-slate-700 dark:text-zinc-200">{detail.eligibility.reason}</p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {(detail.eligibility.applied_policies || []).map((p, i) => (
                    <span key={i} className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-indigo-700 dark:bg-zinc-900 dark:text-indigo-300">
                      {p}
                    </span>
                  ))}
                </div>
              </div>
            )}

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
                        <span>{r.transaction_ref || "No txn"}</span>
                        <span className="font-mono font-semibold text-slate-900 dark:text-zinc-100">{formatINR(r.amount_rupees)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <button
              onClick={() => {
                setDrawerOpen(false);
                navigate(`/workspace?order=${encodeURIComponent(detail.order.order_id)}`);
              }}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-medium text-white hover:bg-indigo-700"
            >
              <Bot className="h-4 w-4" /> Open in AI Support Workspace
            </button>
          </div>
        )}
      </Drawer>
    </div>
  );
}
