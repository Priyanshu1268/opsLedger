from app.rag.ingestion import load_all_chunks
from app.rag.retrieval import retriever
from app.rag.citations import format_citation, detect_conflict


def test_retrieval_standard_refund_window():
    chunks = load_all_chunks()
    assert len(chunks) >= 12
    results = retriever.search("What is the standard refund window?", top_k=4)
    assert len(results) > 0
    assert any(r["document"] == "refund_policy.md" for r in results)
    citation = format_citation(results[0])
    assert citation.startswith("[") and "—" in citation and citation.endswith("]")


def test_retrieval_conflict_detection():
    results = retriever.search("restocking fee after 14 days defective", top_k=4)
    assert detect_conflict(results) is True


if __name__ == "__main__":
    test_retrieval_standard_refund_window()
    test_retrieval_conflict_detection()
    print("Retrieval tests passed!")
