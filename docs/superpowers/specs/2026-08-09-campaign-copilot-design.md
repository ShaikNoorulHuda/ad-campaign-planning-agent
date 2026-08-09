# Campaign Copilot — Design Spec

Date: 2026-08-09
Status: Approved, ready for implementation planning

## 1. Purpose

Campaign Copilot is an agentic AI assistant for planning Digital Out-of-Home (DOOH)
advertising campaigns. A media planner describes a brief in natural language ("plan a
4-week campaign in Zone X, budget £50k, audience commuters") and gets back a grounded,
cited, auditable campaign proposal, with the full tool-call reasoning trace visible.

This is a portfolio MVP built to demonstrate production-grade agentic AI / Copilot
engineering for a specific job application (see §9, Target Role). It is an independent
demo built entirely on synthetic, generated data. **It is not affiliated with, and does
not use any real data or systems from, JCDecaux.**

## 2. Non-goals / explicit scope boundaries

- No real advertiser data, no real screen inventory, no real pricing — all synthetic.
- No production-grade auth, multi-tenancy, or horizontal scaling — single-user local demo.
- No fine-tuning or custom model training.
- No off-the-shelf agent framework (LangChain/CrewAI/AutoGen) — explicit, inspectable
  tool-calling loop instead (see ADR-002).
- Depth is concentrated on: agent core, RAG, one connector done deeply (others thinner
  but real), and the monitoring dashboard — not spread evenly across all six modules.
  Where something is intentionally thin, the README says so and states what a
  production version would add.

## 3. Architecture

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

No Docker. `scripts/run.ps1` / `run.sh` starts FastAPI, the React dev server, the
Streamlit ops dashboard, and `mlflow ui`, all as local processes against local venvs —
this was an explicit change from the original all-Docker plan (see ADR-004). CI
(GitHub Actions) still runs lint + test + an import/build-check step without needing
Docker.

## 4. Repo layout

```
dooh-campaign-copilot/
  config/              pydantic-settings: provider choice, API keys, chroma path,
                        mlflow uri, data dir, max_tool_calls, session budgets — loads
                        from .env
  agent/
    loop.py            tool-calling orchestration loop
    tools.py           JSON tool schemas + dispatch table, mapped 1:1 to connector
                        methods — visible, inspectable artifact
    providers/          anthropic.py, azure_openai.py, mock.py — all implement
                        LLMProvider
    prompts.py          system prompt, carries an explicit version string
  connectors/           inventory.py, audience.py, pricing.py, crm.py — each a small
                        Protocol interface + SyntheticXConnector impl, with a code
                        comment marking the swap point for a real API
  knowledge/            synthetic SOPs, brand/creative compliance rules, 4 past-campaign
                        case studies (markdown) + chroma ingest script
  data_pipeline/        PySpark job: raw synthetic events -> aggregated dwell-time /
                        impressions parquet, config-swappable I/O (Databricks-ready,
                        documented not built)
  ops/                  MLflow helpers, Streamlit monitoring dashboard, audit-log reader
  guardrails/            input/output validators, PII redaction (applied before any
                        prompt leaves the process, and again on stored/displayed
                        content), refusal rules, session budget enforcement, grounding
                        checker + repair pass, audit logger (source of truth for trace
                        replay and the ops dashboard)
  api/                   FastAPI: /chat (SSE: tool_call/tool_result/final events),
                        /trace/{session_id} (replay from audit log), /health
  frontend/               React chat UI, trace panel driven off the same /chat SSE
                        stream
  data/                   gitignored: chroma persistence, mlruns/, spark parquet output,
                        audit logs
  tests/                  unit tests per module, agent-loop tests (mock provider only),
                        one end-to-end integration test, one RAG retrieval sanity test
  docs/
    adr/                 ADR-001..004
    jd-mapping.md
    talking-points.md
  scripts/                run.ps1 / run.sh, demo.ps1 / demo.sh, prepare-data (spark job
                        runner), seed-knowledge (chroma ingest)
  .env.example
  .github/workflows/ci.yml
  README.md
```

## 5. Agent core — genuine tool selection, not a fixed pipeline

The agent loop executes whatever tool the LLM calls next, in whatever order, including
repeats, until the LLM returns final text or `max_tool_calls` (config, default 12) is
reached. This is a deliberate choice: a hardcoded step sequence with the LLM only
filling parameters would be safer but would not actually demonstrate agentic
orchestration, which is the core thing the target role tests for.

The system prompt lists all tools (`check_inventory`, `get_audience_data`,
`calculate_pricing`, `search_compliance`) with guidance on typical order, plus two
behavioral rules baked into the prompt:

- **Budget overrun rule**: if `calculate_pricing` returns a total exceeding the stated
  budget, the agent must not just report failure. It drops the lowest-priority channel
  or trims weeks, then re-calls `calculate_pricing`, and explains the trade-off made in
  the final proposal. This is the concrete "real reasoning" demo beat — a genuine
  multi-step agentic decision, not just tool execution.
- **Give-up rule**: if `max_tool_calls` is reached before a final answer, stop and tell
  the user honestly what was and wasn't established. Never fabricate a proposal from
  partial data.

**Mock provider**: a rule-based policy engine implementing the same tool-selection
logic — including deliberately triggering the over-budget branch on the canonical demo
brief — so the default zero-API-key run exercises the identical code path a real LLM
would take, not canned text. Swapping in a real Anthropic or Azure OpenAI key changes
nothing structural, only which adapter answers `LLMProvider.chat()`.

**Streaming model**: `tool_call` / `tool_result` events stream live over SSE as
progress (they're just execution log entries as they happen). The final proposal text
is generated in full server-side, then guardrails runs against it synchronously
(grounding check + repair pass, refusal check, PII scrub), and only the
guardrail-approved text is sent to the client — chunked over the same SSE stream as
`final` events for a typing-effect UI, not raw live LLM tokens. This resolves the
apparent conflict between "validate before send" and "stream live": progress streams
live, content streams only after validation.

## 6. Connectors

Each connector is a small `Protocol` interface plus a `SyntheticXConnector`
implementation, with an inline comment marking exactly where a real API call would
replace the synthetic logic.

- **InventoryConnector**: synthetic screen/slot availability by channel (Roadside,
  Rail, Mall, Airport) and zone. Built with the most depth of the four (per the
  "depth over breadth" priority) — realistic slot/pricing tiers, zone capacity limits.
- **AudienceConnector**: reads pre-aggregated parquet written by the PySpark batch job
  (dwell-time, impressions by zone + channel + audience segment).
- **PricingConnector**: rate-card style pricing logic, channel/zone/duration based.
- **CRMConnector**: synthetic client/campaign history — thinnest of the four, present
  and real but intentionally shallow; README states what production would add (real
  CRM API, campaign performance history feeding back into planning).

## 7. RAG knowledge base

Synthetic SOPs, brand/creative compliance rules, and 4 past-campaign case studies,
indexed into ChromaDB (pattern reused from the narrativeiq repo's in-memory Chroma
client + embedder). Every claim in the agent's proposal that touches brand/compliance
guidance must cite the specific knowledge-doc id that supports it. `search_compliance`
returns chunks with doc id + source, which the agent must reference by id in the final
text — this is what the grounding checker verifies against.

## 8. Guardrails

- **Session ID**: UUID generated on the first message of a conversation, threaded
  through every SSE event, every tool call, every audit log line, and every MLflow run
  tag. `/trace/{session_id}` replays purely from the audit log.
- **PII redaction, applied twice**: once on the user's raw brief before it enters any
  prompt sent to a provider (Anthropic, Azure, or mock alike — nothing unredacted
  leaves the process), and again on stored/displayed content. Docs state plainly that
  regex-based detection is leaky (misses names, false-positives on numbers) and that
  production would use Presidio or a cloud DLP API.
- **Input validation / refusal**: out-of-scope requests (legal/financial advice, etc.)
  get a canned refusal, logged, and never reach the tool loop.
- **Loop guard**: `max_tool_calls` cap, exits via the give-up rule.
- **Per-session budget**: config-driven `max_requests_per_session` and
  `max_tool_calls_per_session`, enforced in `guardrails/` — not left as an infra
  concern. Matters directly if this is ever exposed behind a public tunnel for a demo.
  Once hit, further processing is refused with a clear message, logged.
- **Grounding check + repair pass**: guardrails scans the final text for
  factual/numeric claims lacking a nearby citation. If any are found, one repair
  re-prompt goes back to the agent ("these claims need a citation or must be removed"),
  it regenerates, and the check runs once more. If it still fails after the repair
  pass, the response ships with an explicit disclaimer banner prepended — never
  silently, never hard-failed entirely.
- **Connector failures**: a typed `ConnectorError` surfaces to the LLM as a tool_result
  error, not a crash — the agent can adapt or report honestly instead of the request
  dying.

## 9. Target role (context for docs, not shipped as marketing copy)

This build is scoped against a real posting: JCDecaux UK, "AI Engineer" (Copilot /
agentic AI focus), London Paddington, req JR101697. Full text is kept in
`docs/jd-mapping.md` alongside the bullet-by-bullet module mapping. `docs/
talking-points.md` connects design decisions here to the candidate's real prior
experience, kept generic/anonymized (no company names or hard metrics) per explicit
instruction — categories: large-scale data engineering pipelines, customer-experience
analytics, applied NLP research.

## 10. MLOps & observability

- **MLflow**: each agent run logs the provider used, system prompt version, model
  name/temperature, session ID as a run tag, and metrics — total tool calls, latency,
  estimated token cost, grounding score. Local file-backed tracking store
  (`data/mlruns/`), `mlflow ui` run via script, no separate MLflow service.
- **Streamlit `/ops` dashboard**: reads MLflow runs and the audit log JSONL directly —
  same audit log is the single source of truth for both `/trace/{session_id}` and this
  dashboard, no duplicate logging paths. Shows latency distribution, token cost per
  request, grounding score trend, and a per-session drill-down.
- **Prompt/config versioning**: `agent/prompts.py` carries an explicit version string;
  changing it is a logged MLflow parameter, not a silent edit.

## 11. Testing strategy

- Unit tests per connector (deterministic given a seed/input), per guardrail function
  (PII regex cases, refusal classifier, grounding-check scorer against known
  cited/uncited fixtures), tool schema validation against connector signatures, config
  loading.
- Agent loop tests against the mock provider only (deterministic, no network): assert
  the over-budget branch fires on the canonical brief, assert the loop guard trips
  against a provider stubbed to call tools forever, assert the give-up path never
  fabricates numbers.
- One end-to-end integration test: POST the canonical brief to `/chat` (FastAPI
  TestClient, mock provider), assert the final response has at least one citation per
  claim-bearing sentence, assert the audit log for that session has an entry for every
  tool call.
- One RAG retrieval sanity test: seed Chroma with the known docs, assert
  `search_compliance` returns the expected doc for a known query.
- CI (`.github/workflows/ci.yml`): ruff/black lint, pytest, then an import/build-check
  step — no Docker build step.

## 12. Documentation deliverables

- `README.md`: the architecture diagram above, setup/run via `scripts/run.ps1`, the
  JCDecaux-independence disclaimer, and the literal `scripts/demo.ps1` command as the
  "try it in 5 minutes" line.
- `docs/adr/`: ADR-001 LLM provider abstraction, ADR-002 explicit tool-calling loop
  over an off-the-shelf agent framework, ADR-003 ChromaDB choice, ADR-004 no-Docker
  native run (with trade-offs noted — this superseded the original all-Docker plan
  after explicit direction mid-design).
- `docs/jd-mapping.md`: table mapping each bullet of JR101697 to the specific
  module/file demonstrating it.
- `docs/talking-points.md`: 3-4 STAR-format points, generic/anonymized background,
  tied to real design decisions in this build.

## 13. Definition of done

- `scripts/run.ps1` (and `run.sh`) starts the full stack as local processes — FastAPI,
  React dev server, Streamlit ops dashboard, MLflow UI.
- `scripts/demo.ps1` fires the canonical brief and prints the tool-call trace — doubles
  as smoke test and CTO-facing demo command.
- One true end-to-end scenario works with zero API keys (mock provider), and works
  unmodified with real Anthropic or Azure OpenAI keys supplied via `.env`.
- All docs above exist and match what was actually built — no aspirational claims.

## 14. Key decisions log (for traceability into ADRs)

| Decision | Choice | Why |
|---|---|---|
| Agent loop structure | Provider-agnostic loop + typed tool registry | Inspectable trace, no framework lock-in |
| Mock LLM behavior | Scripted deterministic policy engine, not transcript replay | Exercises real code path with zero API cost |
| PySpark depth | Real local batch job, config-swappable I/O | Matches JD's Spark/Databricks bullet literally |
| Frontend | React for chat UI, Streamlit for ops dashboard only | More "real product" feel for the primary demo surface |
| Run method | Native scripts, no Docker | Explicit user direction mid-design, supersedes original spec |
| Tool selection | Genuine LLM-chosen order, not fixed pipeline | Directly demonstrates agentic orchestration, the JD's core ask |
| Trace delivery | Folded into `/chat` SSE stream; `/trace/{id}` is replay-only | Avoids stitching two live request lifecycles in the frontend |
