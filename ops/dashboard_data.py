"""Data-loading functions for the ops dashboard, kept separate from the
Streamlit rendering in ops/dashboard.py so this logic is unit-testable."""

import glob
import os

import mlflow
import pandas as pd

EXPERIMENT_NAME = "campaign-copilot"


def load_runs(tracking_uri: str) -> pd.DataFrame:
    mlflow.set_tracking_uri(tracking_uri)
    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        return pd.DataFrame()
    return mlflow.search_runs(experiment_ids=[experiment.experiment_id])


def load_recent_sessions(audit_log_dir: str, limit: int = 20) -> list[str]:
    paths = glob.glob(os.path.join(audit_log_dir, "*.jsonl"))
    paths.sort(key=os.path.getmtime, reverse=True)
    return [os.path.splitext(os.path.basename(p))[0] for p in paths[:limit]]
