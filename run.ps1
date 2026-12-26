# Windows: arranca a app em http://localhost:8765 (cria o ambiente Python na primeira vez).
# Uso: powershell -ExecutionPolicy Bypass -File .\run.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    python -m venv .venv
    & $py -m pip install -q -r requirements.txt
}

$port = if ($env:PCB_PORT) { $env:PCB_PORT } else { "8765" }
$url = "http://localhost:$port"
Start-Job -ArgumentList $url -ScriptBlock { param($u) Start-Sleep -Seconds 2; Start-Process $u } | Out-Null

& $py -m pcbuilder.app
