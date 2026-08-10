# JD Mapping — JCDecaux UK, AI Engineer (req JR101697)

Every bullet from the target posting, mapped to the specific module/file
that demonstrates it in this build.

## What you'll be doing

| JD bullet | Module / file | How it's demonstrated |
|---|---|---|
| Design and implement AI copilots and agentic AI solutions that assist users, automate multi-step tasks and orchestrate calls to internal tools and systems. | `agent/loop.py`, `agent/tools.py` | Explicit multi-step tool-calling loop orchestrating 4 internal "systems" (inventory, audience, pricing, RAG), genuinely LLM-chosen order (ADR-002). |
| Translate business use cases into Copilot scenarios, prompt flows, connectors and agent behaviours, defining secure, scalable solution architectures. | `agent/prompts.py`, `connectors/`, full architecture diagram in `README.md` | A DOOH media-planning brief translated into a versioned system prompt, 4 connector interfaces, and documented behavioral rules (budget overrun, honest give-up). |
| Build and maintain AI components (e.g. RAG, classification, recommendation, summarisation) using Python and modern ML/LLM frameworks. | `knowledge/retriever.py`, `guardrails/refusal.py`, `guardrails/grounding.py` | RAG retrieval with citations; refusal classification; grounding-score scoring — all Python, no framework lock-in. |
| Implement end-to-end MLOps pipelines for development, testing, deployment and monitoring of Copilot and AI solutions, and deploy them into production environments. | `ops/mlflow_tracking.py`, `.github/workflows/ci.yml`, `ops/dashboard.py` | MLflow experiment tracking per run, CI lint/test/build-check, live ops dashboard. |
| Integrate AI agents with enterprise systems (e.g. CRM, ERP, scheduling, inventory, data platforms) via APIs and microservices. | `connectors/inventory.py`, `connectors/pricing.py`, `connectors/crm.py`, `api/main.py` | 4 connector interfaces with explicit "swap point" comments for real APIs; FastAPI as the integration surface. |
| Collaborate with data engineers to design data pipelines, retrieval layers (vector stores, search indices) and large-scale processing using big data frameworks. | `data_pipeline/`, `knowledge/ingest.py` | Real local PySpark batch job, structured to be Databricks-ready (documented in `README.md`); ChromaDB retrieval layer. |
| Implement monitoring, logging and analytics to track usage, performance, quality and user satisfaction, and lead optimisation to address issues such as drift, hallucinations and latency. | `guardrails/audit.py`, `ops/dashboard.py`, `guardrails/grounding.py` | Append-only audit log of every tool call; latency/cost/grounding-score dashboard; grounding check as the hallucination-risk proxy. |
| Contribute to AI engineering standards, guardrails and best practices, and support incident investigation and resolution with Service Delivery. | `guardrails/` (whole module), `api/main.py`'s `/trace/{session_id}` | PII redaction, refusal handling, session budgets, and a full per-session trace replay endpoint for incident investigation. |
| Ensure solutions comply with security, privacy, compliance and ethical AI requirements, including access controls, data protection and risk assessments. | `guardrails/pii.py`, `guardrails/session_budget.py`, `knowledge/docs/brand-compliance-*.md` | PII redaction before any prompt reaches a provider; per-session budget enforcement; brand/compliance RAG content with mandatory citations. |
| Share knowledge and mentor colleagues to build AI literacy and capability across IT and the wider business. | `docs/adr/`, `docs/superpowers/plans/2026-08-09-campaign-copilot.md` | Documented architecture decisions with explicit trade-offs, and a fully task-broken-down implementation plan — the artifacts a mentor would actually hand a colleague. |

## A little bit about you

| JD requirement | Where it shows up |
|---|---|
| Hands-on experience designing, building and deploying Copilot/agentic AI solutions | This entire project. |
| Strong Python for AI/ML, common ML/data libraries (pandas, NumPy) | `data_pipeline/generate_events.py` (NumPy), `connectors/audience.py` / dashboard code (pandas) throughout. |
| Integrating AI services with enterprise systems via APIs/event-driven architectures | `api/main.py`, connector interfaces. |
| Practical LLMs, prompt engineering, RAG, tools/plugins for agents | `agent/prompts.py`, `agent/tools.py`, `knowledge/`. |
| Familiarity with Azure and Azure OpenAI | `agent/providers/azure_openai.py` as the JD-first provider path (ADR-001). |
| Big data / distributed computing (Spark, Databricks) | `data_pipeline/` (see Databricks-readiness note in `README.md`). |
| Containerisation and DevOps/MLOps tools (Docker, Git, CI/CD, MLflow) | Git + CI/CD + MLflow all present; Docker deliberately dropped for this local demo (ADR-004) — documented as a conscious trade-off, not an omission. |
| Data engineering concepts (ETL/ELT, vector databases) | `data_pipeline/aggregate_audience.py` (ETL), `knowledge/ingest.py` + ChromaDB (vector database). |
