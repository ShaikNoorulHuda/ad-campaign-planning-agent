# Starts the full local stack as native processes: FastAPI, React dev
# server, Streamlit ops dashboard, MLflow UI. No Docker.

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$venvActivate = Join-Path $root ".venv\Scripts\Activate.ps1"

if (-not (Test-Path $venvPython)) {
    Write-Host "ERROR: .venv not found at $venvPython"
    Write-Host "Run: python -m venv .venv ; .venv\Scripts\python.exe -m pip install -r requirements.txt -e ."
    try { Read-Host "Press Enter to close" } catch {}
    exit 1
}

if (-not (Test-Path "data/audience/aggregated.parquet") -or -not (Test-Path "data/chroma")) {
    Write-Host "data/ not prepared yet -- running scripts/prepare_data.py first..."
    & $venvPython scripts/prepare_data.py
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: prepare_data.py failed (exit $LASTEXITCODE) -- see output above."
        try { Read-Host "Press Enter to close" } catch {}
        exit 1
    }
}

# Ollama runs as its own local service (not a venv package) -- start it if
# nothing is already listening on its port, so the ollama provider works
# without a manual `ollama serve` step first.
$ollamaRunning = $false
try {
    $conn = New-Object System.Net.Sockets.TcpClient
    $conn.Connect("127.0.0.1", 11434)
    $ollamaRunning = $conn.Connected
    $conn.Close()
} catch { $ollamaRunning = $false }

if (-not $ollamaRunning) {
    $ollamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (Test-Path $ollamaExe) {
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$ollamaExe' serve"
        Write-Host "Starting Ollama server..."
    } else {
        Write-Host "WARNING: Ollama not found at $ollamaExe -- skipping (only needed for LLM_PROVIDER=ollama)"
    }
} else {
    Write-Host "Ollama server already running."
}

# Each spawned window activates the venv itself, so uvicorn/streamlit/mlflow
# resolve to the venv's installed packages, not bare system commands.
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; . '$venvActivate'; uvicorn api.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; . '$venvActivate'; streamlit run ops/dashboard.py --server.port 8501"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; . '$venvActivate'; mlflow ui --backend-store-uri data/mlruns --port 5000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm install; npm run dev -- --port 5173"

Write-Host ""
Write-Host "Campaign Copilot is starting:"
Write-Host "  API:        http://localhost:8000"
Write-Host "  Frontend:   http://localhost:5173"
Write-Host "  Ops:        http://localhost:8501"
Write-Host "  MLflow UI:  http://localhost:5000"
Write-Host "  Ollama:     http://localhost:11434"
Write-Host ""
Write-Host "Each process opened in its own window. Close them to stop the stack."
try { Read-Host "Press Enter to close this window" } catch {}
