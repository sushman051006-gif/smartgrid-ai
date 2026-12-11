"""
FastAPI REST endpoints for SmartGrid AI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.database import Alert, Consumer, Consumption, Explanation, Prediction, Upload, get_db
from backend.schemas import AlertStatusUpdate, HealthResponse, PredictRequest, PredictResponse, UploadResponse
from backend.services.csv_service import build_safe_csv, validate_and_parse_csv
from backend.services.ml_service import PROJECT_ROOT, ml_service

router = APIRouter(prefix="/api", tags=["smartgrid"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_ok = "ok"
    try:
        db.execute(select(1))
    except Exception:
        db_ok = "error"

    return HealthResponse(
        status="ready" if (ml_service.loaded and db_ok == "ok") else "degraded",
        model_loaded=ml_service.loaded,
        model_version=ml_service.model_version if ml_service.loaded else None,
        threshold=ml_service.threshold if ml_service.loaded else None,
        observation_window_days=ml_service.window_days if ml_service.loaded else None,
        database_status=db_ok,
    )


@router.get("/sample/download")
def download_sample_csv() -> Response:
    sample_path = PROJECT_ROOT / "data" / "sample" / "sample_consumers.csv"
    if not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample CSV not found. Run scripts/train.ps1 first.")
    content = sample_path.read_text(encoding="utf-8")
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sample_consumers.csv"'},
    )


@router.post("/upload", response_model=UploadResponse)
async def upload_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> UploadResponse:
    raw_bytes = await file.read()
    filename = file.filename or "upload.csv"
    try:
        df, date_cols, warnings = validate_and_parse_csv(raw_bytes, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    upload = Upload(
        filename=filename,
        status="uploaded",
        row_count=int(len(df)),
        warning_count=len(warnings),
    )
    db.add(upload)
    db.flush()

    # Upsert consumers in bulk
    external_ids = df["CONS_NO"].tolist()
    existing_consumers = {
        c.external_id: c
        for c in db.scalars(select(Consumer).where(Consumer.external_id.in_(external_ids))).all()
    }
    new_consumers = [
        Consumer(external_id=ext_id) for ext_id in external_ids if ext_id not in existing_consumers
    ]
    if new_consumers:
        db.add_all(new_consumers)
        db.flush()
        for c in new_consumers:
            existing_consumers[c.external_id] = c

    # Bulk insert consumption rows
    consumption_mappings: list[dict[str, Any]] = []
    readings_mat = df[date_cols].to_numpy()
    for row_idx, ext_id in enumerate(external_ids):
        cid = existing_consumers[ext_id].id
        row_vals = readings_mat[row_idx]
        for col_idx, date_str in enumerate(date_cols):
            val = row_vals[col_idx]
            consumption_mappings.append(
                {
                    "upload_id": upload.id,
                    "consumer_id": cid,
                    "date": date_str,
                    "kwh": None if np.isnan(val) else float(val),
                }
            )
    db.bulk_insert_mappings(Consumption, consumption_mappings)
    db.commit()
    db.refresh(upload)

    preview_cols = ["CONS_NO"] + date_cols[-5:]
    preview_records = df[preview_cols].head(8).replace({np.nan: None}).to_dict(orient="records")

    return UploadResponse(
        upload_id=upload.id,
        filename=upload.filename,
        status=upload.status,
        row_count=upload.row_count,
        date_columns_count=len(date_cols),
        warnings=warnings,
        preview=preview_records,
    )


@router.post("/predict", response_model=PredictResponse)
def run_prediction(
    payload: PredictRequest,
    db: Session = Depends(get_db),
) -> PredictResponse:
    if not ml_service.loaded:
        raise HTTPException(status_code=503, detail="ML model artifacts are not loaded.")

    upload = db.get(Upload, payload.upload_id)
    if not upload:
        raise HTTPException(status_code=404, detail=f"Upload ID {payload.upload_id} not found.")

    rows = db.execute(
        select(Consumption.consumer_id, Consumer.external_id, Consumption.date, Consumption.kwh)
        .join(Consumer, Consumer.id == Consumption.consumer_id)
        .where(Consumption.upload_id == upload.id)
        .order_by(Consumption.consumer_id, Consumption.date)
    ).all()

    if not rows:
        raise HTTPException(status_code=400, detail="No consumption readings found for this upload.")

    raw_df = pd.DataFrame(rows, columns=["consumer_id", "external_id", "date", "kwh"])
    pivoted = raw_df.pivot(index="consumer_id", columns="date", values="kwh")
    date_cols = sorted(pivoted.columns.tolist())
    pivoted = pivoted[date_cols]
    consumer_ids = pivoted.index.tolist()

    scored = ml_service.score_batch(pivoted, date_cols)

    predictions_to_add: list[Prediction] = []
    suspicious_count = 0
    not_flagged_count = 0
    unscorable_count = 0

    for cid, res in zip(consumer_ids, scored):
        label = res["label"]
        if label == "Suspicious":
            suspicious_count += 1
        elif label == "Not flagged":
            not_flagged_count += 1
        else:
            unscorable_count += 1

        pred = Prediction(
            upload_id=upload.id,
            consumer_id=int(cid),
            score=res["score"],
            label=label,
            model_version=ml_service.model_version,
        )
        predictions_to_add.append(pred)

    db.add_all(predictions_to_add)
    db.flush()

    alerts_to_add = [
        Alert(prediction_id=p.id, status="Pending Review")
        for p in predictions_to_add
        if p.label == "Suspicious"
    ]
    if alerts_to_add:
        db.add_all(alerts_to_add)

    upload.status = "scored"
    upload.scorable_count = suspicious_count + not_flagged_count
    upload.unscorable_count = unscorable_count
    db.commit()

    return PredictResponse(
        upload_id=upload.id,
        status=upload.status,
        model_version=ml_service.model_version,
        threshold=ml_service.threshold,
        total_consumers=len(predictions_to_add),
        suspicious_count=suspicious_count,
        not_flagged_count=not_flagged_count,
        unscorable_count=unscorable_count,
        prediction_ids=[p.id for p in predictions_to_add],
    )


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)) -> dict[str, Any]:
    total_predictions = db.scalar(select(func.count(Prediction.id))) or 0
    suspicious_count = db.scalar(
        select(func.count(Prediction.id)).where(Prediction.label == "Suspicious")
    ) or 0
    not_flagged_count = db.scalar(
        select(func.count(Prediction.id)).where(Prediction.label == "Not flagged")
    ) or 0
    unscorable_count = db.scalar(
        select(func.count(Prediction.id)).where(Prediction.label == "Unscorable")
    ) or 0
    pending_alerts = db.scalar(
        select(func.count(Alert.id)).where(Alert.status == "Pending Review")
    ) or 0

    scores = db.scalars(select(Prediction.score).where(Prediction.score.is_not(None))).all()
    buckets = [
        {"range": "0-19", "count": 0},
        {"range": "20-39", "count": 0},
        {"range": "40-59", "count": 0},
        {"range": "60-79", "count": 0},
        {"range": "80-100", "count": 0},
    ]
    for s in scores:
        idx = min(4, max(0, int(s) // 20))
        buckets[idx]["count"] += 1

    recent_rows = db.execute(
        select(
            Prediction.id,
            Prediction.upload_id,
            Consumer.id.label("consumer_id"),
            Consumer.external_id,
            Prediction.score,
            Prediction.label,
            Prediction.model_version,
            Prediction.created_at,
        )
        .join(Consumer, Consumer.id == Prediction.consumer_id)
        .order_by(desc(Prediction.created_at), desc(Prediction.id))
        .limit(10)
    ).all()

    recent_predictions = [
        {
            "prediction_id": r.id,
            "upload_id": r.upload_id,
            "consumer_id": r.consumer_id,
            "external_id": r.external_id,
            "score": r.score,
            "label": r.label,
            "model_version": r.model_version,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in recent_rows
    ]

    uploads_count = db.scalar(select(func.count(Upload.id))) or 0

    return {
        "counts": {
            "total_predictions": int(total_predictions),
            "suspicious": int(suspicious_count),
            "not_flagged": int(not_flagged_count),
            "unscorable": int(unscorable_count),
            "pending_alerts": int(pending_alerts),
            "uploads": int(uploads_count),
        },
        "risk_distribution": buckets,
        "recent_predictions": recent_predictions,
        "model": {
            "loaded": ml_service.loaded,
            "version": ml_service.model_version if ml_service.loaded else None,
            "threshold": ml_service.threshold if ml_service.loaded else None,
            "window_days": ml_service.window_days if ml_service.loaded else None,
        },
    }


@router.get("/consumers")
def list_consumers(
    q: str = Query(default="", description="Search by consumer ID"),
    label: str = Query(default="", description="Filter by label"),
    min_score: int | None = Query(default=None, ge=0, le=100),
    max_score: int | None = Query(default=None, ge=0, le=100),
    upload_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(
            Prediction.id.label("prediction_id"),
            Prediction.upload_id,
            Consumer.id.label("consumer_id"),
            Consumer.external_id,
            Prediction.score,
            Prediction.label,
            Prediction.model_version,
            Prediction.created_at,
        )
        .join(Consumer, Consumer.id == Prediction.consumer_id)
    )

    if q.strip():
        stmt = stmt.where(Consumer.external_id.ilike(f"%{q.strip()}%"))
    if label.strip():
        stmt = stmt.where(Prediction.label == label.strip())
    if min_score is not None:
        stmt = stmt.where(Prediction.score >= min_score)
    if max_score is not None:
        stmt = stmt.where(Prediction.score <= max_score)
    if upload_id is not None:
        stmt = stmt.where(Prediction.upload_id == upload_id)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    rows = db.execute(
        stmt.order_by(desc(Prediction.created_at), desc(Prediction.score), desc(Prediction.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        {
            "prediction_id": r.prediction_id,
            "upload_id": r.upload_id,
            "consumer_id": r.consumer_id,
            "external_id": r.external_id,
            "score": r.score,
            "label": r.label,
            "model_version": r.model_version,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]

    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (int(total) + page_size - 1) // page_size),
    }


@router.get("/consumers/{consumer_id}")
def get_consumer_detail(
    consumer_id: int,
    prediction_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    consumer = db.get(Consumer, consumer_id)
    if not consumer:
        raise HTTPException(status_code=404, detail=f"Consumer ID {consumer_id} not found.")

    pred_stmt = select(Prediction).where(Prediction.consumer_id == consumer_id)
    if prediction_id is not None:
        pred_stmt = pred_stmt.where(Prediction.id == prediction_id)
    else:
        pred_stmt = pred_stmt.order_by(desc(Prediction.created_at), desc(Prediction.id))

    prediction = db.scalars(pred_stmt).first()
    if not prediction:
        raise HTTPException(status_code=404, detail="No prediction found for this consumer.")

    readings = db.execute(
        select(Consumption.date, Consumption.kwh)
        .where(
            Consumption.upload_id == prediction.upload_id,
            Consumption.consumer_id == consumer_id,
        )
        .order_by(Consumption.date)
    ).all()

    total_days = len(readings)
    valid_days = sum(1 for _, kwh in readings if kwh is not None)
    missing_days = total_days - valid_days

    alert = db.scalars(select(Alert).where(Alert.prediction_id == prediction.id)).first()

    return {
        "consumer": {
            "id": consumer.id,
            "external_id": consumer.external_id,
        },
        "prediction": {
            "id": prediction.id,
            "upload_id": prediction.upload_id,
            "score": prediction.score,
            "label": prediction.label,
            "model_version": prediction.model_version,
            "threshold": ml_service.threshold if ml_service.loaded else None,
            "created_at": prediction.created_at.isoformat() if prediction.created_at else None,
            "alert_status": alert.status if alert else None,
        },
        "coverage": {
            "total_days": total_days,
            "valid_days": valid_days,
            "missing_days": missing_days,
            "missing_fraction": round(missing_days / total_days, 4) if total_days > 0 else 1.0,
            "min_required_days": ml_service.min_valid_days,
        },
        "readings": [{"date": d, "kwh": k} for d, k in readings],
    }


@router.get("/explain/{prediction_id}")
def explain_prediction(prediction_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    prediction = db.get(Prediction, prediction_id)
    if not prediction:
        raise HTTPException(status_code=404, detail=f"Prediction ID {prediction_id} not found.")

    if prediction.label == "Unscorable":
        return {
            "prediction_id": prediction.id,
            "scorable": False,
            "label": prediction.label,
            "message": "Record is Unscorable due to insufficient non-missing readings in the 90-day observation window.",
            "contributions": [],
        }

    # Check if explanations are already persisted
    cached = db.scalars(
        select(Explanation).where(Explanation.prediction_id == prediction.id)
    ).all()

    readings = db.execute(
        select(Consumption.date, Consumption.kwh)
        .where(
            Consumption.upload_id == prediction.upload_id,
            Consumption.consumer_id == prediction.consumer_id,
        )
        .order_by(Consumption.date)
    ).all()
    if not readings:
        raise HTTPException(status_code=404, detail="Consumption readings not found for prediction.")

    date_cols = [d for d, _ in readings]
    values = [np.nan if k is None else float(k) for _, k in readings]
    row_df = pd.DataFrame([values], columns=date_cols)

    explanation_result = ml_service.explain_row(row_df, date_cols)

    if not cached:
        db.add_all(
            [
                Explanation(
                    prediction_id=prediction.id,
                    feature=c["feature"],
                    feature_value=c["feature_value"],
                    contribution=c["contribution"],
                )
                for c in explanation_result["contributions"]
            ]
        )
        db.commit()

    return {
        "prediction_id": prediction.id,
        "scorable": True,
        "label": prediction.label,
        "score": prediction.score,
        "model_version": prediction.model_version,
        **explanation_result,
    }


@router.get("/metrics")
def get_model_metrics() -> dict[str, Any]:
    if not ml_service.loaded or not ml_service.metrics:
        raise HTTPException(status_code=404, detail="Model metrics not found. Run scripts/train.ps1 first.")
    return {
        "config": ml_service.config,
        "metrics": ml_service.metrics,
    }


@router.get("/alerts")
def list_alerts(
    status: str = Query(default="", description="Filter by alert status"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(
            Alert.id.label("alert_id"),
            Alert.prediction_id,
            Alert.status.label("alert_status"),
            Alert.updated_at,
            Prediction.upload_id,
            Prediction.score,
            Prediction.label,
            Prediction.model_version,
            Prediction.created_at,
            Consumer.id.label("consumer_id"),
            Consumer.external_id,
        )
        .join(Prediction, Prediction.id == Alert.prediction_id)
        .join(Consumer, Consumer.id == Prediction.consumer_id)
    )
    if status.strip():
        stmt = stmt.where(Alert.status == status.strip())

    rows = db.execute(stmt.order_by(desc(Prediction.score), desc(Alert.updated_at))).all()
    items = [
        {
            "alert_id": r.alert_id,
            "prediction_id": r.prediction_id,
            "consumer_id": r.consumer_id,
            "external_id": r.external_id,
            "upload_id": r.upload_id,
            "score": r.score,
            "label": r.label,
            "model_version": r.model_version,
            "alert_status": r.alert_status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


@router.patch("/alerts/{prediction_id}")
def update_alert_status(
    prediction_id: int,
    payload: AlertStatusUpdate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    alert = db.scalars(select(Alert).where(Alert.prediction_id == prediction_id)).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert for prediction {prediction_id} not found.")
    alert.status = payload.status
    db.commit()
    db.refresh(alert)
    return {
        "prediction_id": alert.prediction_id,
        "status": alert.status,
        "updated_at": alert.updated_at.isoformat() if alert.updated_at else None,
    }


@router.get("/reports/export")
def export_report(
    label: str = Query(default="Suspicious"),
    alert_status: str = Query(default=""),
    upload_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    stmt = (
        select(
            Prediction.id.label("prediction_id"),
            Prediction.upload_id,
            Consumer.external_id,
            Prediction.score,
            Prediction.label,
            Prediction.model_version,
            Prediction.created_at,
            Alert.status.label("alert_status"),
        )
        .join(Consumer, Consumer.id == Prediction.consumer_id)
        .outerjoin(Alert, Alert.prediction_id == Prediction.id)
    )
    if label.strip():
        stmt = stmt.where(Prediction.label == label.strip())
    if alert_status.strip():
        stmt = stmt.where(Alert.status == alert_status.strip())
    if upload_id is not None:
        stmt = stmt.where(Prediction.upload_id == upload_id)

    rows = db.execute(stmt.order_by(desc(Prediction.score), desc(Prediction.id))).all()

    headers = [
        "prediction_id",
        "upload_id",
        "consumer_id",
        "risk_score",
        "status",
        "alert_review_status",
        "model_version",
        "created_at",
    ]
    csv_rows = [
        [
            r.prediction_id,
            r.upload_id,
            r.external_id,
            "" if r.score is None else r.score,
            r.label,
            r.alert_status or "N/A",
            r.model_version,
            r.created_at.isoformat() if r.created_at else "",
        ]
        for r in rows
    ]
    csv_text = build_safe_csv(headers, csv_rows)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smartgrid_report.csv"'},
    )
