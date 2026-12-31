import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  Clock,
  FlaskConical,
  IndianRupee,
  Package,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { decideApproval, fetchDashboardStats } from "../services/api";
import { useApp } from "../context/AppContext";
import { formatDateTime, formatINR } from "../utils/format";
import { Card, ErrorBanner, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { ApprovalModal } from "../components/ApprovalModal";

const PIE_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#64748b", "#f43f5e", "#0ea5e9"];

function KpiCard({ label, value, sub, icon: Icon, accent = "indigo", onClick }) {
  const accentMap = {
    indigo: "bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-400",
    emerald: "bg-emerald-50 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-400",
    amber: "bg-amber-50 text-amber-600 dark:bg-amber-500/15 dark:text-amber-400",
    rose: "bg-rose-50 text-rose-600 dark:bg-rose-500/15 dark:text-rose-400",
    sky: "bg-sky-50 text-sky-600 dark:bg-sky-500/15 dark:text-sky-400",
    violet: "bg-violet-50 text-violet-600 dark:bg-violet-500/15 dark:text-violet-400",
  };
  return (
    <Card
      className={`p-4 transition-colors ${onClick ? "cursor-pointer hover:border-indigo-300 dark:hover:border-indigo-500/40" : ""}`}
    >
      <div onClick={onClick} className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[11px] font-medium text-slate-500 dark:text-zinc-400">{label}</p>
          <p className="mt-1.5 font-mono text-xl font-semibold tracking-tight text-slate-900 dark:text-zinc-50">
            {value}
          </p>
          {sub && <p className="mt-1 text-[11px] text-slate-500 dark:text-zinc-400">{sub}</p>}
        </div>
        <div className={`rounded-lg p-2 ${accentMap[accent] || accentMap.indigo}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </Card>
  );
}

export function OverviewPage() {
  const { addToast, refreshGlobalState, theme } = useApp();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedApproval, setSelectedApproval] = useState(null);
  const [deciding, setDeciding] = useState(false);
  const navigate = useNavigate();

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchDashboardStats();
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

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
          ? `Refund executed for ${approval.order_id} (${res.execution?.refund_id || res.status}).`
          : `Approval ${approval.approval_id} rejected.`,
        decision === "APPROVE" ? "success" : "warning"
      );
      setSelectedApproval(null);
      await Promise.all([load(), refreshGlobalState()]);
    } catch (err) {
      addToast(`Decision failed: ${err.message}`, "error");
    } finally {
      setDeciding(false);
    }
  };

  const axisColor = theme === "dark" ? "#71717a" : "#64748b";
  const gridColor = theme === "dark" ? "#27272a" : "#e2e8f0";
  const tooltipStyle = {
    backgroundColor: theme === "dark" ? "#18181b" : "#ffffff",
    borderColor: theme === "dark" ? "#3f3f46" : "#e2e8f0",
    borderRadius: 10,
    fontSize: 12,
  };

  if (loading && !data) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-10 w-64" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </div>
      </div>
    );
  }

  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const { kpis, charts, recent_orders, recent_refunds, pending_approvals, recent_activities, system_health } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Operations Overview"
        description="Real-time telemetry across orders, refunds, approvals, policy compliance, and AI agent reliability."
        actions={
          <>
            <button
              onClick={load}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
            <button
              onClick={() => navigate("/workspace")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
            >
              <Bot className="h-3.5 w-3.5" /> Open AI Workspace
            </button>
          </>
        }
      />

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Total Orders" value={kpis.total_orders} sub={`${kpis.delayed_shipments} delayed shipments`} icon={Package} accent="indigo" onClick={() => navigate("/orders")} />
        <KpiCard label="Total Customers" value={kpis.total_customers} sub={`${kpis.fraud_flagged_customers} fraud-flagged`} icon={Users} accent="sky" onClick={() => navigate("/customers")} />
        <KpiCard label="Total Refunds" value={kpis.total_refunds} sub="Ledger records" icon={RotateCcw} accent="violet" onClick={() => navigate("/refunds")} />
        <KpiCard label="Refund Amount" value={formatINR(kpis.total_refund_amount_rupees)} sub="Completed disbursements" icon={IndianRupee} accent="emerald" onClick={() => navigate("/refunds")} />
        <KpiCard label="Pending Approvals" value={kpis.pending_approvals} sub="Awaiting human review" icon={Clock} accent="amber" onClick={() => navigate("/refunds?tab=approvals")} />
        <KpiCard label="Failed / Blocked Ops" value={kpis.failed_operations} sub="Policy, timeout & injections" icon={AlertTriangle} accent="rose" onClick={() => navigate("/audit-logs")} />
        <KpiCard label="Agent Resolution Rate" value={`${kpis.agent_resolution_rate}%`} sub="Non-failed executions" icon={Activity} accent="indigo" onClick={() => navigate("/traces")} />
        <KpiCard label="Evaluation Pass Rate" value={`${kpis.eval_pass_rate}%`} sub={system_health.latest_eval_suite || "No run yet"} icon={FlaskConical} accent="emerald" onClick={() => navigate("/evaluations")} />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Orders Over Time</h2>
              <p className="text-[11px] text-slate-500 dark:text-zinc-400">Daily order volume from live SQL ledger</p>
            </div>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.orders_over_time}>
                <defs>
                  <linearGradient id="ordGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: axisColor, fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Area type="monotone" dataKey="orders" stroke="#4f46e5" strokeWidth={2} fill="url(#ordGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-4">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Refund Trends (₹)</h2>
            <p className="text-[11px] text-slate-500 dark:text-zinc-400">Refund amount recorded per date</p>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.refund_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: axisColor, fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} formatter={(v) => [formatINR(v), "Refunded"]} />
                <Bar dataKey="amount_rupees" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts Row 2 (4 compact distribution charts) */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card className="p-4">
          <h3 className="text-xs font-semibold text-slate-900 dark:text-zinc-100">Order Status Distribution</h3>
          <div className="mt-2 h-44">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.order_status_distribution} dataKey="value" nameKey="name" innerRadius={38} outerRadius={62} paddingAngle={2}>
                  {charts.order_status_distribution.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-slate-500 dark:text-zinc-400">
            {charts.order_status_distribution.map((s, i) => (
              <span key={s.name} className="inline-flex items-center gap-1 capitalize">
                <span className="h-2 w-2 rounded-full" style={{ background: PIE_COLORS[i % PIE_COLORS.length] }} />
                {s.name}: {s.value}
              </span>
            ))}
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="text-xs font-semibold text-slate-900 dark:text-zinc-100">Refund Status Distribution</h3>
          <div className="mt-2 h-44">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.refund_status_distribution} dataKey="value" nameKey="name" innerRadius={38} outerRadius={62} paddingAngle={2}>
                  {charts.refund_status_distribution.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[(i + 1) % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-slate-500 dark:text-zinc-400">
            {charts.refund_status_distribution.map((s, i) => (
              <span key={s.name} className="inline-flex items-center gap-1 capitalize">
                <span className="h-2 w-2 rounded-full" style={{ background: PIE_COLORS[(i + 1) % PIE_COLORS.length] }} />
                {s.name}: {s.value}
              </span>
            ))}
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="text-xs font-semibold text-slate-900 dark:text-zinc-100">Agent Activity</h3>
          <div className="mt-2 h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.agent_activity} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} horizontal={false} />
                <XAxis type="number" tick={{ fill: axisColor, fontSize: 10 }} allowDecimals={false} axisLine={false} />
                <YAxis type="category" dataKey="name" tick={{ fill: axisColor, fontSize: 10 }} width={64} axisLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="value" fill="#6366f1" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="text-xs font-semibold text-slate-900 dark:text-zinc-100">Succeeded vs Failed Ops</h3>
          <div className="mt-2 h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.operations_outcome}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis dataKey="name" tick={{ fill: axisColor, fontSize: 10 }} axisLine={false} />
                <YAxis tick={{ fill: axisColor, fontSize: 10 }} allowDecimals={false} axisLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  <Cell fill="#10b981" />
                  <Cell fill="#f43f5e" />
                  <Cell fill="#f59e0b" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Operational Lists */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        {/* Pending Approvals */}
        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Pending Approvals</h2>
            <Link to="/refunds?tab=approvals" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              View queue
            </Link>
          </div>
          {pending_approvals.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">No approvals waiting.</p>
          ) : (
            <div className="space-y-2.5">
              {pending_approvals.map((a) => (
                <div key={a.approval_id} className="rounded-lg border border-slate-200/80 p-3 dark:border-zinc-800">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-slate-900 dark:text-zinc-100">{a.order_id}</span>
                    <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                      {formatINR(a.amount_rupees)}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-500 dark:text-zinc-400">{a.reason}</p>
                  <div className="mt-2.5 flex items-center justify-between">
                    <StatusBadge value={a.required_approval_level} />
                    <button
                      onClick={() =>
                        setSelectedApproval({
                          ...a,
                          amount_paise: Math.round(a.amount_rupees * 100),
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-indigo-700"
                    >
                      <ShieldCheck className="h-3 w-3" /> Review
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* System Health & Quick Actions */}
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-zinc-50">System Health</h2>
          <div className="space-y-2 text-xs">
            {[
              { label: "FastAPI Backend", value: system_health.api, ok: true },
              { label: "SQL Database", value: system_health.database, ok: true },
              { label: "Policy Documents", value: `${system_health.policies_indexed} indexed`, ok: true },
              { label: "AI Engine", value: system_health.llm?.model, ok: true },
              { label: "Eval p95 Latency", value: `${system_health.latest_eval_p95_ms || 0} ms`, ok: true },
            ].map((row) => (
              <div key={row.label} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-zinc-950/60">
                <span className="text-slate-600 dark:text-zinc-400">{row.label}</span>
                <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-medium text-slate-900 dark:text-zinc-100">
                  <CheckCircle2 className="h-3 w-3 text-emerald-500" />
                  {row.value}
                </span>
              </div>
            ))}
          </div>
          <div className="mt-4">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">Quick Actions</h3>
            <div className="grid grid-cols-2 gap-2">
              {[
                { label: "AI Workspace", to: "/workspace" },
                { label: "Run Evals", to: "/evaluations" },
                { label: "Policy Library", to: "/policies" },
                { label: "Chaos Settings", to: "/settings" },
              ].map((qa) => (
                <Link
                  key={qa.to}
                  to={qa.to}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-2.5 py-2 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-600 dark:border-zinc-800 dark:text-zinc-300 dark:hover:border-indigo-500/40"
                >
                  {qa.label}
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              ))}
            </div>
          </div>
        </Card>

        {/* Recent Agent & Audit Activities */}
        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Recent Activity</h2>
            <Link to="/audit-logs" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              Audit log
            </Link>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {recent_activities.map((act) => (
              <div key={act.event_id} className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 p-2.5 text-xs dark:border-zinc-800/80">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="truncate font-mono text-[11px] font-semibold text-slate-900 dark:text-zinc-100">
                      {act.event_type}
                    </span>
                    <StatusBadge value={act.severity} />
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-500 dark:text-zinc-400">
                    {act.entity_id || act.entity_type} · {act.actor}
                  </div>
                </div>
                <span className="shrink-0 text-[10px] text-slate-400">{formatDateTime(act.created_at)}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Recent Orders & Recent Refunds */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-200/80 px-4 py-3 dark:border-zinc-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Recent Orders</h2>
            <Link to="/orders" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              All orders
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2">Order</th>
                  <th className="px-4 py-2">Customer</th>
                  <th className="px-4 py-2">Amount</th>
                  <th className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {recent_orders.map((o) => (
                  <tr key={o.order_id} className="hover:bg-slate-50/70 dark:hover:bg-zinc-800/40">
                    <td className="px-4 py-2.5 font-mono font-medium text-slate-900 dark:text-zinc-100">{o.order_id}</td>
                    <td className="px-4 py-2.5 text-slate-600 dark:text-zinc-300">{o.customer_name}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-800 dark:text-zinc-200">{formatINR(o.amount_rupees)}</td>
                    <td className="px-4 py-2.5"><StatusBadge value={o.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-200/80 px-4 py-3 dark:border-zinc-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">Recent Refunds</h2>
            <Link to="/refunds" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              All refunds
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50/80 text-[11px] font-medium text-slate-500 dark:bg-zinc-950/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2">Refund ID</th>
                  <th className="px-4 py-2">Order</th>
                  <th className="px-4 py-2">Amount</th>
                  <th className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800/70">
                {recent_refunds.map((r) => (
                  <tr key={r.refund_id} className="hover:bg-slate-50/70 dark:hover:bg-zinc-800/40">
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-700 dark:text-zinc-300">{r.refund_id}</td>
                    <td className="px-4 py-2.5 font-mono font-medium text-slate-900 dark:text-zinc-100">{r.order_id}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-800 dark:text-zinc-200">{formatINR(r.amount_rupees)}</td>
                    <td className="px-4 py-2.5"><StatusBadge value={r.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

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
