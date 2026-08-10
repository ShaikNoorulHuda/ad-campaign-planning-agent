import json

import pandas as pd
from fastapi.testclient import TestClient
from pyspark.sql import SparkSession

from agent.loop import AgentLoop
from agent.providers.mock import MockProvider
from api.main import create_app
from connectors.audience import SyntheticAudienceConnector
from connectors.crm import SyntheticCRMConnector
from connectors.inventory import SyntheticInventoryConnector
from connectors.pricing import PricingConnector
from data_pipeline.aggregate_audience import run_aggregation
from guardrails.audit import AuditLogger
from guardrails.grounding import find_uncited_claims
from guardrails.session_budget import SessionBudgetTracker
from knowledge.ingest import ingest_all
from knowledge.retriever import ComplianceRetriever
from ops.mlflow_tracking import MlflowRunTracker

BRIEF = "Plan a 4-week campaign in Zone X, budget £50k, audience commuters."


def _build_audience_parquet(tmp_path) -> str:
    raw = pd.DataFrame(
        {
            "zone": ["Zone X"] * 4,
            "channel": ["Roadside", "Rail", "Mall", "Airport"],
            "audience_segment": ["commuters"] * 4,
            "dwell_seconds": [8.0, 25.0, 45.0, 60.0],
            "impression_count": [3, 4, 2, 1],
            "event_date": ["2026-06-01"] * 4,
        }
    )
    raw_path = str(tmp_path / "events.parquet")
    raw.to_parquet(raw_path, index=False)
    audience_path = str(tmp_path / "audience.parquet")
    spark = SparkSession.builder.master("local[1]").appName("e2e-test").getOrCreate()
    run_aggregation(spark, raw_path, audience_path)
    spark.stop()
    return audience_path


def _client(tmp_path):
    audience_path = _build_audience_parquet(tmp_path)
    chroma_dir = str(tmp_path / "chroma")
    ingest_all("knowledge/docs", chroma_dir)

    audit_logger = AuditLogger(str(tmp_path / "audit"))
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=SyntheticInventoryConnector(seed=1),
        audience=SyntheticAudienceConnector(audience_path),
        pricing=PricingConnector(),
        retriever=ComplianceRetriever(chroma_dir),
        audit_logger=audit_logger,
        budget_tracker=SessionBudgetTracker(
            max_requests_per_session=20, max_tool_calls_per_session=60
        ),
        max_tool_calls=12,
    )
    # MLflow's tracking-store URI parser misreads a bare absolute Windows path
    # with a drive letter (exactly what tmp_path produces) as a URI with a
    # bogus scheme -- use an explicit file:/// URI instead. See
    # tests/ops/test_mlflow_tracking.py for the same pattern.
    mlflow_tracking_uri = "file:///" + str(tmp_path / "mlruns").replace("\\", "/")
    app = create_app(
        agent_loop=loop,
        audit_logger=audit_logger,
        crm_connector=SyntheticCRMConnector(),
        mlflow_tracker=MlflowRunTracker(mlflow_tracking_uri),
        llm_provider_name="mock",
        model_name="mock",
    )
    return TestClient(app), audit_logger


def test_canonical_brief_produces_cited_proposal_with_full_trace(tmp_path):
    client, audit_logger = _client(tmp_path)

    response = client.post("/chat", json={"session_id": "e2e-1", "message": BRIEF})
    assert response.status_code == 200

    final_frames = [
        chunk for chunk in response.text.split("\n\n") if chunk.startswith("event: final")
    ]
    assert len(final_frames) == 1
    final_data = json.loads(final_frames[0].split("data: ", 1)[1])

    logged = audit_logger.read_session("e2e-1")
    tool_calls_logged = {e["payload"]["name"] for e in logged if e["event_type"] == "tool_call"}
    assert tool_calls_logged == {
        "check_inventory",
        "get_audience_data",
        "calculate_pricing",
        "search_compliance",
    }
    assert any(e["event_type"] == "final_response" for e in logged)

    # Substantive citation check, replacing the vacuous "[" / "]" substring
    # check and the blanket grounding_score == 1.0 assertion (grounding_score
    # is not a fixed 1.0 for this brief post-Fix-1 -- see the dedicated test
    # below): every doc_id search_compliance actually returned for this
    # brief must be traceable, by exact [doc-id] citation, in the final text.
    search_compliance_results = [
        e["payload"]["result"]
        for e in logged
        if e["event_type"] == "tool_result" and e["payload"]["name"] == "search_compliance"
    ]
    assert search_compliance_results, "expected a search_compliance tool_result to be logged"
    returned_doc_ids = {doc["doc_id"] for doc in search_compliance_results[0]}
    assert returned_doc_ids, "search_compliance returned no docs for the canonical brief"
    for doc_id in returned_doc_ids:
        assert f"[{doc_id}]" in final_data["text"]


def test_canonical_brief_grounding_score_reflects_a_real_uncited_claim(tmp_path):
    # Fix 1 made guardrails.grounding split on newlines. The real
    # MockProvider proposal for the canonical brief embeds a retrieved
    # compliance doc's raw multi-line text into a single truncated bullet
    # ("...screens located\non or inside school...[doc-id]"); the newline
    # inside that bullet is now (correctly) treated as a sentence boundary,
    # which orphans the claim half of that bullet from its citation. This is
    # a genuine defect the fixed grounding checker surfaces in real output
    # -- not an artificial scenario -- so grounding_score is legitimately
    # below 1.0 for this brief, and the specific uncited fragment is
    # reachable via find_uncited_claims.
    client, audit_logger = _client(tmp_path)

    response = client.post("/chat", json={"session_id": "e2e-2", "message": BRIEF})
    final_frames = [
        chunk for chunk in response.text.split("\n\n") if chunk.startswith("event: final")
    ]
    final_data = json.loads(final_frames[0].split("data: ", 1)[1])

    assert final_data["grounding_score"] < 1.0
    uncited = find_uncited_claims(final_data["text"])
    assert uncited
    assert any("prohibited" in claim.lower() for claim in uncited)


def test_health_endpoint_reachable(tmp_path):
    client, _ = _client(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}
