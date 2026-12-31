import React, { useState } from "react";
import { ShieldCheck, X, AlertTriangle, CheckCircle2 } from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";
import { formatPaise } from "../utils/format";

export function ApprovalModal({ approval, open, loading, onClose, onApprove, onReject }) {
  const [note, setNote] = useState("");

  return (
    <AnimatePresence>
      {open && approval && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="absolute inset-0 bg-slate-950/50 backdrop-blur-xs"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            transition={{ duration: 0.16 }}
            className="relative w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-500/15 dark:text-amber-400">
                  <ShieldCheck className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">
                    Human Approval Required
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-zinc-400">
                    Action: <span className="font-mono">{approval.action_type || "refund"}</span> · Level:{" "}
                    <span className="font-mono">{approval.required_approval_level || "support_agent"}</span>
                  </p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-zinc-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-2.5 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
              <div className="flex justify-between">
                <span className="text-slate-500 dark:text-zinc-400">Order ID</span>
                <span className="font-mono font-semibold text-slate-900 dark:text-zinc-100">{approval.order_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 dark:text-zinc-400">Approval ID</span>
                <span className="font-mono text-slate-700 dark:text-zinc-300">{approval.approval_id || "PENDING"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 dark:text-zinc-400">Restocking Fee</span>
                <span className="font-mono text-slate-700 dark:text-zinc-300">
                  {formatPaise(approval.restocking_fee_paise || 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 dark:text-zinc-400">Shipping Refund</span>
                <span className="font-mono text-slate-700 dark:text-zinc-300">
                  {formatPaise(approval.shipping_refund_paise || 0)}
                </span>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2.5 dark:border-zinc-800">
                <span className="font-medium text-slate-700 dark:text-zinc-200">Net Refund Amount</span>
                <span className="font-mono text-base font-bold text-indigo-600 dark:text-indigo-400">
                  {formatPaise(approval.amount_paise)}
                </span>
              </div>
              <div className="pt-1">
                <span className="text-slate-500 dark:text-zinc-400">Idempotency Key: </span>
                <code className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono text-[10px] dark:bg-zinc-800">
                  {approval.idempotency_key}
                </code>
              </div>
              {approval.reason && (
                <p className="pt-1 text-[11px] leading-relaxed text-slate-600 dark:text-zinc-300">
                  {approval.reason}
                </p>
              )}
            </div>

            <div className="mt-3">
              <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-zinc-400">
                Reviewer Note (optional)
              </label>
              <input
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Verified eligibility & policy citation..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              />
            </div>

            <div className="mt-3 flex items-center gap-2 rounded-lg bg-indigo-50/70 px-3 py-2 text-[11px] text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>Validated server-side with DB-level duplicate-refund protection before execution.</span>
            </div>

            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                onClick={onClose}
                disabled={loading}
                className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
              >
                Cancel
              </button>
              {onReject && (
                <button
                  onClick={() => {
                    onReject(approval, note);
                    setNote("");
                  }}
                  disabled={loading}
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700 hover:bg-rose-100 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300"
                >
                  Reject
                </button>
              )}
              <button
                onClick={() => {
                  onApprove(approval, note);
                  setNote("");
                }}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                {loading ? "Executing..." : "Approve & Execute"}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
