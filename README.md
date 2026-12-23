# Campaign Copilot

An agentic AI assistant for planning Digital Out-of-Home (DOOH) advertising
campaigns. Describe a brief in natural language and get a grounded, cited,
auditable campaign proposal, with the full tool-call reasoning trace visible.

> **This is an independent portfolio demo built entirely on synthetic,
> generated data.** It is not affiliated with, endorsed by, and does not use
> any real data or systems from JCDecaux. It was built to demonstrate
> agentic AI / Copilot engineering practice against a real job posting
> (see `docs/jd-mapping.md`).

## Architecture

```mermaid
flowchart TB
    UI["React chat UI\n(agent trace panel)"] -->|REST + SSE| API["FastAPI backend"]
    API --> AGENT["Agent core\n(tool-calling loop)"]
    AGENT --> PROV["LLMProvider interface"]
    PROV --> ANT["Anthropic adapter"]
    PROV --> AZ["Azure OpenAI adapter"]
    PROV --> MOCK["Mock adapter\n(deterministic policy engine, no keys)"]
    AGENT --> TOOLS["Tool registry (agent/tools.py)"]
    TOOLS --> INV["InventoryConnector"]
    TOOLS --> AUD["AudienceConnector"]
    TOOLS --> PRICE["PricingConnector"]
    TOOLS --> CRM["CRMConnector"]
    TOOLS --> RAG["RAG retriever"]
    RAG --> CHROMA[("ChromaDB\n(data/chroma)")]
    AUD --> SPARK["PySpark batch job"] --> PARQUET[("synthetic events\n-> aggregated parquet\n(data/audience)")]
    AGENT --> GUARD["Guardrails\n(input/output validation,\nPII redaction, session budget,\naudit log)"]
    AGENT --> MLFLOW["MLflow\n(data/mlruns)"]
    API --> OPS["Streamlit /ops dashboard\n(latency, cost, grounding score)"]
    GUARD --> AUDITLOG[("audit log\ndata/audit/*.jsonl")]
```

No Docker. Everything runs as native local processes.

## Tools and technology

| Area | Technology |
|---|---|
| Agent | Custom tool-calling loop behind an `LLMProvider` interface: Anthropic, Azure OpenAI, or a deterministic mock that needs no keys |
| Retrieval | ChromaDB vector store over campaign policy and rate-card documents, with cited answers |
| Data | PySpark batch job aggregating synthetic audience events to Parquet (pandas, PyArrow); Databricks-ready entry point |
| Guardrails | Input and output validation, PII redaction, per-session budget, grounding score, JSONL audit log |
| Observability | MLflow run tracking, Streamlit ops dashboard for latency, cost and grounding |
| API and UI | FastAPI with server-sent events, React + Vite chat UI with a live agent trace panel |
| Testing | pytest (105 tests), pytest-asyncio, Vitest, ruff, black, GitHub Actions workflow |

## Try it in 5 minutes

Prerequisites: Python 3.11, Node.js 20, a JDK (required by PySpark's local
mode — any JDK 11/17 works).

```bash
git clone <this-repo> && cd dooh-campaign-copilot
python -m venv .venv && .venv\Scripts\activate   # or source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env    # or: cp .env.example .env — defaults to mock provider, no keys needed

python scripts/prepare_data.py     # generates synthetic events, runs the Spark job, seeds Chroma
powershell -File scripts/run.ps1   # or: ./scripts/run.sh — starts API, frontend, ops dashboard, MLflow UI
```

Then, in another terminal:

```bash
powershell -File scripts/demo.ps1  # or: ./scripts/demo.sh
```

This fires *"Plan a 4-week campaign in Zone X, budget £50k, audience
commuters."* at the running API and prints the full tool-call trace ending
in a cited proposal. Or open http://localhost:5173 and type it into the chat
UI yourself — the trace panel on the right shows the same thing live.

- Frontend: http://localhost:5173
- API: http://localhost:8000 (docs at `/docs`)
- Ops dashboard: http://localhost:8501
- MLflow UI: http://localhost:5000

### Windows-specific setup notes

If you're running on Windows, PySpark's local mode has some additional prerequisites beyond the standard Python/Node setup:

- **JDK**: This project used Eclipse Temurin 17 (installable via `winget install --id EclipseAdoptium.Temurin.17.JDK`). After installation, set `JAVA_HOME` to the JDK's install path (e.g., `C:\Program Files\Eclipse Adoptium\jdk-17.0.x\`).

