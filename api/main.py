"""FastAPI app. create_app() takes already-built dependencies so tests can
inject fakes without touching Chroma/MLflow/parquet on disk; the module-level
`app` below wires real settings-based dependencies for `uvicorn api.main:app`.
"""

# chromadb must be imported before mlflow/pandas/pyarrow: on Windows, loading
# any of those first poisons onnxruntime's native DLL loading for the rest of
# the process (same cross-import conflict tests/conftest.py documents for
# pyspark vs. chromadb). This module imports ops.mlflow_tracking (-> mlflow)
# at module level below, and _build_real_app() later imports
# connectors.audience (-> pandas), so chromadb has to win the race here too.
import chromadb  # noqa: F401

import json
import time
import uuid

from fastapi import FastAPI, Path
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agent.loop import AgentLoop
from guardrails.audit import AuditLogger
from ops.cost import estimate_tokens
from ops.mlflow_tracking import MlflowRunTracker

# Session IDs are used to build a filesystem path in
# guardrails.audit.AuditLogger._path. Constraining the shape here, at the API
# boundary, means a malformed/path-traversal id (e.g. "../../etc") is
# rejected with a 422 before any streaming has started, rather than
# surfacing deep inside the SSE generator (after a 200 already streamed) or
# as an unhandled 500 on GET /trace/{session_id}.
_SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, pattern=_SESSION_ID_PATTERN)
    message: str


def create_app(
    agent_loop: AgentLoop,
    audit_logger: AuditLogger,
    crm_connector,
    mlflow_tracker: MlflowRunTracker,
    llm_provider_name: str,
    model_name: str,
) -> FastAPI:
    app = FastAPI(title="Campaign Copilot")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/chat")
    def chat(request: ChatRequest):
        session_id = request.session_id or str(uuid.uuid4())
        start = time.monotonic()

        def event_stream():
            tool_call_count = 0
            grounding = 1.0
            token_total = estimate_tokens(request.message)
            for event in agent_loop.run(session_id, request.message):
                if event.type == "tool_call":
                    tool_call_count += 1
                if event.type == "final":
                    grounding = event.data.get("grounding_score", 1.0)
                    token_total += estimate_tokens(event.data.get("text", ""))
                payload = {"session_id": session_id, **event.data}
                yield f"event: {event.type}\ndata: {json.dumps(payload)}\n\n"
            latency = time.monotonic() - start
            mlflow_tracker.log_run(
                session_id=session_id,
                llm_provider=llm_provider_name,
                model_name=model_name,
                tool_call_count=tool_call_count,
                latency_seconds=latency,
                estimated_tokens=token_total,
                grounding_score=grounding,
            )

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    @app.get("/trace/{session_id}")
    def trace(session_id: str = Path(..., pattern=_SESSION_ID_PATTERN)):
        return audit_logger.read_session(session_id)

    @app.get("/crm/{client_name}")
    def crm(client_name: str):
        return crm_connector.get_client_history(client_name)

    return app


def _build_real_app() -> FastAPI:
    from agent.providers.factory import build_provider
    from config.settings import get_settings
    from connectors.audience import SyntheticAudienceConnector
    from connectors.crm import SyntheticCRMConnector
    from connectors.inventory import SyntheticInventoryConnector
    from connectors.pricing import PricingConnector
    from guardrails.session_budget import SessionBudgetTracker
    from knowledge.retriever import ComplianceRetriever

    settings = get_settings()
    provider = build_provider(settings)
    audit_logger = AuditLogger(settings.audit_log_dir)
    loop = AgentLoop(
        provider=provider,
        inventory=SyntheticInventoryConnector(),
        audience=SyntheticAudienceConnector(settings.audience_parquet_path),
        pricing=PricingConnector(),
        retriever=ComplianceRetriever(settings.chroma_dir),
        audit_logger=audit_logger,
        budget_tracker=SessionBudgetTracker(
            settings.max_requests_per_session, settings.max_tool_calls_per_session
        ),
        max_tool_calls=settings.max_tool_calls,
    )
    model_name = {
        "mock": "mock",
        "anthropic": settings.anthropic_model,
        "azure_openai": settings.azure_openai_deployment or "unset",
        "ollama": settings.ollama_model,
    }[settings.llm_provider]
    return create_app(
        agent_loop=loop,
        audit_logger=audit_logger,
        crm_connector=SyntheticCRMConnector(),
        mlflow_tracker=MlflowRunTracker(settings.mlflow_tracking_uri),
        llm_provider_name=settings.llm_provider,
        model_name=model_name,
    )


app = _build_real_app()
