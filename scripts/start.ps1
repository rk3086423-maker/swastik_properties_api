# Run from repo root: .\scripts\start.ps1
# Or: powershell -File .\scripts\start.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
$env:PYTHONPATH = $Root
$port = if ($env:PORT) { $env:PORT } else { "8000" }
Write-Host "Starting PropertyHub API from $Root on port $port"
python -m uvicorn app.main:app --host 0.0.0.0 --port $port