- **Hadoop native Windows support**: PySpark bundles Hadoop JARs but not the native Windows binaries (`winutils.exe` and `hadoop.dll`). These need to be sourced separately — a community-maintained source is the [`cdarlint/winutils`](https://github.com/cdarlint/winutils) GitHub repository with prebuilt binaries per Hadoop version. Check the version bundled with your PySpark installation by looking at a `hadoop-client-api-*.jar` filename in your `.venv\Lib\site-packages\pyspark\jars\` folder (e.g., `3.3.6`). Download the matching version's `bin/` folder from the cdarlint repo, and set `HADOOP_HOME` to the parent directory containing that `bin/` folder. Then add `%HADOOP_HOME%\bin` to your `PATH`.

- **Spark URL hostname validation**: Spark builds its driver URL from the machine hostname, and fails with "Invalid Spark URL" when that hostname has characters invalid in a URL (e.g., an underscore). `data_pipeline.aggregate_audience.local_spark_session()` pins the driver to `127.0.0.1`, so the project's own scripts and tests no longer need `SPARK_LOCAL_IP`; set `SPARK_LOCAL_IP=127.0.0.1` only for ad-hoc PySpark code that builds its own session.

- **Environment variables scope**: `JAVA_HOME` and `HADOOP_HOME`+`PATH` must be set in whatever terminal session runs `scripts/prepare_data.py`, `pytest`, or any other PySpark-touching code — they don't need to be global/permanent, but must be present in that session's environment.

## Using a real LLM instead of the mock

Set `LLM_PROVIDER=anthropic` (with `ANTHROPIC_API_KEY`) or
`LLM_PROVIDER=azure_openai` (with `AZURE_OPENAI_API_KEY`,
`AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`) in `.env`. Nothing else
changes — `agent/loop.py` and every tool/guardrail are provider-agnostic
(see `docs/adr/001-llm-provider-abstraction.md`).

**Or run fully local, no API key at all, via [Ollama](https://ollama.com):**
set `LLM_PROVIDER=ollama` (`OLLAMA_BASE_URL` defaults to
`http://localhost:11434/v1`, `OLLAMA_MODEL` defaults to `qwen2.5:7b`).
Requires Ollama running locally (`ollama serve`, or the desktop app) with a
tool-calling-capable model pulled (`ollama pull qwen2.5:7b`) — small models
with weak function-calling support (e.g. `llama3.2:1b`) may not reliably
emit tool calls, in which case the agent will hit its `max_tool_calls`
guard and give an honest partial answer rather than a proposal. Unlike the
mock provider, a real local model genuinely parses free-text briefs — it
isn't limited to the mock's regex-matched phrasing.

## Project layout

See `docs/superpowers/plans/2026-08-09-campaign-copilot.md` for the full
file map and task-by-task build history. Top-level: `agent/` (orchestration
loop, providers, tools, prompts), `connectors/` (synthetic
inventory/audience/pricing/CRM), `knowledge/` (RAG content + Chroma
ingest), `data_pipeline/` (PySpark audience aggregation),
`guardrails/` (PII, refusal, budget, grounding, audit log), `ops/` (MLflow
tracking, Streamlit dashboard), `api/` (FastAPI), `frontend/` (React).

## Databricks readiness (PySpark pipeline)

`data_pipeline/aggregate_audience.py`'s `run_aggregation(spark, raw_events_path,
output_path)` takes an already-built `SparkSession` and plain paths — it
makes no local-filesystem-only assumption. On Databricks, the caller passes
the cluster's shared session and DBFS/Unity Catalog paths instead of local
ones; the aggregation logic itself is unchanged. Only `scripts/prepare_data.py`
(the local orchestration wrapper) would be replaced by a Databricks job/notebook.

## Known limitations (by design — depth was prioritized over breadth)

- **PII redaction** (`guardrails/pii.py`) is regex-based: it misses names
  and context-dependent identifiers, and can false-positive on ordinary
  numbers. Production would use Microsoft Presidio or a cloud DLP API.
- **Grounding check** (`guardrails/grounding.py`) is a keyword-and-bracket
  heuristic, not a semantic entailment check. It's an inspectable proxy for
  hallucination risk, not a guarantee.
- **Session budget tracking** (`guardrails/session_budget.py`) is
  in-memory, single-process. A production deployment (or this demo exposed
  behind a public tunnel) would move it to a shared store like Redis.
- **CRMConnector** is the thinnest connector — present, tested, and
  reachable via `GET /crm/{client_name}`, but not wired into the agent's
  tool loop (the canonical scenario has no client name to look up).
- **Frontend test coverage** is limited to the SSE-parsing logic
  (`frontend/src/sse.js`); `App.jsx` is verified by running it, not by an
  automated component test suite.
- **Refusal detection** (`guardrails/refusal.py`) is keyword-based; a
  production system would use a small classifier or an LLM-based intent
  check.

## What a production version would add

Real API connectors behind the same interfaces (see the "swap point"
comments in each `connectors/*.py` file), a shared session-budget store,
Presidio-based PII redaction, a semantic grounding check, multi-tenant auth,
and Databricks-hosted Spark jobs instead of the local `scripts/prepare_data.py`
wrapper.
