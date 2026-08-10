# ADR-003: ChromaDB as the Vector Store

## Status
Accepted

## Context
The RAG knowledge base (SOPs, brand/compliance rules, case studies) is
small — a handful of documents — and needs to run locally with zero API
keys, matching the rest of the zero-key demo path.

## Decision
Use ChromaDB in persistent local mode (`PersistentClient`), with its
built-in default embedding function (a local ONNX model) rather than an
embedding API. This reuses the pattern from the author's prior
`narrativeiq` project's `rag/store.py`.

## Consequences
- No embedding API key required — consistent with the mock-provider
  zero-key default.
- Persisted to `data/chroma`, gitignored, rebuilt idempotently by
  `knowledge/ingest.py` any time the knowledge base content changes.
- At this document count (~8), retrieval quality is not a differentiator
  between vector stores; the choice optimizes for zero-dependency local
  operation. A larger knowledge base or a managed/production deployment
  would revisit this (e.g. a managed vector DB, or Azure AI Search to stay
  consistent with an Azure-first stack).
