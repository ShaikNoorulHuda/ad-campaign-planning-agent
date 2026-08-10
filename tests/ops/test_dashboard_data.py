import os

from ops.dashboard_data import load_recent_sessions, load_runs
from ops.mlflow_tracking import MlflowRunTracker


def test_load_runs_returns_empty_when_no_experiment(tmp_path):
    # Use file:/// scheme (proper URI format) for Windows path handling in MLflow
    tracking_uri = "file:///" + str(tmp_path / "mlruns").replace("\\", "/")
    result = load_runs(tracking_uri)
    assert result.empty


def test_load_runs_returns_logged_run(tmp_path):
    # Use file:/// scheme (proper URI format) for Windows path handling in MLflow
    tracking_uri = "file:///" + str(tmp_path / "mlruns").replace("\\", "/")
    tracker = MlflowRunTracker(tracking_uri)
    tracker.log_run(
        session_id="s1",
        llm_provider="mock",
        model_name="mock",
        tool_call_count=4,
        latency_seconds=1.0,
        estimated_tokens=100,
        grounding_score=1.0,
    )
    result = load_runs(tracking_uri)
    assert len(result) == 1


def test_load_recent_sessions_orders_most_recent_first(tmp_path):
    audit_dir = str(tmp_path)
    for name in ["old", "new"]:
        path = os.path.join(audit_dir, f"{name}.jsonl")
        with open(path, "w") as f:
            f.write("{}\n")
    os.utime(os.path.join(audit_dir, "old.jsonl"), (1000, 1000))
    os.utime(os.path.join(audit_dir, "new.jsonl"), (2000, 2000))

    result = load_recent_sessions(audit_dir, limit=5)
    assert result[0] == "new"
    assert result[1] == "old"
