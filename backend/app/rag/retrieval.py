import re
from rank_bm25 import BM25Okapi
from app.rag.ingestion import load_all_chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class PolicyRetriever:
    def __init__(self):
        self.chunks = load_all_chunks()
        corpus = [
            _tokenize(f"{c['document']} {c['section']} {c['content']}")
            for c in self.chunks
        ]
        self.bm25 = BM25Okapi(corpus) if corpus else None

    def search(self, query: str, top_k: int = 4, min_score: float = 2.5) -> list[dict]:
        if not self.bm25 or not query.strip():
            return []

        tokens = _tokenize(query)
        scores = self.bm25.get_scores(tokens)

        ranked = []
        for idx, score in enumerate(scores):
            if score >= min_score:
                ranked.append({
                    **self.chunks[idx],
                    "score": round(float(score), 4),
                    
                })
                

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]


retriever = PolicyRetriever()