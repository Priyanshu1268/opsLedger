import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { RotateCcw, Search, ShieldCheck } from "lucide-react";
import { decideApproval, fetchApprovals, fetchRefunds } from "../services/api";
import { useApp } from "../context/AppContext";
import { cn, formatDateTime, formatINR } from "../utils/format";
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { Drawer } from "../components/Drawer";
import { ApprovalModal } from "../components/ApprovalModal";

const REFUND_STATUSES = ["", "pending", "approved", "processing", "completed", "failed", "escalated"];

export function RefundsPage() {
  const { addToast, refreshGlobalState } = useApp();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tab, setTab] = useState(searchParams.get("tab") === "approvals" ? "approvals" : "refunds");

  const [refunds, setRefunds] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedRefund, setSelectedRefund] = useState(null);
  const [selectedApproval, setSelectedApproval] = useState(null);
  const [deciding, setDeciding] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [rRes, aRes] = await Promise.all([
        fetchRefunds({ status, search }),
        fetchApprovals(),
      ]);
      setRefunds(rRes.items || []);
      setApprovals(aRes.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [status, search]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDecision = async (approval, decision, note) => {
    setDeciding(true);
    try {
      const res = await decideApproval(approval.approval_id, {
        decision,
        decision_note: note,
        decided_by: "ops-lead@opsledger.io",
      });
      addToast(
        decision === "APPROVE"
          ? `Refund executed: ${res.execution?.refund_id || res.status}`
          : `Approval ${approval.approval_id} rejected.`,
        decision === "APPROVE" ? "success" : "warning"
      );
      setSelectedApproval(null);
      await Promise.all([load(), refreshGlobalState()]);
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setDeciding(false);
    }
  };

  const pendingCount = approvals.filter((a) => a.status === "PENDING").length;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Refunds & Approvals"
        description="Idempotent refund ledger protected by database-level duplicate prevention and mandatory human approval."
      />

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 dark:border-zinc-800">
        {[
          { id: "refunds", label: `Refund Ledger (${refunds.length})` },
          { id: "approvals", label: `Approval Queue (${pendingCount} pending)` },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => {
              setTab(t.id);
              setSearchParams(t.id === "approvals" ? { tab: "approvals" } : {});
            }}
            className={cn(
              "border-b-2 px-3 py-2 text-xs font-medium transition-colors",
              tab === t.id
                ? "border-indigo-600 text-indigo-700 dark:border-indigo-400 dark:text-indigo-300"
                : "border-transparent text-slate-500 hover:text-slate-900 dark:text-zinc-400"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {tab === "refunds" ? (
        <>
          <Card className="p-3.5">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search refund ID, order ID, txn ref..."
                  className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
                />
              </div>
              <div className="flex flex-wrap gap-1">
                {REFUND_STATUSES.map((s) => (
                  <button
                    key={s || "all"}
                    onClick={() => setStatus(s)}
                    className={cn(
                      "rounded-full px-2.5 py-1 text-[11px] font-medium capitalize transition-colors",
                      status === s
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-zinc-800 dark:text-zinc-300"
                    )}
                  >
                    {s || "All"}
                  </button>
                ))}
              </div>
            </div>
          </Card>

          <Card className="overflow-hidden">
            {loading ? (
              <div className="space-y-2 p-4">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
            ) : refunds.length === 0 ? (
              <div className="p-6"><EmptyState icon={RotateCcw} title="No refunds found" description="No refund records match the active filter." /></div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                    <tr>
                      <th className="px-4 py-2.5">Refund ID</th>
                      <th className="px-4 py-2.5">Order / Customer</th>
                      <th className="px-4 py-2.5">Amount</th>
                      <th className="px-4 py-2.5">Transaction Ref</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                    {refunds.map((r) => (
                      <tr key={r.refund_id} onClick={() => setSelectedRefund(r)} className="cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-800/50">
                        <td className="px-4 py-3 font-mono font-semibold text-indigo-700 dark:text-indigo-400">{r.refund_id}</td>
                        <td className="px-4 py-3">
                          <div className="font-mono font-medium">{r.order_id}</div>
                          <div className="text-[11px] text-slate-500">{r.customer_name}</div>
                        </td>
                        <td className="px-4 py-3 font-mono font-semibold">{formatINR(r.amount_rupees)}</td>
                        <td className="px-4 py-3 font-mono text-[11px] text-slate-500">{r.transaction_ref || "—"}</td>
                        <td className="px-4 py-3"><StatusBadge value={r.status} /></td>
                        <td className="px-4 py-3 text-slate-500">{formatDateTime(r.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      ) : (
        <Card className="overflow-hidden">
          {approvals.length === 0 ? (
            <div className="p-6"><EmptyState icon={ShieldCheck} title="Approval queue empty" description="Human approval requests proposed by the AI agent appear here." /></div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200/80 bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                  <tr>
                    <th className="px-4 py-2.5">Approval ID</th>
                    <th className="px-4 py-2.5">Order</th>
                    <th className="px-4 py-2.5">Amount</th>
                    <th className="px-4 py-2.5">Level</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                  {approvals.map((a) => (
                    <tr key={a.approval_id} className="hover:bg-slate-50/70 dark:hover:bg-zinc-800/40">
                      <td className="px-4 py-3 font-mono font-medium">{a.approval_id}</td>
                      <td className="px-4 py-3">
                        <div className="font-mono font-semibold">{a.order_id}</div>
                        <div className="max-w-xs truncate text-[11px] text-slate-500">{a.reason}</div>
                      </td>
                      <td className="px-4 py-3 font-mono font-semibold">{formatINR(a.amount_rupees)}</td>
                      <td className="px-4 py-3"><StatusBadge value={a.required_approval_level} /></td>
                      <td className="px-4 py-3"><StatusBadge value={a.status} /></td>
                      <td className="px-4 py-3">
                        {a.status === "PENDING" ? (
                          <button
                            onClick={() => setSelectedApproval(a)}
                            className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-medium text-white hover:bg-indigo-700"
                          >
                            Review
                          </button>
                        ) : (
                          <span className="text-[11px] text-slate-400">{a.refund_id || a.decided_by || "Closed"}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      <Drawer
        open={Boolean(selectedRefund)}
        onClose={() => setSelectedRefund(null)}
        title={selectedRefund ? `Refund ${selectedRefund.refund_id}` : ""}
        subtitle={selectedRefund?.order_id}
      >
        {selectedRefund && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div><span className="text-slate-500">Status</span><div className="mt-1"><StatusBadge value={selectedRefund.status} /></div></div>
              <div><span className="text-slate-500">Refund Amount</span><div className="mt-0.5 font-mono font-bold text-indigo-600 dark:text-indigo-400">{formatINR(selectedRefund.amount_rupees)}</div></div>
              <div><span className="text-slate-500">Restocking Fee</span><div className="mt-0.5 font-mono">{formatINR(selectedRefund.restocking_fee_rupees)}</div></div>
              <div><span className="text-slate-500">Shipping Refund</span><div className="mt-0.5 font-mono">{formatINR(selectedRefund.shipping_refund_rupees)}</div></div>
              <div className="col-span-2"><span className="text-slate-500">Transaction Ref</span><div className="mt-0.5 font-mono">{selectedRefund.transaction_ref || "None"}</div></div>
              <div className="col-span-2"><span className="text-slate-500">Idempotency Key</span><div className="mt-0.5 font-mono break-all">{selectedRefund.idempotency_key}</div></div>
              <div className="col-span-2"><span className="text-slate-500">Approval ID</span><div className="mt-0.5 font-mono">{selectedRefund.approval_id || "—"}</div></div>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5 dark:border-zinc-800">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Reason</div>
              <p className="mt-1 leading-relaxed text-slate-700 dark:text-zinc-300">{selectedRefund.reason || "—"}</p>
            </div>
          </div>
        )}
      </Drawer>

      <ApprovalModal
        approval={selectedApproval}
        open={Boolean(selectedApproval)}
        loading={deciding}
        onClose={() => setSelectedApproval(null)}
        onApprove={(apr, note) => handleDecision(apr, "APPROVE", note)}
        onReject={(apr, note) => handleDecision(apr, "REJECT", note)}
      />
    </div>
  );
}
