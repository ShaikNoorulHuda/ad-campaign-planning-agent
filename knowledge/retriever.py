"""RAG retrieval over the compliance/SOP/case-study knowledge base."""

import chromadb

from knowledge.ingest import COLLECTION_NAME


class ComplianceRetriever:
    def __init__(self, chroma_dir: str):
        self._client = chromadb.PersistentClient(
            path=chroma_dir,
            settings=chromadb.Settings(anonymized_telemetry=False),
        )
        # get_or_create (not get_collection): lets api/main.py construct this at
        # import time even before knowledge/ingest.py has run — search() just
        # returns [] until the knowledge base is seeded, instead of crashing.
        self._collection = self._client.get_or_create_collection(COLLECTION_NAME)

    def search(self, query: str, k: int = 3) -> list[dict]:
        result = self._collection.query(query_texts=[query], n_results=k)
        out = []
        for doc_id, text, meta, distance in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            out.append(
                {
                    "doc_id": doc_id,
                    "title": meta["title"],
                    "source": meta["source"],
                    "text": text,
                    "score": round(1.0 - distance, 4),
                }
            )
        return out
