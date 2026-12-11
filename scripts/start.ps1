#requires -Version 5.1
<#
.SYNOPSIS
    Start SmartGrid AI FastAPI backend and Vite React frontend locally.
    Press Ctrl+C to stop both services cleanly.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw ".venv not found. Run .\scripts\bootstrap.ps1 first."
}

$backendOut = Join-Path $LogDir "backend_stdout.log"
$backendErr = Join-Path $LogDir "backend_stderr.log"
$frontendOut = Join-Path $LogDir "frontend_stdout.log"
$frontendErr = Join-Path $LogDir "frontend_stderr.log"

Write-Host "[INFO] Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $venvPython `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $ProjectRoot `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr `
    -PassThru

Write-Host "[INFO] Starting Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$npmCmd = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $npmCmd) { $npmCmd = "npm.cmd" }
$frontendProc = Start-Process -FilePath $npmCmd `
    -ArgumentList "--prefix", (Join-Path $ProjectRoot "frontend"), "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $ProjectRoot `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr `
    -PassThru

try {
    # Poll backend health
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2
            if ($resp.database_status -eq "ok") {
                $ready = $true
                break
            }
        } catch {
            # still starting
        }
    }

    if ($ready) {
        Write-Host "[OK]   Backend ready! Model loaded: $($resp.model_loaded) ($($resp.model_version))" -ForegroundColor Green
    } else {
        Write-Host "[WARN] Backend health check timed out; check logs/backend_stderr.log" -ForegroundColor Yellow
    }

    Write-Host ""
    Write-Host "  Frontend : http://localhost:5173" -ForegroundColor Green
    Write-Host "  API      : http://localhost:8000" -ForegroundColor Green
    Write-Host "  API Docs : http://localhost:8000/docs" -ForegroundColor Green
    Write-Host ""
    Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Cyan

    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
} finally {
    Write-Host "`n[INFO] Stopping SmartGrid AI services..." -ForegroundColor Yellow
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($frontendProc -and -not $frontendProc.HasExited) {
        Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "[OK]   Services stopped." -ForegroundColor Green
}
