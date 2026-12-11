#requires -Version 5.1
<#
.SYNOPSIS
    Phase 06 GitHub Delivery script for SmartGrid AI.
    Checks gh auth, scans tracked files for secrets and >95 MiB blobs,
    creates/uses private SmartGrid-AI repo, pushes main, and verifies remote SHA.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir "publish.log"
Start-Transcript -Path $LogFile -Append | Out-Null

try {
    Write-Host "[INFO] Checking GitHub CLI authentication..." -ForegroundColor Cyan
    gh auth status
    if ($LASTEXITCODE -ne 0) {
        throw "GitHub CLI is not authenticated. Run: gh auth login --web --git-protocol https"
    }

    # Verify .env is not tracked
    $tracked = git ls-files
    if ($tracked -contains ".env") {
        throw ".env is tracked by Git! Remove it before publishing."
    }

    # Check for oversized tracked files (>95 MiB)
    $maxBytes = 95 * 1024 * 1024
    foreach ($f in $tracked) {
        $full = Join-Path $ProjectRoot $f
        if (Test-Path $full) {
            $size = (Get-Item $full).Length
            if ($size -gt $maxBytes) {
                throw "Tracked file '$f' is $([math]::Round($size / 1MB, 2)) MB (> 95 MB GitHub limit)."
            }
        }
    }

    # Basic secret pattern scan on tracked files
    $secretHits = git grep -nE "(ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----)" 2>$null
    if ($secretHits) {
        throw "Potential secret detected in tracked files:`n$secretHits"
    }
    Write-Host "[OK]   Secret and file-size scan passed." -ForegroundColor Green

    $remoteUrl = git remote get-url origin 2>$null
    if (-not $remoteUrl) {
        Write-Host "[INFO] Creating private GitHub repository SmartGrid-AI and pushing main..." -ForegroundColor Cyan
        gh repo create SmartGrid-AI --private --source=. --remote=origin --push
        if ($LASTEXITCODE -ne 0) {
            throw "gh repo create failed."
        }
    } else {
        Write-Host "[INFO] Pushing main to existing origin ($remoteUrl)..." -ForegroundColor Cyan
        git push -u origin main
        if ($LASTEXITCODE -ne 0) {
            throw "git push failed."
        }
    }

    $localSha = (git rev-parse HEAD).Trim()
    $remoteLine = (git ls-remote origin refs/heads/main) | Select-Object -First 1
    $remoteSha = ($remoteLine -split "\s+")[0]

    if ($localSha -ne $remoteSha) {
        throw "Remote SHA ($remoteSha) does not match local HEAD ($localSha)."
    }

    $finalUrl = (git remote get-url origin).Trim()
    Write-Host "[OK]   Verified remote push: $finalUrl (main @ $remoteSha)" -ForegroundColor Green
} finally {
    Stop-Transcript | Out-Null
}
