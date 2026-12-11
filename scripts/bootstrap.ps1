#requires -Version 5.1
<#
.SYNOPSIS
    Phase 00 / 00A Bootstrap script for SmartGrid AI.
    Checks system prerequisites, installs missing approved tools via WinGet,
    creates project folders, initializes Git, and creates the Python 3.11 .venv.
    Safe to rerun idempotently.
#>

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "bootstrap.log"
Start-Transcript -Path $LogFile -Append | Out-Null

function Write-Info($msg) { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "[OK]   $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Write-Err($msg)  { Write-Host "[ERR]  $msg" -ForegroundColor Red }

function Refresh-Path {
    $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath    = [System.Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path    = "$machinePath;$userPath"
}

function Test-CommandExists($cmd) {
    return [bool](Get-Command $cmd -ErrorAction SilentlyContinue)
}

Write-Info "=== SmartGrid AI Preflight & Bootstrap ==="
Write-Info "Project Root: $ProjectRoot"
Write-Info "OS: $([Environment]::OSVersion.VersionString) | 64-bit: $([Environment]::Is64BitOperatingSystem)"

# Check disk space (minimum 5 GB free)
$drive = Get-PSDrive -Name ($ProjectRoot.Substring(0, 1)) -ErrorAction SilentlyContinue
if ($drive -and $drive.Free) {
    $freeGB = [math]::Round($drive.Free / 1GB, 2)
    Write-Info "Free disk space on $($drive.Name): $freeGB GB"
    if ($freeGB -lt 5) {
        Write-Err "Less than 5 GB free space available ($freeGB GB). Free up space before continuing."
        Stop-Transcript | Out-Null
        exit 1
    }
}

# Check RAM
try {
    $osInfo = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    $totalRamGB = [math]::Round($osInfo.TotalVisibleMemorySize / 1MB, 2)
    Write-Info "Total RAM: $totalRamGB GB"
} catch {
    Write-Warn "Could not query RAM via CIM (may be restricted)."
}

# Check WinGet
$hasWinget = Test-CommandExists "winget"
if ($hasWinget) {
    Write-Ok "WinGet available: $(winget --version)"
} else {
    Write-Warn "WinGet not found in PATH. Missing tools must be installed manually if not present."
}

function Ensure-WingetPackage {
    param(
        [string]$PackageId,
        [string]$DisplayName,
        [scriptblock]$CheckBlock
    )
    if (& $CheckBlock) {
        Write-Ok "$DisplayName is already installed."
        return $true
    }
    if (-not $hasWinget) {
        Write-Err "$DisplayName is missing and WinGet is unavailable."
        return $false
    }
    Write-Info "Installing $DisplayName ($PackageId) via WinGet..."
    winget install --id $PackageId --exact --source winget --accept-package-agreements --accept-source-agreements
    $code = $LASTEXITCODE
    Refresh-Path
    if ($code -ne 0 -and -not (& $CheckBlock)) {
        Write-Err "Failed to install $DisplayName (exit code $code)."
        return $false
    }
    Write-Ok "$DisplayName installed successfully."
    return $true
}

$allOk = $true

# 1. Python 3.11
$pythonOk = Ensure-WingetPackage -PackageId "Python.Python.3.11" -DisplayName "Python 3.11" -CheckBlock {
    if (Test-CommandExists "py") {
        $v = & py -3.11 --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $v -match "3\.11") { return $true }
    }
    if (Test-CommandExists "python") {
        $v = & python --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $v -match "3\.11") { return $true }
    }
    $localPy = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
    return (Test-Path $localPy)
}
if (-not $pythonOk) { $allOk = $false }

# 2. Node.js LTS
$nodeOk = Ensure-WingetPackage -PackageId "OpenJS.NodeJS.LTS" -DisplayName "Node.js LTS" -CheckBlock {
    if (Test-CommandExists "node") {
        $v = & node --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $v -match "^v(\d+)\.") {
            return ([int]$Matches[1] -ge 20)
        }
    }
    return (Test-Path "C:\Program Files\nodejs\node.exe")
}
if (-not $nodeOk) { $allOk = $false }

# 3. Git
$gitOk = Ensure-WingetPackage -PackageId "Git.Git" -DisplayName "Git" -CheckBlock {
    return (Test-CommandExists "git")
}
if (-not $gitOk) { $allOk = $false }

# 4. GitHub CLI
$ghOk = Ensure-WingetPackage -PackageId "GitHub.cli" -DisplayName "GitHub CLI" -CheckBlock {
    return ((Test-CommandExists "gh") -or (Test-Path "C:\Program Files\GitHub CLI\gh.exe"))
}
if (-not $ghOk) { $allOk = $false }

# 5. 7-Zip
$sevenZipOk = Ensure-WingetPackage -PackageId "7zip.7zip" -DisplayName "7-Zip" -CheckBlock {
    return ((Test-CommandExists "7z") -or (Test-Path "C:\Program Files\7-Zip\7z.exe"))
}
if (-not $sevenZipOk) { $allOk = $false }

# Create required project directories
$dirs = @(
    "frontend/src/pages",
    "frontend/src/components",
    "frontend/src/services",
    "backend/routes",
    "backend/services",
    "ml",
    "scripts",
    "data/raw/archives",
    "data/processed",
    "data/sample",
    "models",
    "tests",
    "logs"
)
foreach ($d in $dirs) {
    $full = Join-Path $ProjectRoot $d
    if (-not (Test-Path $full)) {
        New-Item -ItemType Directory -Path $full -Force | Out-Null
    }
}
Write-Ok "Project directory structure verified."

# Initialize local Git repository if not already initialized
if (-not (Test-Path (Join-Path $ProjectRoot ".git"))) {
    Write-Info "Initializing local Git repository..."
    git init
    git branch -M main 2>$null
    Write-Ok "Git repository initialized."
} else {
    Write-Ok "Git repository already initialized."
}

# Create .venv using Python 3.11
$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Info "Creating Python 3.11 virtual environment (.venv)..."
    if (Test-CommandExists "py") {
        & py -3.11 -m venv .venv
    } elseif (Test-Path "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe") {
        & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
    } elseif (Test-CommandExists "python") {
        & python -m venv .venv
    } else {
        Write-Err "Cannot locate Python 3.11 executable to create .venv."
        $allOk = $false
    }
    if (Test-Path $venvPython) {
        Write-Ok ".venv created at $venvPython"
    } else {
        Write-Err "Failed to create .venv."
        $allOk = $false
    }
} else {
    Write-Ok ".venv already exists."
}

Stop-Transcript | Out-Null

if (-not $allOk) {
    Write-Err "Bootstrap completed with errors. Check logs/bootstrap.log."
    exit 1
}
Write-Ok "Bootstrap completed successfully."
exit 0
