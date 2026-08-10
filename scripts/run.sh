#!/usr/bin/env bash
# Starts the full local stack as native processes: FastAPI, React dev
# server, Streamlit ops dashboard, MLflow UI. No Docker.
set -e
cd "$(dirname "$0")/.."

if [ ! -f "data/audience/aggregated.parquet" ] || [ ! -d "data/chroma" ]; then
  echo "data/ not prepared yet -- running scripts/prepare_data.py first..."
  python scripts/prepare_data.py
fi

uvicorn api.main:app --reload --port 8000 &
API_PID=$!
streamlit run ops/dashboard.py --server.port 8501 &
STREAMLIT_PID=$!
mlflow ui --backend-store-uri data/mlruns --port 5000 &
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
