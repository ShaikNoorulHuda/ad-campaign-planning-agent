# Talking Points (STAR)

Generic/anonymized by design — no employer names or exact figures below,
per instruction. Each point ties a real prior-experience category to a
specific, defensible design decision made in this build.

## 1. Large-scale data engineering pipelines -> the PySpark audience pipeline

**Situation:** Prior experience building and maintaining large-scale ETL
pipelines that needed to run reliably and scale beyond a single machine.

**Task:** This project's audience/dwell-time data needed to look like a
real batch pipeline, not a hardcoded fixture, and had to be credible as
"could run on Databricks with minimal change" — a literal requirement in
the source JD.

**Action:** Wrote `data_pipeline/aggregate_audience.py` so `run_aggregation`
takes an already-built `SparkSession` and plain input/output paths, making
no local-filesystem assumption — the same discipline applied on real
large-scale pipelines, where a job has to run identically whether it's
pointed at a laptop's local disk or a cluster's DBFS/Unity Catalog paths.

**Result:** A real, testable Spark job (not a mock), with the
Databricks-readiness argument stated explicitly and verifiably in code, not
just asserted in a README.

## 2. Customer-experience analytics -> the grounding-score monitoring dashboard

**Situation:** Prior experience building analytics that had to answer "is
this actually working for the customer," not just "did the system run" —
turning a fuzzy quality question into a trackable metric.

**Task:** The spec called for a concrete, inspectable proxy for
hallucination risk, not just a latency/uptime dashboard.

**Action:** Designed `guardrails/grounding.py`'s `grounding_score` as a
plain, explainable heuristic (fraction of claim-bearing sentences that
carry a citation) rather than a black-box quality score, then wired it into
both a one-shot repair pass (agent self-corrects before responding) and the
`ops/dashboard.py` trend chart — the same instinct as building a
CX metric that's simple enough for a non-technical stakeholder to trust and
act on, not just for an engineer to compute.

**Result:** A hallucination-risk proxy that's simultaneously a runtime
safeguard and a monitoring metric, from one shared, auditable function.

## 3. Applied NLP research -> the RAG/citation design

**Situation:** Prior applied NLP research background, working with
retrieval and grounding questions before "RAG" was the standard industry
term for the pattern.

**Task:** The proposal had to be more than plausible-sounding text — every
brand/compliance claim needed to be traceable to a specific source
document, auditable by a compliance reviewer.

**Action:** Built `knowledge/retriever.py` to return not just retrieved
text but the `doc_id` and `source` alongside it, and made citation
mandatory in `agent/prompts.py`'s system prompt — then enforced it
mechanically via `guardrails/grounding.py` rather than trusting the model
to comply unprompted, reflecting a research-grounded skepticism about
taking model outputs at face value without a verification layer.

**Result:** A proposal a compliance reviewer can actually check
claim-by-claim against source documents, not just a well-written paragraph.

## 4. Software engineering rigor -> the explicit tool-calling loop and guardrails

**Situation:** A career-long habit of preferring code you can actually
read and reason about over opaque, "it just works" abstractions, especially
under time pressure to ship fast.

**Task:** Agent frameworks make a tool-calling demo fast to stand up, but
their internals are hard to inspect or explain to a non-technical
reviewer — a real liability for a role explicitly evaluating engineering
depth, not framework fluency.

**Action:** Hand-wrote `agent/loop.py` as a plain, typed dispatch loop
(ADR-002), with every guardrail (budget, PII, refusal, grounding) as an
independently unit-tested function rather than framework middleware —
applying the same "keep it inspectable, keep it testable" discipline used
on production systems where a framework's magic becomes the thing you're
debugging at 2am.

**Result:** A system where any reviewer can read `agent/loop.py` top to
bottom and understand exactly what happens on every request — no framework
internals to reverse-engineer.
