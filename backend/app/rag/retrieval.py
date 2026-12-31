import math
import re
from collections import Counter
import numpy as np
from rank_bm25 import BM25Okapi

from app.rag.ingestion import load_all_chunks

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "is", "it", "me", "my", "of",
    "on", "or", "the", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "you", "your",
}

SYNONYM_MAP = {
    "waiver": "waiv",
    "waived": "waiv",
    "waiving": "waiv",
    "damaged": "damag",
    "damage": "damag",
    "defective": "defect",
    "defect": "defect",
    "refunds": "refund",
    "refunded": "refund",
    "refunding": "refund",
    "returns": "return",
    "returned": "return",
    "returnable": "return",
    "cancellation": "cancel",
    "cancelled": "cancel",
    "canceled": "cancel",
    "cancelling": "cancel",
    "electronics": "electron",
    "electronic": "electron",
    "shipping": "ship",
    "shipped": "ship",
    "shipment": "ship",
    "restocking": "restock",
    "fees": "fee",
    "days": "day",
    "tiers": "tier",
    "overrides": "overrid",
    "override": "overrid",
    "exceptions": "except",
    "exception": "except",
    "warranties": "warranti",
    "warranty": "warranti",
    "policies": "polici",
    "policy": "polici",
    "fraudulent": "fraud",
    "orders": "order",
    "items": "item",
    "accounts": "account",
    "customers": "custom",
    "customer": "custom",
    "addendums": "addendum",
    "cooling": "cool",
    "perishable": "perish",
    "digital": "digit",
    "opened": "open",
    "expired": "expir",
    "payment": "pay",
    "payments": "pay",
    "pay": "pay",
    "cod": "cod",
    "upi": "upi",
    "eu": "eu",
    "india": "india",
    "in": "india",
}


