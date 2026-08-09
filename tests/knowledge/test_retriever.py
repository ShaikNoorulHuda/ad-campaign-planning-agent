from knowledge.ingest import ingest_all
from knowledge.retriever import ComplianceRetriever


def test_ingest_then_search_finds_relevant_doc(tmp_path):
    chroma_dir = str(tmp_path / "chroma")
    count = ingest_all(docs_dir="knowledge/docs", chroma_dir=chroma_dir)
    assert count == 8

    retriever = ComplianceRetriever(chroma_dir=chroma_dir)
    results = retriever.search("can we run an alcohol ad near a school", k=3)
    assert len(results) == 3
    doc_ids = {r["doc_id"] for r in results}
    assert "brand-compliance-alcohol" in doc_ids
    assert all("text" in r and "source" in r for r in results)


def test_search_returns_case_study_for_dwell_question(tmp_path):
    chroma_dir = str(tmp_path / "chroma")
    ingest_all(docs_dir="knowledge/docs", chroma_dir=chroma_dir)
    retriever = ComplianceRetriever(chroma_dir=chroma_dir)
    results = retriever.search("which channel has better dwell time for commuters", k=2)
    doc_ids = {r["doc_id"] for r in results}
    assert doc_ids & {
        "case-study-mall-commuter-mix",
        "case-study-northwind-summer",
        "case-study-aurora-airlines",
    }
