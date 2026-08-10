# Starts the full local stack as native processes: FastAPI, React dev
# server, Streamlit ops dashboard, MLflow UI. No Docker.

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path "data/audience/aggregated.parquet") -or -not (Test-Path "data/chroma")) {
    Write-Host "data/ not prepared yet -- running scripts/prepare_data.py first..."
    python scripts/prepare_data.py
}

Start-Process powershell -ArgumentList "-NoExit", "-Command", "uvicorn api.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "streamlit run ops/dashboard.py --server.port 8501"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "mlflow ui --backend-store-uri data/mlruns --port 5000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd frontend; npm install; npm run dev -- --port 5173"

Write-Host ""
Write-Host "Campaign Copilot is starting:"
Write-Host "  API:        http://localhost:8000"
Write-Host "  Frontend:   http://localhost:5173"
Write-Host "  Ops:        http://localhost:8501"
Write-Host "  MLflow UI:  http://localhost:5000"
Write-Host ""
Write-Host "Each process opened in its own window. Close them to stop the stack."
