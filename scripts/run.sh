#!/usr/bin/env bash
# Starts the full local stack as native processes: FastAPI, React dev
# server, Streamlit ops dashboard, MLflow UI. No Docker.
set -e
cd "$(dirname "$0")/.."

VENV_BIN=".venv/Scripts"   # Windows venv layout; use .venv/bin on Linux/macOS
if [ ! -x "$VENV_BIN/python.exe" ] && [ -x ".venv/bin/python" ]; then
  VENV_BIN=".venv/bin"
fi
PY="$VENV_BIN/python"
[ -x "$PY.exe" ] && PY="$PY.exe"

if [ ! -x "$PY" ]; then
  echo "ERROR: .venv not found. Run: python -m venv .venv && $VENV_BIN/pip install -r requirements.txt -e ."
  exit 1
fi

if [ ! -f "data/audience/aggregated.parquet" ] || [ ! -d "data/chroma" ]; then
  echo "data/ not prepared yet -- running scripts/prepare_data.py first..."
  "$PY" scripts/prepare_data.py
fi

# Use the venv's own installed console scripts, not bare commands that
# would resolve to a system Python with none of these packages installed.
"$VENV_BIN/uvicorn" api.main:app --reload --port 8000 &
API_PID=$!
"$VENV_BIN/streamlit" run ops/dashboard.py --server.port 8501 &
STREAMLIT_PID=$!
"$VENV_BIN/mlflow" ui --backend-store-uri data/mlruns --port 5000 &
MLFLOW_PID=$!
(cd frontend && npm install && npm run dev -- --port 5173) &
FRONTEND_PID=$!

trap "kill $API_PID $STREAMLIT_PID $MLFLOW_PID $FRONTEND_PID 2>/dev/null" EXIT

echo ""
echo "Campaign Copilot is starting:"
echo "  API:        http://localhost:8000"
echo "  Frontend:   http://localhost:5173"
echo "  Ops:        http://localhost:8501"
echo "  MLflow UI:  http://localhost:5000"

wait
