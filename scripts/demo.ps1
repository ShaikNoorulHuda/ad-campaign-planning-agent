# Fires the canonical demo brief at a running API and prints the raw SSE
# trace. Run scripts/run.ps1 first. Doubles as the smoke test and the
# literal command to run for a recorded CTO demo.

$pound = [char]0x00A3
$body = "{`"message`": `"Plan a 4-week campaign in Zone X, budget ${pound}50k, audience commuters.`"}"

# curl.exe on Windows mangles embedded double-quotes when a JSON string is
# passed inline as a -d argument through PowerShell's native-command
# quoting -- writing the body to a temp file and using curl's `-d @file`
# form sidesteps the re-quoting entirely.
$tmpFile = Join-Path $env:TEMP "campaign-copilot-demo-body.json"
[System.IO.File]::WriteAllText($tmpFile, $body, [System.Text.Encoding]::UTF8)

try {
    curl.exe -N -s -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d "@$tmpFile"
} catch {
    Write-Host "ERROR: could not reach http://localhost:8000 -- is scripts/run.ps1 running?"
} finally {
    Remove-Item $tmpFile -ErrorAction SilentlyContinue
}

try { Read-Host "`nPress Enter to close this window" } catch {}
