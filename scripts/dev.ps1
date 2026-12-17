<#
.SYNOPSIS
  Start the NaqshaAI backend + frontend on Windows in one command.

.DESCRIPTION
  Opens two new PowerShell windows:
    - uvicorn on :8000 (with --reload)
    - npm run dev on :5173

  Assumes a venv at backend\.venv and npm install already done. The
  script will offer to create both if they are missing.

.PARAMETER DemoMode
  Sets NAQSHA_DEMO_MODE=1 so cached generations are served when the
  user asks for one of the 5 demo briefs. Default off.

.EXAMPLE
  .\scripts\dev.ps1

.EXAMPLE
  .\scripts\dev.ps1 -DemoMode
#>
[CmdletBinding()]
param(
  [switch]$DemoMode,
  [string]$BackendPort = "8000",
  [string]$FrontendPort = "5173"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot

Write-Host ">> NaqshaAI dev launcher" -ForegroundColor Cyan
Write-Host "    repo:    $repo"
Write-Host "    backend: http://127.0.0.1:$BackendPort"
Write-Host "    frontend http://127.0.0.1:$FrontendPort"

# ---------- Backend venv ----------
$venvPy = Join-Path $repo "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
  Write-Host "No venv found at backend\.venv. Creating it..." -ForegroundColor Yellow
  python -m venv (Join-Path $repo "backend\.venv")
  & $venvPy -m pip install --upgrade pip
  & $venvPy -m pip install -e "$(Join-Path $repo 'backend')[dev]"
}

# ---------- Frontend node_modules ----------
$frontendDir = Join-Path $repo "frontend"
$nodeModules = Join-Path $frontendDir "node_modules"
if (-not (Test-Path $nodeModules)) {
  Write-Host "No node_modules found. Running npm install..." -ForegroundColor Yellow
  Push-Location $frontendDir
  npm install --no-audit --no-fund
  Pop-Location
}

# ---------- Spawn backend ----------
$envLine = if ($DemoMode) { "`$env:NAQSHA_DEMO_MODE='1';" } else { "" }
$backendCmd = @"
Set-Location '$($repo)\backend'
$envLine
& '$venvPy' -m uvicorn app.api.main:app --reload --host 127.0.0.1 --port $BackendPort
"@

Start-Process powershell -ArgumentList "-NoExit","-Command",$backendCmd | Out-Null
Write-Host "started backend in new window" -ForegroundColor Green

# ---------- Spawn frontend ----------
$frontendCmd = @"
Set-Location '$frontendDir'
npm run dev -- --port $FrontendPort
"@

Start-Process powershell -ArgumentList "-NoExit","-Command",$frontendCmd | Out-Null
Write-Host "started frontend in new window" -ForegroundColor Green

Write-Host ""
Write-Host "Open http://localhost:$FrontendPort when the frontend window prints 'ready'." -ForegroundColor Cyan
Write-Host "Close the two spawned windows to stop both services."
