# SmartGrid AI — Technical Input & Handover Checklist

This file consolidates all technical inputs, defaults, and operational configuration for **SmartGrid AI**. No secrets, passwords, or tokens are stored here.

## Technical Input Matrix

| Input | Requirement / Status | Default / Location |
|---|---|---|
| **Electricity consumption CSV** | Optional for demo; required only when analysing custom consumer meter data | Anonymized 40-consumer held-out sample at `data/sample/sample_consumers.csv` |
| **Original SGCC dataset** | Completed (automatically acquired & validated) | `https://github.com/henryRDlab/ElectricityTheftDetection` (rev `8db682e65422d24689a61bd044eab7235121c5df`), manifest in `data/manifest.json` |
| **Project directory / OS** | Completed | Windows 11 (64-bit), project workspace root |
| **Frontend & backend ports** | Optional override | Frontend `http://localhost:5173`, Backend `http://localhost:8000` (configure via `.env` `FRONTEND_ORIGIN` & `VITE_API_BASE_URL`) |
| **Brand name / UI theme** | Default configured | `SmartGrid AI`, dark SaaS theme |
| **GitHub account / target repo** | Required for remote publishing | Private repository `SmartGrid-AI` under authenticated `gh` account (`gh auth login --web --git-protocol https`) |
| **Git author identity** | Conditional if not globally configured | Local `git config user.name` and `git config user.email` |
| **Cloud / SMTP / LLM / DB password / Kaggle token** | Not required for core local application | Local SQLite (`./data/smartgrid.db`), local Random Forest + SHAP, public GitHub SGCC source |

## Non-Secret Configuration Defaults (`backend/.env.example` & `frontend/.env.example`)

```ini
# backend/.env.example
DATABASE_URL=sqlite:///./data/smartgrid.db
MODEL_PATH=./models/model.joblib
PREPROCESSOR_PATH=./models/preprocessor.joblib
MODEL_CONFIG_PATH=./models/model_config.json
METRICS_PATH=./models/metrics.json
FRONTEND_ORIGIN=http://localhost:5173
MAX_UPLOAD_MB=25
MAX_UPLOAD_ROWS=50000

# frontend/.env.example
VITE_API_BASE_URL=http://localhost:8000/api
```

> Keep any local `.env` files (`backend/.env`, `frontend/.env`) untracked (ignored via `.gitignore`). Never paste personal access tokens or credentials into chat or commit them to Git.

## Operational Commands

```powershell
# Preflight & environment setup
.\scripts\bootstrap.ps1
.\scripts\install_deps.ps1

# Dataset acquisition & model training
.\.venv\Scripts\python.exe .\scripts\fetch_data.py
.\scripts\train.ps1

# Verification & local launch
.\scripts\verify.ps1
.\scripts\start.ps1

# GitHub delivery (requires browser-authenticated gh CLI)
.\scripts\publish.ps1
```
