# SmartGrid AI

**An Explainable Machine Learning Approach for Electricity Theft Detection**

SmartGrid AI is a local full-stack decision-support application that analyses daily smart-meter consumption (kWh), assigns a risk score (`0–100`), flags suspicious consumption patterns for manual review, and explains predictions using SHAP (`TreeExplainer`).

> **Scope & Limitations**: Suspicious scores are prioritization signals, not proof of theft. The model is trained on the historical State Grid Corporation of China (SGCC) dataset (2014–2016) and does not assume generalization to other regions without local validation.

## Architecture

- **ML Pipeline (`ml/`)**: Shared 90-day feature engineering (`ml/features.py`), consumer-level stratified 70/15/15 splitting (`ml/preprocess.py`), Random Forest + Logistic Regression + Decision Tree training & validation threshold selection (`ml/train.py`, `ml/evaluate.py`).
- **Backend (`backend/`)**: FastAPI REST API (`backend/main.py`, `backend/routes/api.py`), SQLite persistence via SQLAlchemy (`backend/database.py`), CSV validation & formula-safe export (`backend/services/csv_service.py`), on-demand SHAP explanations (`backend/services/ml_service.py`).
- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS + Recharts dark-themed dashboard with 6 pages: Dashboard, Dataset Upload, Consumers, Consumer Details, Model Performance, and Reports & Alerts.

## Quick Start (Windows PowerShell)

```powershell
# 1. Check/install prerequisites and create .venv
.\scripts\bootstrap.ps1

# 2. Install pinned Python and Node dependencies
.\scripts\install_deps.ps1

# 3. Download and validate the public SGCC dataset
.\.venv\Scripts\python.exe .\scripts\fetch_data.py

# 4. Train and evaluate models (writes models/ artifacts & data/sample/sample_consumers.csv)
.\scripts\train.ps1

# 5. Run unit, API, and frontend build checks
.\scripts\verify.ps1

# 6. Start backend (http://localhost:8000) and frontend (http://localhost:5173)
.\scripts\start.ps1
```

## Dataset Citation

Zheng et al., *"Wide and Deep Convolutional Neural Networks for Electricity-Theft Detection to Secure Smart Grids,"* IEEE Transactions on Industrial Informatics, 2018. DOI: `10.1109/TII.2017.2785963`. Source: https://github.com/henryRDlab/ElectricityTheftDetection