def _normalize_token(tok: str) -> str:
    if tok in SYNONYM_MAP:
        return SYNONYM_MAP[tok]
    if len(tok) > 5 and tok.endswith("ing"):
        return tok[:-3]
    if len(tok) > 4 and tok.endswith("ed"):
        return tok[:-2]
    if len(tok) > 4 and tok.endswith("es"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _tokenize(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for tok in raw:
        if tok in STOPWORDS and tok != "in":
            continue
        out.append(_normalize_token(tok))
    return out


class HybridPolicyRetriever:
    """
    Hybrid retriever combining:
    1. BM25 lexical scoring (rank-bm25)
    2. TF-IDF cosine vector similarity (numpy)
    3. Reciprocal Rank Fusion (RRF, k=60)
    With calibrated abstention so off-topic / unanswerable questions return [].
    """

    def __init__(self):
        self.chunks = load_all_chunks()
        self.tokenized_corpus = [
            _tokenize(f"{c['document']} {c['section']} {c['category']} {c['content']}")
            for c in self.chunks
        ]
        self.raw_corpus = [
            re.findall(r"[a-z0-9]+", f"{c['document']} {c['section']} {c['content']}".lower())
            for c in self.chunks
        ]
        self.raw_bm25 = BM25Okapi(self.raw_corpus) if self.raw_corpus else None
        self.bm25 = BM25Okapi(self.tokenized_corpus) if self.tokenized_corpus else None
        self._build_tfidf()

    def _build_tfidf(self):
        n_docs = len(self.tokenized_corpus)
        if n_docs == 0:
            self.vocab = {}
            self.idf = np.array([])
            self.doc_matrix = np.zeros((0, 0))
            return

        df: Counter[str] = Counter()
        for doc in self.tokenized_corpus:
            for term in set(doc):
                df[term] += 1

        self.vocab = {term: idx for idx, term in enumerate(sorted(df.keys()))}
        self.idf = np.array([
            math.log((1 + n_docs) / (1 + df[term])) + 1.0
            for term in sorted(df.keys())
        ])

        matrix = np.zeros((n_docs, len(self.vocab)), dtype=np.float32)
        for i, doc in enumerate(self.tokenized_corpus):
            counts = Counter(doc)
            for term, count in counts.items():
                j = self.vocab[term]
                matrix[i, j] = (1.0 + math.log(count)) * self.idf[j]
            norm = np.linalg.norm(matrix[i])
            if norm > 0:
                matrix[i] /= norm
        self.doc_matrix = matrix

    def _vector_scores(self, query_tokens: list[str]) -> np.ndarray:
        if len(self.vocab) == 0 or not query_tokens:
            return np.zeros(len(self.chunks))
        q_vec = np.zeros(len(self.vocab), dtype=np.float32)
        counts = Counter(query_tokens)
        for term, count in counts.items():
            if term in self.vocab:
                j = self.vocab[term]
                q_vec[j] = (1.0 + math.log(count)) * self.idf[j]
        norm = np.linalg.norm(q_vec)
        if norm == 0:
            return np.zeros(len(self.chunks))
        q_vec /= norm
        return self.doc_matrix @ q_vec

    def search(
        self,
        query: str,
        top_k: int = 4,
        min_score: float = 0.12,
        mode: str = "hybrid",
    ) -> list[dict]:
        if not self.bm25 or not query or not query.strip():
            return []

        tokens = _tokenize(query)
        if not tokens:
            return []

        # Strict domain-term overlap check so unrelated queries abstain cleanly
        bm25_scores = np.array(self.bm25.get_scores(tokens), dtype=np.float32)
        vec_scores = self._vector_scores(tokens)

        n = len(self.chunks)
        # Rank lists for RRF
        bm25_order = np.argsort(-bm25_scores)
        vec_order = np.argsort(-vec_scores)

        bm25_ranks = {int(idx): rank + 1 for rank, idx in enumerate(bm25_order)}
        vec_ranks = {int(idx): rank + 1 for rank, idx in enumerate(vec_order)}

        rrf_k = 60
        candidates = []
        max_bm25 = float(bm25_scores.max()) if n else 0.0
        for idx in range(n):
            b_score = float(bm25_scores[idx])
            v_score = float(vec_scores[idx])

            # Must match at least one meaningful indexed token
            overlap = len(set(tokens) & set(self.tokenized_corpus[idx]))
            if overlap == 0 or (b_score <= 0.0 and v_score <= 0.0):
                continue

            # Reject weak single-word coincidental hits (e.g. "pay" in "Can I pay using Dogecoin on Mars?")
            overlap_ratio = overlap / max(len(set(tokens)), 1)
            if v_score < min_score and b_score < 2.2:
                continue
            if overlap == 1 and overlap_ratio < 0.5:
                continue
            if len(set(tokens)) >= 3 and overlap_ratio < 0.45 and v_score < 0.45:
                continue

            norm_bm25 = (b_score / max_bm25) if max_bm25 > 0 else 0.0
            if mode == "bm25":
                rrf = norm_bm25
            elif mode == "vector":
                rrf = v_score
            else:
                rrf = (1.0 / (rrf_k + bm25_ranks[idx])) + (1.0 / (rrf_k + vec_ranks[idx]))

            # Slight boost for dated addendum when query mentions electronics/addendum/date
            if self.chunks[idx].get("is_addendum") and any(
                t in tokens for t in ("electron", "addendum", "2026", "15", "window")
            ):
                rrf *= 1.08

            candidates.append({
                **self.chunks[idx],
                "score": round(float(rrf), 4),
                "bm25_score": round(b_score, 4),
                "vector_score": round(v_score, 4),
                "rrf_score": round(float(rrf), 4),
                "retrieval_mode": mode,
                "token_overlap": overlap,
            })

        candidates.sort(key=lambda x: x["score"], reverse=True)
        return candidates[:top_k]

    def legacy_bm25_search(self, query: str, top_k: int = 4, min_score: float = 2.5) -> list[dict]:
        """
        Baseline Setup A for ablation study: raw BM25 without stemming, TF-IDF vector fusion,
        RRF reranking, or calibrated overlap abstention.
        """
        if not self.raw_bm25 or not query or not query.strip():
            return []
        tokens = re.findall(r"[a-z0-9]+", query.lower())
        scores = self.raw_bm25.get_scores(tokens)
        ranked = []
        for idx, score in enumerate(scores):
            if score >= min_score:
                ranked.append({
                    **self.chunks[idx],
                    "score": round(float(score), 4),
                    "bm25_score": round(float(score), 4),
                    "vector_score": 0.0,
                    "rrf_score": 0.0,
                    "retrieval_mode": "legacy_bm25",
                })
        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]

    def reload(self):
        self.__init__()


retriever = HybridPolicyRetriever()


# Backwards-compatible helper for legacy scripts
def search_documents(query: str, documents=None, limit: int = 4) -> list[dict]:
    return retriever.search(query=query, top_k=limit)
