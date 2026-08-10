from fastapi.testclient import TestClient

from agent.loop import AgentEvent
from api.main import create_app


class FakeAgentLoop:
    def __init__(self, events):
        self._events = events
        self.calls = []

    def run(self, session_id, message):
        self.calls.append((session_id, message))
        yield from self._events


class FakeAuditLogger:
    def read_session(self, session_id):
        return [
            {"session_id": session_id, "event_type": "tool_call", "payload": {}, "timestamp": "t"}
        ]


class FakeCRM:
    def get_client_history(self, client_name):
        return {"client_name": client_name, "past_campaigns": [], "is_returning_client": False}


class FakeMlflowTracker:
    def __init__(self):
        self.logged = []

    def log_run(self, **kwargs):
        self.logged.append(kwargs)


def make_client(events):
    loop = FakeAgentLoop(events)
    tracker = FakeMlflowTracker()
    app = create_app(
        agent_loop=loop,
        audit_logger=FakeAuditLogger(),
        crm_connector=FakeCRM(),
        mlflow_tracker=tracker,
        llm_provider_name="mock",
        model_name="mock",
    )
    return TestClient(app), loop, tracker


def test_health():
    client, _, _ = make_client(events=[])
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_streams_events_and_logs_mlflow_run():
    events = [
        AgentEvent("tool_call", {"id": "1", "name": "check_inventory", "arguments": {}}),
        AgentEvent("tool_result", {"id": "1", "name": "check_inventory", "result": {}}),
        AgentEvent("final", {"text": "Proposal text.", "grounding_score": 1.0}),
    ]
    client, loop, tracker = make_client(events)

    response = client.post("/chat", json={"session_id": "s1", "message": "plan a campaign"})
    assert response.status_code == 200
    body = response.text
    assert "event: tool_call" in body
    assert "event: final" in body
    assert "Proposal text." in body
    assert loop.calls == [("s1", "plan a campaign")]
    assert len(tracker.logged) == 1
    assert tracker.logged[0]["grounding_score"] == 1.0


def test_chat_generates_session_id_when_absent():
    events = [AgentEvent("final", {"text": "ok", "grounding_score": 1.0})]
    client, loop, _ = make_client(events)
    client.post("/chat", json={"message": "hi"})
    generated_session_id = loop.calls[0][0]
    assert generated_session_id  # non-empty, generated


def test_trace_returns_audit_log():
    client, _, _ = make_client(events=[])
    response = client.get("/trace/s1")
    assert response.status_code == 200
    assert response.json()[0]["session_id"] == "s1"


def test_crm_endpoint():
    client, _, _ = make_client(events=[])
    response = client.get("/crm/Northwind Retail")
    assert response.status_code == 200
    assert response.json()["client_name"] == "Northwind Retail"


def test_chat_rejects_invalid_session_id_before_streaming():
    events = [AgentEvent("final", {"text": "ok", "grounding_score": 1.0})]
    client, loop, _ = make_client(events)
    response = client.post(
        "/chat", json={"session_id": "../../etc/passwd", "message": "plan a campaign"}
    )
    assert response.status_code == 422
    assert loop.calls == []


def test_trace_rejects_invalid_session_id():
    client, _, _ = make_client(events=[])
    # No literal slash (that would fail path routing with a 404 rather than
    # reaching the pydantic pattern validation) -- other disallowed
    # characters are enough to exercise the 422 path-param validation.
    response = client.get("/trace/not..valid$$id")
    assert response.status_code == 422


def test_build_real_app_resolves_model_name_for_every_provider(tmp_path, monkeypatch):
    """Regression test: _build_real_app()'s model_name lookup must have an
    entry for every value config.settings.Settings.llm_provider accepts, or
    the app crashes at import time (uvicorn startup) with a KeyError before
    a single request is ever served -- exactly what happened when "ollama"
    was added to build_provider()/factory.py but the app-wiring dict here
    wasn't updated to match. Exercises the real construction path (real
    Chroma/MLflow/connectors, only the LLM network calls are avoided by
    never actually calling .chat()), not the create_app() fakes-DI path
    the rest of this file uses.
    """
    import chromadb  # noqa: F401  (import before pandas -- see tests/conftest.py)

    from config.settings import get_settings

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "data" / "chroma"))
    monkeypatch.setenv("AUDIT_LOG_DIR", str(tmp_path / "data" / "audit"))
    monkeypatch.setenv(
        "AUDIENCE_PARQUET_PATH", str(tmp_path / "data" / "audience" / "aggregated.parquet")
    )
    mlflow_uri = "file:///" + str(tmp_path / "data" / "mlruns").replace("\\", "/")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", mlflow_uri)

    provider_configs = [
        {"LLM_PROVIDER": "mock"},
        {"LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "test-key"},
        {
            "LLM_PROVIDER": "azure_openai",
            "AZURE_OPENAI_API_KEY": "k",
            "AZURE_OPENAI_ENDPOINT": "https://x.openai.azure.com",
            "AZURE_OPENAI_DEPLOYMENT": "gpt-4o",
        },
        {"LLM_PROVIDER": "ollama"},
    ]

    for config in provider_configs:
        for key, value in config.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()
        try:
            import api.main as api_main_module

            app = api_main_module._build_real_app()
        finally:
            get_settings.cache_clear()
        assert app is not None, f"failed for {config['LLM_PROVIDER']}"
