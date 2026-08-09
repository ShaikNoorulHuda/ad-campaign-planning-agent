"""Parses knowledge/docs/*.md and ingests them into a ChromaDB collection.

Uses Chroma's built-in default embedding function (local, ONNX-based) so
ingestion and retrieval work with zero API keys — consistent with the
mock-provider zero-key demo path.
"""

import glob
import os

import chromadb

COLLECTION_NAME = "compliance"


def parse_doc(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        content = f.read()
    _, frontmatter, body = content.split("---", 2)
    meta = {}
    for line in frontmatter.strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return {
        "doc_id": meta["doc_id"],
        "title": meta["title"],
        "source": meta["source"],
        "text": body.strip(),
    }


def ingest_all(docs_dir: str, chroma_dir: str) -> int:
    os.makedirs(chroma_dir, exist_ok=True)
    client = chromadb.PersistentClient(
        path=chroma_dir,
        settings=chromadb.Settings(anonymized_telemetry=False),
    )
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass  # collection did not exist yet
    collection = client.create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})

    paths = sorted(glob.glob(os.path.join(docs_dir, "*.md")))
    docs = [parse_doc(p) for p in paths]
    collection.add(
        ids=[d["doc_id"] for d in docs],
        documents=[d["text"] for d in docs],
        metadatas=[{"title": d["title"], "source": d["source"]} for d in docs],
    )
    return len(docs)


if __name__ == "__main__":
    from config.settings import get_settings

    settings = get_settings()
    n = ingest_all("knowledge/docs", settings.chroma_dir)
    print(f"ingested {n} documents into {settings.chroma_dir}")
