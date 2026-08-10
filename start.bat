@echo off
REM Double-click launcher: starts the full local stack (API, frontend,
REM ops dashboard, MLflow UI) by running scripts\run.ps1. Batch files run
REM directly on double-click, unlike .ps1 (which Explorer opens in an
REM editor by default) -- this is the reliable entry point.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\run.ps1"
pause
