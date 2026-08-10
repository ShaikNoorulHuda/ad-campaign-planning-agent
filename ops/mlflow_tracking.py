"""MLflow experiment tracking — prompt/config versions and per-run metrics.

Local file-backed tracking store (data/mlruns), no separate MLflow service.
This is the concrete answer to "how prompt/config versions are tracked":
agent.prompts.PROMPT_VERSION is logged as a run parameter on every request.
"""

import mlflow

from agent.prompts import PROMPT_VERSION

EXPERIMENT_NAME = "campaign-copilot"


class MlflowRunTracker:
    def __init__(self, tracking_uri: str):
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(EXPERIMENT_NAME)

    def log_run(
        self,
        session_id: str,
        llm_provider: str,
        model_name: str,
        tool_call_count: int,
        latency_seconds: float,
        estimated_tokens: int,
        grounding_score: float,
    ) -> None:
        with mlflow.start_run(run_name=session_id):
            mlflow.set_tag("session_id", session_id)
            mlflow.log_param("prompt_version", PROMPT_VERSION)
            mlflow.log_param("llm_provider", llm_provider)
            mlflow.log_param("model_name", model_name)
            mlflow.log_metric("tool_call_count", tool_call_count)
            mlflow.log_metric("latency_seconds", latency_seconds)
            mlflow.log_metric("estimated_tokens", estimated_tokens)
            mlflow.log_metric("grounding_score", grounding_score)
