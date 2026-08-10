import mlflow

from ops.mlflow_tracking import MlflowRunTracker


def test_log_run_creates_queryable_run(tmp_path):
    # Use file:/// scheme (proper URI format) for Windows path handling in MLflow
    tracking_uri = "file:///" + str(tmp_path / "mlruns").replace("\\", "/")
    tracker = MlflowRunTracker(tracking_uri=tracking_uri)
    tracker.log_run(
        session_id="session-1",
        llm_provider="mock",
        model_name="mock",
        tool_call_count=4,
        latency_seconds=1.23,
        estimated_tokens=500,
        grounding_score=0.9,
    )

    mlflow.set_tracking_uri(tracking_uri)
    experiment = mlflow.get_experiment_by_name("campaign-copilot")
    assert experiment is not None
    runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id])
    assert len(runs) == 1
    assert runs.iloc[0]["tags.session_id"] == "session-1"
    assert runs.iloc[0]["params.llm_provider"] == "mock"
    assert runs.iloc[0]["metrics.grounding_score"] == 0.9
