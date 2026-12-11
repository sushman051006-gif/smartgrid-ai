"""Integration tests for SmartGrid AI FastAPI endpoints and SQLite persistence."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.services.ml_service import ml_service


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test_smartgrid.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    ml_service.load_artifacts()

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    engine.dispose()


def _make_sample_csv_bytes() -> bytes:
    dates = pd.date_range("2026-01-01", periods=90, freq="D").strftime("%Y-%m-%d").tolist()
    rows = []
    # Scorable consumer 1
    rows.append(["TEST_C001"] + [round(12.0 + np.sin(i / 5.0), 2) for i in range(90)])
    # Scorable consumer 2 (with sudden drops & zeros)
    rows.append(["TEST_C002"] + [15.0 if i < 45 else (0.0 if i % 2 == 0 else 1.5) for i in range(90)])
    # Unscorable consumer 3 (only 5 readings)
    rows.append(["TEST_SPARSE"] + [np.nan] * 85 + [4.0] * 5)

    df = pd.DataFrame(rows, columns=["CONS_NO"] + dates)
    return df.to_csv(index=False).encode("utf-8")


def test_health_and_end_to_end_workflow(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    hjson = health.json()
    assert hjson["database_status"] == "ok"
    assert hjson["model_loaded"] is True

    # Upload CSV
    csv_bytes = _make_sample_csv_bytes()
    up_resp = client.post(
        "/api/upload",
        files={"file": ("test_batch.csv", csv_bytes, "text/csv")},
    )
    assert up_resp.status_code == 200
    up_data = up_resp.json()
    assert up_data["row_count"] == 3
    assert up_data["date_columns_count"] == 90
    upload_id = up_data["upload_id"]

    # Run prediction
    pred_resp = client.post("/api/predict", json={"upload_id": upload_id})
    assert pred_resp.status_code == 200
    pred_data = pred_resp.json()
    assert pred_data["total_consumers"] == 3
    assert pred_data["unscorable_count"] == 1
    assert pred_data["suspicious_count"] + pred_data["not_flagged_count"] == 2

    # Dashboard counts match
    dash = client.get("/api/dashboard").json()
    assert dash["counts"]["total_predictions"] == 3
    assert dash["counts"]["unscorable"] == 1

    # Consumers list & detail + SHAP explanation
    consumers = client.get("/api/consumers").json()
    assert consumers["total"] == 3

    scorable_item = next(i for i in consumers["items"] if i["label"] != "Unscorable")
    detail = client.get(f"/api/consumers/{scorable_item['consumer_id']}").json()
    assert len(detail["readings"]) == 90

    explain = client.get(f"/api/explain/{scorable_item['prediction_id']}").json()
    assert explain["scorable"] is True
    assert len(explain["contributions"]) == 16
    assert explain["additivity_diff"] < 1e-4

    unscorable_item = next(i for i in consumers["items"] if i["label"] == "Unscorable")
    unscorable_exp = client.get(f"/api/explain/{unscorable_item['prediction_id']}").json()
    assert unscorable_exp["scorable"] is False

    # Metrics endpoint
    metrics = client.get("/api/metrics")
    assert metrics.status_code == 200
    assert "random_forest" in metrics.json()["metrics"]["models"]

    # Export CSV
    export = client.get("/api/reports/export?label=")
    assert export.status_code == 200
    assert "TEST_C001" in export.text


def test_invalid_csv_and_alert_triage_and_formula_export(client: TestClient):
    # Invalid CSV (missing CONS_NO) returns 400
    bad_resp = client.post(
        "/api/upload",
        files={"file": ("bad.csv", b"ID,2026-01-01\nC1,10.0\n", "text/csv")},
    )
    assert bad_resp.status_code == 400

    # Non-existent upload_id returns 404
    missing_pred = client.post("/api/predict", json={"upload_id": 99999})
    assert missing_pred.status_code == 404

    # Upload formula-like consumer ID with suspicious drop pattern to verify alert triage & CSV escaping
    dates = pd.date_range("2026-01-01", periods=90, freq="D").strftime("%Y-%m-%d").tolist()
    df = pd.DataFrame(
        [["=CMD('calc')", *([20.0] * 30 + [0.0] * 60)]],
        columns=["CONS_NO"] + dates,
    )
    up = client.post(
        "/api/upload",
        files={"file": ("formula_id.csv", df.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert up.status_code == 200
    pred = client.post("/api/predict", json={"upload_id": up.json()["upload_id"]})
    assert pred.status_code == 200

    alerts = client.get("/api/alerts").json()
    if alerts["total"] > 0:
        pid = alerts["items"][0]["prediction_id"]
        patch = client.patch(f"/api/alerts/{pid}", json={"status": "Confirmed Review"})
        assert patch.status_code == 200
        assert patch.json()["status"] == "Confirmed Review"

    export = client.get("/api/reports/export?label=")
    assert export.status_code == 200
    assert "'=CMD('calc')" in export.text

