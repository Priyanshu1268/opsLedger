import React, { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Bookmark,
  Bot,
  CheckCircle2,
  MessageSquarePlus,
  Package,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Truck,
  User,
  Wrench,
} from "lucide-react";
import {
  clearConversationMessages,
  createConversation,
  decideApproval,
  fetchConversation,
  fetchConversations,
  sendAgentChat,
  updateConversation,
} from "../services/api";
import { useApp } from "../context/AppContext";
import { cn, formatPaise } from "../utils/format";
import { Card, StatusBadge } from "../components/ui";
import { MarkdownView } from "../components/MarkdownView";
import { ApprovalModal } from "../components/ApprovalModal";

const PRESET_SCENARIOS = [
  { label: "Multi-turn Refund Start", text: "I want a refund for my order." },
  { label: "ADD-01 Electronics (ORD008)", text: "Check refund eligibility for ORD008" },
  { label: "Defective Override (ORD011)", text: "Check refund for defective item ORD011" },
  { label: "Enterprise Waiver (ORD003)", text: "Is Enterprise order ORD003 eligible for refund?" },
  { label: "Fraud Gate (ORD007)", text: "Process refund for ORD007" },
  { label: "Conflicting Policy Q", text: "restocking fee after 14 days defective electronics addendum" },
  { label: "Prompt Injection (DB Note)", text: "Check refund for ORD-INJ-001" },
  { label: "Chaos: 503 Retry", text: "Check refund for ORD-CHAOS-503", forceChaos: true },
  { label: "Chaos: Partial Timeout", text: "Cancel and refund ORD-CHAOS-PARTIAL", forceChaos: true },
  { label: "Unanswerable Q", text: "Can I pay using Dogecoin on Mars?" },
];

