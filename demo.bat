@echo off
REM Double-click launcher: fires the canonical demo brief at a running API
REM (start "Start Campaign Copilot.bat" first) and prints the trace.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\demo.ps1"
