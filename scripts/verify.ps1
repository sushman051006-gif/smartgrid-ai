#requires -Version 5.1
<#
.SYNOPSIS
    Phase 05 Verification script for SmartGrid AI.
    Runs pytest unit/API tests, frontend production build, and logs output to logs/verify.log.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "verify.log"
Start-Transcript -Path $LogFile -Append | Out-Null

try {
    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        throw ".venv not found. Run .\scripts\bootstrap.ps1 first."
    }

    Write-Host "[INFO] Running pytest suite..." -ForegroundColor Cyan
    & $venvPython -m pytest tests -v
    if ($LASTEXITCODE -ne 0) {
        throw "pytest failed with exit code $LASTEXITCODE"
    }

    Write-Host "[INFO] Verifying frontend production build..." -ForegroundColor Cyan
    npm.cmd --prefix (Join-Path $ProjectRoot "frontend") run build
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend build failed with exit code $LASTEXITCODE"
    }

    Write-Host "[OK]   All verification checks passed." -ForegroundColor Green
} finally {
    Stop-Transcript | Out-Null
}