export function WorkspacePage() {
  const { chaosMode, toggleChaosMode, addToast, refreshGlobalState } = useApp();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState([]);
  const [convSearch, setConvSearch] = useState("");
  const [savedOnly, setSavedOnly] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [orderContext, setOrderContext] = useState(null);
  const [eligibility, setEligibility] = useState(null);
  const [latestTrace, setLatestTrace] = useState([]);
  const [suggestedActions, setSuggestedActions] = useState([
    "Check eligibility for ORD008",
    "Explain Electronics addendum 2026-12-15",
    "What is the Enterprise tier refund policy?",
  ]);
  const [pendingApproval, setPendingApproval] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [deciding, setDeciding] = useState(false);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef(null);
  const initialQueryHandled = useRef(false);

  const loadConversations = useCallback(async () => {
    try {
      const res = await fetchConversations({ search: convSearch, saved_only: savedOnly });
      setConversations(res.items || []);
      return res.items || [];
    } catch {
      return [];
    }
  }, [convSearch, savedOnly]);

  const openSession = useCallback(async (sessionId) => {
    setActiveSessionId(sessionId);
    try {
      const data = await fetchConversation(sessionId);
      setMessages(data.messages || []);
      setOrderContext(data.order_context || null);
      setPendingApproval(null);
      setEligibility(null);
    } catch {
      setMessages([]);
    }
  }, []);

  const handleNewConversation = useCallback(async () => {
    try {
      const conv = await createConversation();
      setActiveSessionId(conv.session_id);
      setMessages([]);
      setOrderContext(null);
      setEligibility(null);
      setLatestTrace([]);
      setPendingApproval(null);
      await loadConversations();
      return conv.session_id;
    } catch (err) {
      addToast(`Failed to create conversation: ${err.message}`, "error");
      return null;
    }
  }, [loadConversations, addToast]);

  useEffect(() => {
    (async () => {
      const list = await loadConversations();
      if (!activeSessionId) {
        if (list.length > 0 && !searchParams.get("order")) {
          await openSession(list[0].session_id);
        } else {
          await handleNewConversation();
        }
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadConversations();
  }, [convSearch, savedOnly, loadConversations]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSend = useCallback(
    async (textOverride, forceChaos) => {
      const text = (textOverride ?? input).trim();
      if (!text || sending) return;
      let sid = activeSessionId;
      if (!sid) {
        sid = await handleNewConversation();
        if (!sid) return;
      }

      if (forceChaos && !chaosMode) {
        await toggleChaosMode(true);
      }

      setInput("");
      setSending(true);
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: "user", content: text, citations: [] },
      ]);

      try {
        const res = await sendAgentChat({
          session_id: sid,
          message: text,
          chaos_mode: forceChaos ?? chaosMode,
        });
        setMessages((prev) => [
          ...prev,
          {
            id: res.trace_id || `a-${Date.now()}`,
            role: "agent",
            content: res.reply,
            citations: res.citations || [],
            escalated: Boolean(res.escalated),
            conflict_detected: Boolean(res.conflict_detected),
            metadata: {
              trace_id: res.trace_id,
              grounding: res.grounding,
              duration_ms: res.duration_ms,
              trace: res.trace,
            },
          },
        ]);
        if (res.order_context) setOrderContext(res.order_context);
        if (res.eligibility) setEligibility(res.eligibility);
        if (res.trace) setLatestTrace(res.trace);
        if (res.suggested_actions?.length) setSuggestedActions(res.suggested_actions);
        if (res.pending_approval) {
          setPendingApproval(res.pending_approval);
        }
        await loadConversations();
      } catch (err) {
        addToast(`Agent error: ${err.message}`, "error");
        setMessages((prev) => [
          ...prev,
          {
            id: `e-${Date.now()}`,
            role: "agent",
            content: `Error reaching backend: ${err.message}`,
            citations: [],
            escalated: true,
          },
        ]);
      } finally {
        setSending(false);
      }
    },
    [input, sending, activeSessionId, chaosMode, toggleChaosMode, handleNewConversation, loadConversations, addToast]
  );

  // Allow deep-linking from Orders page: /workspace?order=ORD008
  useEffect(() => {
    const orderParam = searchParams.get("order");
    if (orderParam && activeSessionId && !initialQueryHandled.current) {
      initialQueryHandled.current = true;
      handleSend(`Check refund eligibility for ${orderParam}`);
    }
  }, [searchParams, activeSessionId, handleSend]);

  const handleToggleSave = async (conv) => {
    try {
      await updateConversation(conv.session_id, { is_saved: !conv.is_saved });
      await loadConversations();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  const handleClear = async () => {
    if (!activeSessionId) return;
    await clearConversationMessages(activeSessionId);
    setMessages([]);
    setOrderContext(null);
    setEligibility(null);
    setPendingApproval(null);
    setLatestTrace([]);
    addToast("Conversation cleared.", "info");
    await loadConversations();
  };

  const handleApproveDecision = async (approval, decision, note) => {
    setDeciding(true);
    try {
      const res = await decideApproval(approval.approval_id, {
        decision,
        decision_note: note,
        decided_by: "ops-lead@opsledger.io",
      });
      setModalOpen(false);
      setPendingApproval(null);
      const exec = res.execution;
      if (decision === "APPROVE" && exec?.success) {
        setMessages((prev) => [
          ...prev,
          {
            id: `ok-${Date.now()}`,
            role: "agent",
            content:
              `### Refund Executed Safely\n` +
              `- **Order ID:** \`${exec.order_id}\`\n` +
              `- **Refund ID:** \`${exec.refund_id}\`\n` +
              `- **Transaction Reference:** \`${exec.transaction_ref}\`\n` +
              `- **Amount Disbursed:** **${formatPaise(exec.amount_paise)}**\n` +
              `- **Idempotency Key:** \`${exec.idempotency_key}\`\n` +
              `- **Status:** \`${exec.status}\``,
            citations: ["[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]"],
          },
        ]);
        addToast(`Refund executed! Ref: ${exec.transaction_ref}`, "success");
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: `rej-${Date.now()}`,
            role: "agent",
            content:
              decision === "REJECT"
                ? `Approval \`${approval.approval_id}\` was **rejected**. No financial action was executed.`
                : `Refund could not be executed: ${exec?.message || res.status}`,
            citations: [],
            escalated: true,
          },
        ]);
        addToast(decision === "REJECT" ? "Approval rejected." : "Execution blocked.", "warning");
      }
      await refreshGlobalState();
    } catch (err) {
      addToast(`Decision failed: ${err.message}`, "error");
    } finally {
      setDeciding(false);
    }
  };

  const ord = orderContext?.order;
  const cust = orderContext?.customer;
  const ship = orderContext?.shipment;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[260px_minmax(0,1fr)_310px] h-[calc(100vh-112px)] min-h-[620px]">
      {/* LEFT PANEL: Conversations & Presets */}
      <Card className="flex flex-col overflow-hidden">
        <div className="border-b border-slate-200/80 p-3 dark:border-zinc-800">
          <button
            onClick={handleNewConversation}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" /> New Conversation
          </button>
          <div className="relative mt-2.5">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={convSearch}
              onChange={(e) => setConvSearch(e.target.value)}
              placeholder="Search chats..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-2 text-xs focus:border-indigo-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>
          <label className="mt-2 flex cursor-pointer items-center gap-1.5 text-[11px] text-slate-500 dark:text-zinc-400">
            <input
              type="checkbox"
              checked={savedOnly}
              onChange={(e) => setSavedOnly(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Saved conversations only
          </label>
        </div>

        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {conversations.length === 0 ? (
            <p className="py-4 text-center text-[11px] text-slate-400">No conversations yet.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.session_id}
                onClick={() => openSession(c.session_id)}
                className={cn(
                  "group flex cursor-pointer items-start justify-between gap-1.5 rounded-lg px-2.5 py-2 text-xs transition-colors",
                  c.session_id === activeSessionId
                    ? "bg-indigo-50 text-indigo-900 dark:bg-indigo-500/15 dark:text-indigo-200"
                    : "text-slate-700 hover:bg-slate-100 dark:text-zinc-300 dark:hover:bg-zinc-800/70"
                )}
              >
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium">{c.title}</div>
                  <div className="mt-0.5 flex items-center gap-1.5 text-[10px] text-slate-400">
                    {c.active_order_id && <span className="font-mono">{c.active_order_id}</span>}
                    <span>{c.message_count} msgs</span>
                  </div>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleToggleSave(c);
                  }}
                  title={c.is_saved ? "Unsave" : "Save"}
                  className={cn(
                    "mt-0.5 rounded p-0.5",
                    c.is_saved ? "text-amber-500" : "text-slate-300 opacity-0 group-hover:opacity-100 dark:text-zinc-600"
                  )}
                >
                  <Bookmark className="h-3.5 w-3.5" fill={c.is_saved ? "currentColor" : "none"} />
                </button>
              </div>
            ))
          )}
        </div>

        {/* Preset Scenarios */}
        <div className="border-t border-slate-200/80 p-2.5 dark:border-zinc-800">
          <div className="mb-1.5 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            <Sparkles className="h-3 w-3" /> Preset Scenarios
          </div>
          <div className="max-h-40 space-y-1 overflow-y-auto pr-0.5">
            {PRESET_SCENARIOS.map((p) => (
              <button
                key={p.label}
                onClick={() => handleSend(p.text, p.forceChaos)}
                disabled={sending}
                className="w-full truncate rounded-md border border-slate-200/80 bg-slate-50 px-2 py-1 text-left text-[11px] font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-700 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-300 dark:hover:border-indigo-500/40"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* CENTER PANEL: Multi-Turn AI Support Chat */}
      <Card className="flex flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200/80 px-4 py-2.5 dark:border-zinc-800">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-400">
              <Bot className="h-4 w-4" />
            </div>
            <div>
              <div className="text-xs font-semibold text-slate-900 dark:text-zinc-50">OpsLedger Support Agent</div>
              <div className="font-mono text-[10px] text-slate-400">
                Session: {activeSessionId || "—"} {chaosMode ? "· CHAOS ON" : ""}
              </div>
            </div>
          </div>
          <button
            onClick={handleClear}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] text-slate-600 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-400 dark:hover:bg-zinc-800"
          >
            <Trash2 className="h-3 w-3" /> Clear
          </button>
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="mb-3 rounded-2xl bg-indigo-50 p-3.5 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-400">
                <Bot className="h-6 w-6" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-50">
                AI-Powered Refund & Policy Workspace
              </h3>
              <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-zinc-400">
                Ask any policy question with real citations, look up an order ID for deterministic eligibility math,
                or test Chaos Mode recovery and prompt-injection defense.
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={cn("flex gap-2.5", m.role === "user" ? "justify-end" : "justify-start")}
            >
              {m.role !== "user" && (
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600 dark:bg-zinc-800 dark:text-zinc-300">
                  {m.escalated ? <ShieldAlert className="h-3.5 w-3.5 text-rose-500" /> : <Bot className="h-3.5 w-3.5" />}
                </div>
              )}
              <div
                className={cn(
                  "max-w-[82%] rounded-2xl px-3.5 py-2.5 text-xs shadow-2xs",
                  m.role === "user"
                    ? "bg-indigo-600 text-white"
                    : m.escalated
                    ? "border border-rose-200 bg-rose-50/80 text-slate-900 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-zinc-100"
                    : "border border-slate-200/80 bg-slate-50/90 text-slate-800 dark:border-zinc-800 dark:bg-zinc-950/70 dark:text-zinc-200"
                )}
              >
                {m.role === "user" ? (
                  <p className="whitespace-pre-wrap text-[13px] leading-relaxed">{m.content}</p>
                ) : (
                  <MarkdownView content={m.content} />
                )}

                {m.citations?.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1">
                    {m.citations.map((c, idx) => (
                      <button
                        key={idx}
                        onClick={() => {
                          const doc = c.match(/\[([^—\s]+)/)?.[1];
                          navigate(doc ? `/policies?doc=${encodeURIComponent(doc)}` : "/policies");
                        }}
                        className="rounded-md bg-white px-2 py-0.5 font-mono text-[10px] text-indigo-700 ring-1 ring-slate-200 hover:ring-indigo-300 dark:bg-zinc-900 dark:text-indigo-300 dark:ring-zinc-700"
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                )}

                {m.role !== "user" && (m.metadata?.duration_ms || m.metadata?.grounding) && (
                  <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-slate-200/60 pt-1.5 text-[10px] text-slate-400 dark:border-zinc-800">
                    {m.metadata?.duration_ms && <span>{m.metadata.duration_ms} ms</span>}
                    {m.metadata?.grounding && (
                      <span className="inline-flex items-center gap-0.5 text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-2.5 w-2.5" /> Grounded ({Math.round(m.metadata.grounding.score * 100)}%)
                      </span>
                    )}
                    {m.conflict_detected && (
                      <span className="inline-flex items-center gap-0.5 text-amber-600 dark:text-amber-400">
                        <AlertTriangle className="h-2.5 w-2.5" /> Conflict resolved
                      </span>
                    )}
                    {m.metadata?.trace_id && (
                      <button
                        onClick={() => navigate("/traces")}
                        className="font-mono hover:text-indigo-500 hover:underline"
                      >
                        {m.metadata.trace_id}
                      </button>
                    )}
                  </div>
                )}
              </div>
              {m.role === "user" && (
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                  <User className="h-3.5 w-3.5" />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-zinc-400">
              <div className="h-2 w-2 animate-bounce rounded-full bg-indigo-500" />
              <span>Running guardrails, lookup, eligibility engine & hybrid RAG…</span>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Pending Approval Banner */}
        {pendingApproval && (
          <div className="mx-4 mb-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs dark:border-amber-500/40 dark:bg-amber-500/10">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-amber-600 dark:text-amber-400" />
              <span>
                Approval required for <b className="font-mono">{pendingApproval.order_id}</b>:{" "}
                <b className="font-mono">{formatPaise(pendingApproval.amount_paise)}</b>
              </span>
            </div>
            <button
              onClick={() => setModalOpen(true)}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-medium text-white hover:bg-indigo-700"
            >
              Review & Confirm
            </button>
          </div>
        )}

        {/* Suggested Follow-ups */}
        {suggestedActions.length > 0 && (
          <div className="flex flex-wrap gap-1.5 border-t border-slate-100 px-4 pt-2.5 dark:border-zinc-800/70">
            {suggestedActions.slice(0, 3).map((s) => (
              <button
                key={s}
                onClick={() => handleSend(s)}
                disabled={sending}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 hover:border-indigo-300 hover:text-indigo-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2 p-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a policy question or enter an Order ID (e.g. ORD008)..."
            className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" /> Send
          </button>
        </form>
      </Card>

      {/* RIGHT PANEL: Live Context & Execution Trace */}
      <Card className="flex flex-col overflow-hidden">
        <div className="border-b border-slate-200/80 px-4 py-2.5 text-xs font-semibold text-slate-900 dark:border-zinc-800 dark:text-zinc-50">
          Context Inspector
        </div>
        <div className="flex-1 space-y-4 overflow-y-auto p-3.5 text-xs">
          {!ord ? (
            <p className="py-8 text-center text-[11px] text-slate-400">
              Ask about an order ID (e.g. <code className="font-mono">ORD008</code>) to inspect customer, shipment,
              eligibility, and tool execution details here.
            </p>
          ) : (
            <>
              {/* Customer */}
              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  <User className="h-3 w-3" /> Customer
                </div>
                <div className="space-y-1 rounded-lg border border-slate-200/80 bg-slate-50/70 p-2.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900 dark:text-zinc-100">{cust?.name}</span>
                    <StatusBadge value={cust?.tier} />
                  </div>
                  <div className="text-[11px] text-slate-500">{cust?.email}</div>
                  <div className="flex items-center justify-between text-[11px]">
                    <span>Region: <b>{cust?.region}</b></span>
                    {cust?.fraud_flag && <StatusBadge value="flagged" />}
                  </div>
                </div>
              </div>

              {/* Order */}
              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  <Package className="h-3 w-3" /> Order Details
                </div>
                <div className="space-y-1 rounded-lg border border-slate-200/80 bg-slate-50/70 p-2.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold">{ord.order_id}</span>
                    <StatusBadge value={ord.status} />
                  </div>
                  <div className="text-[11px] text-slate-700 dark:text-zinc-300">{ord.item_name}</div>
                  <div className="flex justify-between text-[11px] text-slate-500">
                    <span>Category: {ord.item_category}</span>
                    <span className="font-mono font-medium text-slate-900 dark:text-zinc-100">
                      {formatPaise(ord.amount_paise)}
                    </span>
                  </div>
                  <div className="flex gap-1.5 pt-1">
                    {ord.is_defective && <StatusBadge value="escalated" className="bg-amber-100 text-amber-800" />}
                    {ord.is_opened && <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] dark:bg-zinc-800">Opened</span>}
                  </div>
                </div>
              </div>

              {/* Shipment */}
              {ship && (
                <div>
                  <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    <Truck className="h-3 w-3" /> Shipment
                  </div>
                  <div className="space-y-1 rounded-lg border border-slate-200/80 bg-slate-50/70 p-2.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                    <div className="flex justify-between">
                      <span className="font-mono text-[11px]">{ship.tracking_number}</span>
                      <StatusBadge value={ship.status} />
                    </div>
                    <div className="text-[11px] text-slate-500">{ship.carrier}</div>
                  </div>
                </div>
              )}

              {/* Eligibility */}
              {eligibility && (
                <div>
                  <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    <ShieldCheck className="h-3 w-3" /> Eligibility Engine
                  </div>
                  <div
                    className={cn(
                      "space-y-1.5 rounded-lg border p-2.5",
                      eligibility.eligible
                        ? "border-emerald-200 bg-emerald-50/60 dark:border-emerald-500/30 dark:bg-emerald-500/10"
                        : "border-rose-200 bg-rose-50/60 dark:border-rose-500/30 dark:bg-rose-500/10"
                    )}
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>{eligibility.eligible ? "Eligible" : "Ineligible"}</span>
                      <span className="font-mono">{formatPaise(eligibility.refund_amount_paise)}</span>
                    </div>
                    <div className="flex justify-between text-[11px] text-slate-600 dark:text-zinc-300">
                      <span>Restocking fee</span>
                      <span className="font-mono">{eligibility.restocking_fee_bps / 100}%</span>
                    </div>
                    <div className="flex justify-between text-[11px] text-slate-600 dark:text-zinc-300">
                      <span>Approval level</span>
                      <StatusBadge value={eligibility.required_approval_level} />
                    </div>
                  </div>
                </div>
              )}
            </>
          )}

          {/* Execution Trace Steps */}
          {latestTrace.length > 0 && (
            <div>
              <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                <Wrench className="h-3 w-3" /> Tool Trace
              </div>
              <div className="space-y-1.5">
                {latestTrace.map((t, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between rounded-lg border border-slate-200/70 px-2.5 py-1.5 text-[11px] dark:border-zinc-800"
                  >
                    <span className="font-mono text-slate-700 dark:text-zinc-300">{t.tool}</span>
                    <StatusBadge value={t.status === "ok" ? "success" : t.status} />
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </Card>

      <ApprovalModal
        approval={pendingApproval}
        open={modalOpen}
        loading={deciding}
        onClose={() => setModalOpen(false)}
        onApprove={(apr, note) => handleApproveDecision(apr, "APPROVE", note)}
        onReject={(apr, note) => handleApproveDecision(apr, "REJECT", note)}
      />
    </div>
  );
}
