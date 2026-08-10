# ADR-004: No Docker — Native Run Scripts

## Status
Accepted (supersedes the original all-Docker plan)

## Context
The original scope called for Docker + docker-compose as the one-command
local run path and part of the Definition of Done. Partway through design,
the decision was made to drop Docker entirely in favor of native process
scripts, to avoid Docker Desktop as a local dependency on the target
machine.

## Decision
`scripts/run.ps1` (and `run.sh`) start FastAPI, the React dev server, the
Streamlit ops dashboard, and `mlflow ui` as local processes against local
virtual environments — no containers. `scripts/prepare_data.py` runs the
one-shot data setup (synthetic events, PySpark aggregation, Chroma ingest)
the same way. CI (`.github/workflows/ci.yml`) mirrors this: lint, test, and
an import/build-check step, no image build.

## Consequences
- Faster local iteration (no image rebuilds), zero Docker Desktop
  dependency.
- Loses the "identical environment everywhere" guarantee containers give —
  acceptable for a local demo project; the README documents exact
  prerequisite versions (Python 3.11, Node 20, a JDK) as the substitute.
- If this project were to run in Databricks/cloud CI later, the
  PySpark job (`data_pipeline/aggregate_audience.py`) is already written to
  not assume a local filesystem or a local `SparkSession` (see the
  Databricks-readiness note in `README.md`), so this decision doesn't box
  that path in.
