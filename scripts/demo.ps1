# Fires the canonical demo brief at a running API and prints the raw SSE
# trace. Run scripts/run.ps1 first. Doubles as the smoke test and the
# literal command to run for a recorded CTO demo.

$pound = [char]0x00A3
$body = "{`"message`": `"Plan a 4-week campaign in Zone X, budget ${pound}50k, audience commuters.`"}"
curl.exe -N -s -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d $body
