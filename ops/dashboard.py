"""Streamlit ops dashboard — latency, cost, grounding score trend, and a
per-session drill-down. Reads the same MLflow runs and audit log that
/trace/{session_id} uses, so there is exactly one source of truth for both.

Run: `streamlit run ops/dashboard.py` (scripts/run.ps1 / run.sh do this for
you as part of the full local stack).
"""

import streamlit as st

from config.settings import get_settings
from guardrails.audit import AuditLogger
from ops.cost import estimate_cost_usd
from ops.dashboard_data import load_recent_sessions, load_runs

st.set_page_config(page_title="Campaign Copilot — Ops", page_icon="📊")
st.title("Campaign Copilot — Ops Dashboard")

settings = get_settings()
runs = load_runs(settings.mlflow_tracking_uri)

if runs.empty:
    st.info("No runs logged yet — send a chat request first (try scripts/demo.ps1).")
else:
    col1, col2, col3 = st.columns(3)
    col1.metric("Median latency (s)", round(runs["metrics.latency_seconds"].median(), 2))
    col2.metric("Median grounding score", round(runs["metrics.grounding_score"].median(), 2))
    total_cost = sum(
        estimate_cost_usd(int(tokens), provider)
        for tokens, provider in zip(runs["metrics.estimated_tokens"], runs["params.llm_provider"])
    )
    col3.metric("Est. total cost (USD)", round(total_cost, 4))

    st.subheader("Latency over time")
    st.line_chart(runs.set_index("start_time")["metrics.latency_seconds"])

    st.subheader("Grounding score over time")
    st.line_chart(runs.set_index("start_time")["metrics.grounding_score"])

    st.subheader("Recent sessions")
    audit_logger = AuditLogger(settings.audit_log_dir)
    for session_id in load_recent_sessions(settings.audit_log_dir):
        with st.expander(session_id):
            for event in audit_logger.read_session(session_id):
                st.json(event)
