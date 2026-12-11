#requires -Version 5.1
<#
.SYNOPSIS
    Phase 02 Training script for SmartGrid AI.
    Runs ml/train.py using .venv and logs stdout/stderr to logs/train.log.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "train.log"
Start-Transcript -Path $LogFile -Append | Out-Null

try {
    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        throw ".venv not found. Run .\scripts\bootstrap.ps1 first."
    }

    Write-Host "[INFO] Running ML training & evaluation pipeline..." -ForegroundColor Cyan
    & $venvPython (Join-Path $ProjectRoot "ml\train.py")
    if ($LASTEXITCODE -ne 0) {
        throw "ml/train.py failed with exit code $LASTEXITCODE"
    }

    Write-Host "[OK] Model artifacts and metrics generated in models/." -ForegroundColor Green
} finally {
    Stop-Transcript | Out-Null
}
