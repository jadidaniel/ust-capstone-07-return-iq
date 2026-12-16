# ReturnIQ local run with health gate. Usage: .\run_local.ps1  (add -Test to run the test gate first)
param([switch]$Test)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
# Reload PATH from the registry so tools installed after this terminal opened (e.g. Ollama) are found.
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
# Port 3000 is often taken (e.g. Grafana), so the UI is pinned to 3001.
Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object { $_.CommandLine -match 'returniq\\ui.*next' } | ForEach-Object { Write-Host "Stopping old UI (PID $($_.ProcessId))"; Stop-Process -Id $_.ProcessId -Force }
# Stop a stale ReturnIQ backend/UI from an earlier run so the new one (with the current .env) can bind its port.
foreach ($port in 8000, 3001) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)"
    if ($p.CommandLine -match 'uvicorn app\.main|next') { Write-Host "Stopping old process on :$port (PID $($p.ProcessId))"; Stop-Process -Id $p.ProcessId -Force }
    else { throw "Port $port is used by another program: $($p.CommandLine)" }
  }
}
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env - add your ANTHROPIC_API_KEY, then re-run." -ForegroundColor Yellow }
if (-not (Test-Path .venv)) { python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements.txt }
try { $tags = (Invoke-RestMethod http://localhost:11434/api/tags).models.name; Write-Host "Ollama models: $($tags -join ', ')" }
catch { Write-Host "Ollama is not running (fallback and embeddings will use local substitutes)." -ForegroundColor Yellow }
.\.venv\Scripts\python scripts\verify_mcp.py
if ($Test) { .\.venv\Scripts\python -m pytest tests/test_guardrails_24.py tests/test_redteam.py tests/test_llm_fallback.py tests/test_aggregator.py tests/test_eval_gate.py -q; if ($LASTEXITCODE -ne 0) { throw "Test gate failed" } }
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$PSScriptRoot'; .\.venv\Scripts\python -m uvicorn app.main:app --port 8000"
$health = $null
foreach ($i in 1..30) { Start-Sleep 1; try { $health = Invoke-RestMethod http://localhost:8000/healthz; break } catch {} }
if (-not $health) { throw "Backend did not start - check the backend window for the error." }
$health | ConvertTo-Json
if (-not $health.claude_configured) { Write-Host "Claude key not loaded - check ANTHROPIC_API_KEY in .env. Ollama fallback only." -ForegroundColor Yellow }
if (-not (Test-Path ui\node_modules)) { Push-Location ui; npm install; Pop-Location }
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$PSScriptRoot\ui'; `$env:NEXT_PUBLIC_API_URL='http://localhost:8000'; npm run dev"
Write-Host "Open http://localhost:3001  (login: manager.t01 / demo1234)" -ForegroundColor Green
