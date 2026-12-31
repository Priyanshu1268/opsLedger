import React, { useCallback, useEffect, useState } from "react";
import { Search, Truck } from "lucide-react";
import { fetchShipments } from "../services/api";
import { formatDateTime } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";

export function ShipmentsPage() {
  const [items, setItems] = useState([]);
  const [carriers, setCarriers] = useState([]);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [carrier, setCarrier] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchShipments({ search, status, carrier });
      setItems(res.items || []);
      setCarriers(res.carriers || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, status, carrier]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Shipments"
        description="Track carriers, delivery timelines, delayed parcels, and Chaos Mode cancellation compensations."
      />

      <Card className="p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tracking number, order ID, carrier..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Statuses</option>
            {["pending", "in_transit", "delayed", "delivered", "cancelled"].map((s) => (
              <option key={s} value={s}>{s.replace("_", " ")}</option>
            ))}
          </select>
          <select value={carrier} onChange={(e) => setCarrier(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950">
            <option value="">All Carriers</option>
            {carriers.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
        ) : items.length === 0 ? (
          <div className="p-6"><EmptyState icon={Truck} title="No shipments match" description="Try clearing the search or carrier filter." /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">Tracking ID</th>
                  <th className="px-4 py-2.5">Order / Customer</th>
                  <th className="px-4 py-2.5">Carrier</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Expected</th>
                  <th className="px-4 py-2.5">Delivered</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {items.map((s) => (
                  <tr key={s.shipment_id} onClick={() => setSelected(s)} className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50">
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-700 dark:text-indigo-400">{s.tracking_number}</td>
                    <td className="px-4 py-3">
                      <div className="font-mono font-medium text-slate-900 dark:text-zinc-100">{s.order_id}</div>
                      <div className="text-[11px] text-slate-500">{s.customer_name}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700 dark:text-zinc-300">{s.carrier}</td>
                    <td className="px-4 py-3"><StatusBadge value={s.status} /></td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(s.expected_delivery)}</td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(s.actual_delivery)}</td>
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
        title={selected ? `Shipment ${selected.shipment_id}` : ""}
        subtitle={selected?.tracking_number}
      >
        {selected && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div><span className="text-slate-500">Order ID</span><div className="mt-0.5 font-mono font-semibold">{selected.order_id}</div></div>
              <div><span className="text-slate-500">Status</span><div className="mt-1"><StatusBadge value={selected.status} /></div></div>
              <div><span className="text-slate-500">Carrier</span><div className="mt-0.5 font-medium">{selected.carrier}</div></div>
              <div><span className="text-slate-500">Customer</span><div className="mt-0.5">{selected.customer_name}</div></div>
              <div><span className="text-slate-500">Expected Delivery</span><div className="mt-0.5">{formatDateTime(selected.expected_delivery)}</div></div>
              <div><span className="text-slate-500">Actual Delivery</span><div className="mt-0.5">{formatDateTime(selected.actual_delivery)}</div></div>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5 dark:border-zinc-800">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Item</div>
              <div className="mt-1 text-slate-800 dark:text-zinc-200">{selected.item_name}</div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
