import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, BookOpen, CalendarClock, Search, Sparkles } from "lucide-react";
import { fetchPolicies, searchRag } from "../services/api";
import { cn } from "../utils/format";
import { Card, ErrorBanner, PageHeader, Skeleton } from "../components/ui";
import { MarkdownView } from "../components/MarkdownView";

export function PoliciesPage() {
  const [searchParams] = useSearchParams();
  const [docs, setDocs] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Interactive Hybrid RAG Tester
  const [ragQuery, setRagQuery] = useState("");
  const [ragMode, setRagMode] = useState("hybrid");
  const [ragResult, setRagResult] = useState(null);
  const [ragLoading, setRagLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchPolicies({ search, category });
      const list = res.items || [];
      setDocs(list);
      setCategories(res.categories || []);
      const focusDoc = searchParams.get("doc");
      if (focusDoc) {
        const match = list.find((d) => d.filename === focusDoc);
        if (match) setSelected(match);
        else if (list.length) setSelected(list[0]);
      } else if (list.length && !selected) {
        setSelected(list[0]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, category, searchParams]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRagSearch = async (e) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    setRagLoading(true);
    try {
      const res = await searchRag(ragQuery.trim(), ragMode, 4);
      setRagResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setRagLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Policy Knowledge Base"
        description="All 10 operational policy documents with conflict detection, addendum precedence, and live hybrid RAG search."
      />

      {/* Interactive RAG Search Tester */}
      <Card className="p-4">
        <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-900 dark:text-zinc-100">
          <Sparkles className="h-3.5 w-3.5 text-indigo-500" /> Interactive Policy Retrieval Tester (BM25 + TF-IDF Vector + RRF)
        </div>
        <form onSubmit={handleRagSearch} className="flex flex-wrap gap-2">
          <input
            value={ragQuery}
            onChange={(e) => setRagQuery(e.target.value)}
            placeholder="Test a query e.g. 'restocking fee after 14 days defective' or 'Dogecoin on Mars'..."
            className="flex-1 min-w-[240px] rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
          />
          <select
            value={ragMode}
            onChange={(e) => setRagMode(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
          >
            <option value="hybrid">Hybrid (RRF)</option>
            <option value="bm25">BM25 Lexical</option>
            <option value="vector">TF-IDF Cosine</option>
          </select>
          <button
            type="submit"
            disabled={ragLoading}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {ragLoading ? "Searching..." : "Search Policies"}
          </button>
        </form>

        {ragResult && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
            {!ragResult.answered ? (
              <div className="text-amber-700 dark:text-amber-300">{ragResult.message}</div>
            ) : (
              <div className="space-y-2">
                {ragResult.conflict_detected && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-2 text-[11px] text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span><b>Conflict Detected:</b> {ragResult.conflict_note}</span>
                  </div>
                )}
                <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                  {ragResult.chunks.map((c, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 bg-white p-2.5 dark:border-zinc-800 dark:bg-zinc-900">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-mono text-[10px] font-semibold text-indigo-600 dark:text-indigo-400">
                          {c.document}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          score {c.score} (bm25 {c.bm25_score} / vec {c.vector_score})
                        </span>
                      </div>
                      <div className="mt-0.5 font-medium text-slate-900 dark:text-zinc-100">{c.section}</div>
                      <p className="mt-1 line-clamp-2 text-[11px] text-slate-600 dark:text-zinc-400">{c.content}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
        {/* Document List */}
        <Card className="flex flex-col overflow-hidden">
          <div className="space-y-2 border-b border-slate-200/80 p-3 dark:border-zinc-800">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter documents..."
                className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-2 text-xs focus:border-indigo-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="">All Categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>

          <div className="max-h-[560px] space-y-1 overflow-y-auto p-2">
            {loading ? (
              Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-14" />)
            ) : (
              docs.map((d) => (
                <button
                  key={d.filename}
                  onClick={() => setSelected(d)}
                  className={cn(
                    "w-full rounded-lg border p-2.5 text-left transition-colors",
                    selected?.filename === d.filename
                      ? "border-indigo-300 bg-indigo-50/70 dark:border-indigo-500/40 dark:bg-indigo-500/15"
                      : "border-transparent hover:bg-slate-50 dark:hover:bg-zinc-800/60"
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold text-indigo-700 dark:text-indigo-400">
                      {d.doc_id} · v{d.version}
                    </span>
                    <div className="flex gap-1">
                      {d.is_addendum && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-semibold text-amber-800 dark:bg-amber-500/20 dark:text-amber-300">
                          ADDENDUM
                        </span>
                      )}
                      {d.conflicts_with?.length > 0 && !d.is_addendum && (
                        <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[9px] font-semibold text-rose-700 dark:bg-rose-500/20 dark:text-rose-300">
                          CONFLICT
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="mt-1 text-xs font-semibold text-slate-900 dark:text-zinc-100">{d.title}</div>
                  <div className="mt-0.5 font-mono text-[10px] text-slate-400">{d.filename}</div>
                </button>
              ))
            )}
          </div>
        </Card>

        {/* Document Viewer */}
        <Card className="p-5">
          {!selected ? (
            <div className="flex h-64 items-center justify-center text-xs text-slate-400">
              <BookOpen className="mr-2 h-4 w-4" /> Select a policy document to inspect.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4 dark:border-zinc-800">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300">
                      {selected.doc_id}
                    </span>
                    <span className="text-xs text-slate-500">{selected.category}</span>
                  </div>
                  <h2 className="mt-1.5 text-base font-semibold text-slate-900 dark:text-zinc-50">{selected.title}</h2>
                  <div className="mt-1 font-mono text-[11px] text-slate-400">{selected.filename}</div>
                </div>
                <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-300">
                  <CalendarClock className="h-3.5 w-3.5 text-indigo-500" />
                  Effective: <b className="font-mono">{selected.effective_date}</b>
                </div>
              </div>

              {selected.supersedes_doc && (
                <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span><b>Supersedes / Overrides:</b> {selected.supersedes_doc}</span>
                </div>
              )}

              {selected.conflicts_with?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500">
                  <span>Interacts/conflicts with:</span>
                  {selected.conflicts_with.map((cf) => (
                    <span key={cf} className="rounded bg-rose-50 px-2 py-0.5 font-mono text-rose-700 ring-1 ring-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/20">
                      {cf}
                    </span>
                  ))}
                </div>
              )}

              <div className="space-y-3">
                {(selected.sections || []).map((sec, idx) => (
                  <div
                    key={idx}
                    className={cn(
                      "rounded-xl border p-4",
                      sec.superseded
                        ? "border-amber-200 bg-amber-50/40 dark:border-amber-500/20 dark:bg-amber-500/5"
                        : "border-slate-200 bg-slate-50/40 dark:border-zinc-800 dark:bg-zinc-950/40"
                    )}
                  >
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-xs font-semibold text-slate-900 dark:text-zinc-100">{sec.section}</h3>
                      <div className="flex items-center gap-1.5">
                        {sec.superseded && (
                          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-semibold text-amber-800 dark:bg-amber-500/20 dark:text-amber-300">
                            PARTIALLY SUPERSEDED
                          </span>
                        )}
                        <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-indigo-600 ring-1 ring-slate-200 dark:bg-zinc-900 dark:text-indigo-300 dark:ring-zinc-700">
                          [{selected.filename} — {sec.section}]
                        </code>
                      </div>
                    </div>
                    <MarkdownView content={sec.content} />
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
