#requires -Version 5.1
<#
.SYNOPSIS
    Phase 00A Dependency Installation script for SmartGrid AI.
    Installs pinned Python packages from requirements.lock.txt, verifies pip check & imports,
    and installs frontend dependencies with npm ci (or npm install if lockfile missing).
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "install_deps.log"
Start-Transcript -Path $LogFile -Append | Out-Null

try {
    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        throw ".venv not found. Run .\scripts\bootstrap.ps1 first."
    }

    $reqLock = Join-Path $ProjectRoot "requirements.lock.txt"
    if (-not (Test-Path $reqLock)) {
        throw "requirements.lock.txt not found at $reqLock."
    }

    Write-Host "[INFO] Upgrading pip and installing Python dependencies from requirements.lock.txt..." -ForegroundColor Cyan
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r $reqLock
    if ($LASTEXITCODE -ne 0) {
        throw "pip install failed with exit code $LASTEXITCODE"
    }

    Write-Host "[INFO] Running pip check..." -ForegroundColor Cyan
    & $venvPython -m pip check
    if ($LASTEXITCODE -ne 0) {
        throw "pip check failed with exit code $LASTEXITCODE"
    }

    Write-Host "[INFO] Verifying core Python imports (FastAPI, pandas, scikit-learn, SHAP, SQLAlchemy)..." -ForegroundColor Cyan
    & $venvPython -c "import fastapi, uvicorn, pandas, numpy, sklearn, shap, joblib, sqlalchemy, multipart, pytest, httpx, matplotlib; print('Python imports OK:', sklearn.__version__, shap.__version__)"
    if ($LASTEXITCODE -ne 0) {
        throw "Python import verification failed."
    }

    $frontendDir = Join-Path $ProjectRoot "frontend"
    $pkgJson = Join-Path $frontendDir "package.json"
    $pkgLock = Join-Path $frontendDir "package-lock.json"

    if (Test-Path $pkgJson) {
        if (Test-Path $pkgLock) {
            Write-Host "[INFO] Installing frontend dependencies via npm ci..." -ForegroundColor Cyan
            npm.cmd --prefix $frontendDir ci
        } else {
            Write-Host "[INFO] package-lock.json not found; running npm install to generate lockfile..." -ForegroundColor Yellow
            npm.cmd --prefix $frontendDir install
        }
        if ($LASTEXITCODE -ne 0) {
            throw "npm install/ci failed with exit code $LASTEXITCODE"
        }

        Write-Host "[INFO] Running frontend build check..." -ForegroundColor Cyan
        npm.cmd --prefix $frontendDir run build
        if ($LASTEXITCODE -ne 0) {
            throw "Frontend build failed with exit code $LASTEXITCODE"
        }
    } else {
        Write-Host "[WARN] frontend/package.json not found yet; skipping frontend install." -ForegroundColor Yellow
    }

    Write-Host "[OK] All dependencies installed and verified." -ForegroundColor Green
} finally {
    Stop-Transcript | Out-Null
}
